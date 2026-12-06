from datetime import datetime
from typing import Literal
from uuid import UUID
from pydantic import BaseModel, Field, computed_field


class RestaurantCreate(BaseModel):
    google_place_id: str | None = Field(default=None, max_length=255)
    overture_id: str | None = Field(default=None, max_length=255)
    name: str = Field(..., min_length=1, max_length=200)
    town_name: str | None = Field(default=None, max_length=120)
    state_name: str = Field(default="Karnataka", min_length=2, max_length=80)
    h3_r7: str | None = Field(default=None, min_length=5, max_length=32)
    latitude: float = Field(..., ge=-90.0, le=90.0)
    longitude: float = Field(..., ge=-180.0, le=180.0)
    signature_dish: str = Field(..., min_length=1, max_length=200)
    uniqueness_summary: str = Field(..., min_length=5, max_length=1000)
    uniqueness_tags: list[str] = Field(default_factory=list, max_length=15)
    avg_stop_minutes: int = Field(default=45, ge=5, le=300)
    llm_score: float = Field(..., ge=1.0, le=5.0)
    llm_confidence: float = Field(default=0.80, ge=0.0, le=1.0)
    is_operational: bool = True


class RestaurantResponse(BaseModel):
    id: UUID
    google_place_id: str | None
    overture_id: str | None
    name: str
    town_name: str | None
    state_name: str
    h3_r7: str
    latitude: float
    longitude: float
    signature_dish: str
    uniqueness_summary: str
    uniqueness_tags: list[str]
    avg_stop_minutes: int
    llm_score: float
    user_review_count: int
    user_rating_sum: int
    is_operational: bool
    needs_reverification: bool
    last_verified_at: datetime
    distance_km: float | None = None

    @computed_field
    @property
    def display_rating(self) -> float:
        if self.user_review_count > 5:
            return round(self.user_rating_sum / self.user_review_count, 1)
        return round(float(self.llm_score), 1)

    @computed_field
    @property
    def rating_source(self) -> Literal["community", "ai_curated"]:
        return "community" if self.user_review_count > 5 else "ai_curated"


class ReviewCreate(BaseModel):
    user_id: UUID
    rating: int = Field(..., ge=1, le=5)
    dish_verified: bool = True
    comment: str | None = Field(default=None, max_length=1000)


class ReviewResponse(BaseModel):
    id: UUID
    restaurant_id: UUID
    user_id: UUID
    rating: int
    dish_verified: bool
    comment: str | None
    created_at: datetime