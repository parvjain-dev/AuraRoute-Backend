from pydantic import BaseModel, Field

from auraroute.schemas.restaurant import RestaurantResponse


class RouteWaypoint(BaseModel):
    lat: float = Field(..., ge=-90.0, le=90.0)
    lon: float = Field(..., ge=-180.0, le=180.0)


class RouteStopQuery(BaseModel):
    waypoints: list[RouteWaypoint] = Field(..., min_length=2, max_length=500)
    max_detour_km: float = Field(default=10.0, gt=0.1, le=100.0)
    max_stop_minutes: int | None = Field(default=None, ge=5, le=300)
    tags: list[str] = Field(default_factory=list, max_length=10)
    min_rating: float | None = Field(default=None, ge=1.0, le=5.0)
    limit: int = Field(default=20, ge=1, le=100)


class RouteStopMatch(RestaurantResponse):
    detour_km: float = Field(..., description="Perpendicular distance in km from the route polyline")
    route_progress_pct: float = Field(
        ...,
        ge=0.0,
        le=100.0,
        description="Normalized position along the route from 0% (origin) to 100% (destination)",
    )


class RouteStopResponse(BaseModel):
    total_matches: int
    max_detour_km: float
    h3_cells_searched: int
    stops: list[RouteStopMatch]