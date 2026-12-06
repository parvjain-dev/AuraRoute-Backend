from fastapi import APIRouter

from auraroute.schemas.enrichment import EnrichmentRequest, EnrichmentResult
from auraroute.services import enrichment_service

router = APIRouter(prefix="/enrichment", tags=["enrichment"])


@router.post("/analyze", response_model=EnrichmentResult)
def analyze_restaurant_candidate(payload: EnrichmentRequest) -> EnrichmentResult:
    return enrichment_service.enrich_restaurant_candidate(payload)