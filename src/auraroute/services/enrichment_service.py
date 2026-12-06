import json
from google import genai
from google.genai import errors, types
from pydantic import BaseModel, Field

from auraroute.core.config import get_settings
from auraroute.schemas.enrichment import EnrichmentRequest, EnrichmentResult


class _GeminiEnrichmentPayload(BaseModel):
    signature_dish: str = Field(..., min_length=1, max_length=200)
    uniqueness_summary: str = Field(..., min_length=5, max_length=1000)
    uniqueness_tags: list[str] = Field(default_factory=list, max_length=10)
    avg_stop_minutes: int = Field(default=40, ge=5, le=300)
    llm_score: float = Field(default=4.2, ge=1.0, le=5.0)
    llm_confidence: float = Field(default=0.75, ge=0.0, le=1.0)


def _normalize_tags(raw_tags: list[str]) -> list[str]:
    cleaned: list[str] = []
    for tag in raw_tags:
        norm = tag.strip().lower().replace(" ", "_").replace("-", "_")
        if norm and norm not in cleaned:
            cleaned.append(norm)
    return cleaned[:10]


def _heuristic_fallback(payload: EnrichmentRequest) -> EnrichmentResult:
    notes = (payload.context_notes or "").lower()
    tags = ["highway_stop"]
    stop_minutes = 40
    dish = "Regional House Specialty"

    if any(k in notes for k in ("pure veg", "vegetarian", "tiffin", "idli", "dosa")):
        tags.append("pure_veg")
        dish = "Traditional South Indian Tiffin & Filter Coffee"
        stop_minutes = 35
    if any(k in notes for k in ("meals", "thali", "banana leaf", "biriyani", "lunch")):
        tags.append("lunch_stop")
        stop_minutes = 50
    if "coffee" in notes or "filter" in notes:
        tags.append("filter_coffee")

    location_label = f"{payload.town_name}, {payload.state_name}" if payload.town_name else payload.state_name
    summary = (
        payload.context_notes.strip()
        if payload.context_notes and payload.context_notes.strip()
        else f"Curated travel stop at {payload.name.strip()} in {location_label}."
    )

    return EnrichmentResult(
        name=payload.name.strip(),
        town_name=payload.town_name.strip() if payload.town_name else None,
        state_name=payload.state_name.strip(),
        signature_dish=dish,
        uniqueness_summary=summary[:1000],
        uniqueness_tags=_normalize_tags(tags),
        avg_stop_minutes=stop_minutes,
        llm_score=4.2,
        llm_confidence=0.55,
        source_mode="heuristic_fallback",
    )


def enrich_restaurant_candidate(payload: EnrichmentRequest) -> EnrichmentResult:
    settings = get_settings()
    if not settings.gemini_api_key:
        return _heuristic_fallback(payload)

    prompt = f"""
Analyze this specific, already-identified travel food stop for AuraRoute.
Do NOT invent a different restaurant or alter its town/state.
Use only the provided metadata and context notes to extract structured travel-stop attributes.

Restaurant Name: {payload.name}
Town: {payload.town_name or "Unknown"}
State: {payload.state_name}
Google Place ID: {payload.google_place_id or "None"}
Overture ID: {payload.overture_id or "None"}
Context Notes: {payload.context_notes or "None provided"}
"""

    try:
        client = genai.Client(api_key=settings.gemini_api_key)
        response = client.models.generate_content(
            model=settings.gemini_model,
            contents=prompt,
            config=types.GenerateContentConfig(
                temperature=0.2,
                response_mime_type="application/json",
                response_schema=_GeminiEnrichmentPayload,
            ),
        )
        parsed = _GeminiEnrichmentPayload.model_validate(json.loads(response.text))
    except errors.APIError:
        return _heuristic_fallback(payload)

    return EnrichmentResult(
        name=payload.name.strip(),
        town_name=payload.town_name.strip() if payload.town_name else None,
        state_name=payload.state_name.strip(),
        signature_dish=parsed.signature_dish.strip(),
        uniqueness_summary=parsed.uniqueness_summary.strip(),
        uniqueness_tags=_normalize_tags(parsed.uniqueness_tags),
        avg_stop_minutes=parsed.avg_stop_minutes,
        llm_score=round(parsed.llm_score, 1),
        llm_confidence=round(parsed.llm_confidence, 2),
        source_mode="gemini",
    )