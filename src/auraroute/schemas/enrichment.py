from pydantic import BaseModel, Field


class EnrichmentRequest(BaseModel):
    name: str = Field(..., min_length=1, max_length=200)
    town_name: str | None = Field(default=None, max_length=120)
    state_name: str = Field(default="Karnataka", min_length=2, max_length=80)
    google_place_id: str | None = Field(default=None, max_length=255)
    overture_id: str | None = Field(default=None, max_length=255)
    context_notes: str | None = Field(
        default=None,
        max_length=2000,
        description="Grounded snippets, menu highlights, or review excerpts for this specific place",
    )


class EnrichmentResult(BaseModel):
    name: str
    town_name: str | None
    state_name: str
    signature_dish: str
    uniqueness_summary: str
    uniqueness_tags: list[str]
    avg_stop_minutes: int = Field(..., ge=5, le=300)
    llm_score: float = Field(..., ge=1.0, le=5.0)
    llm_confidence: float = Field(..., ge=0.0, le=1.0)
    source_mode: str = Field(..., description="'gemini' when live model used, 'heuristic_fallback' otherwise")