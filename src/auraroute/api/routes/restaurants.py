from uuid import UUID
from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from auraroute.db.session import get_db
from auraroute.schemas.restaurant import (
    RestaurantCreate,
    RestaurantResponse,
    ReviewCreate,
    ReviewResponse,
)
from auraroute.services import restaurant_service

router = APIRouter(prefix="/restaurants", tags=["restaurants"])


@router.post("", response_model=RestaurantResponse, status_code=status.HTTP_201_CREATED)
def create_restaurant_endpoint(
    payload: RestaurantCreate,
    db: Session = Depends(get_db),
) -> RestaurantResponse:
    try:
        return restaurant_service.create_restaurant(db, payload)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(exc)) from exc


@router.get("", response_model=list[RestaurantResponse])
def list_restaurants_endpoint(
    lat: float | None = Query(default=None, ge=-90.0, le=90.0),
    lon: float | None = Query(default=None, ge=-180.0, le=180.0),
    radius_km: float = Query(default=15.0, gt=0.1, le=200.0),
    tag: str | None = Query(default=None, min_length=1, max_length=60),
    h3_r7: str | None = Query(default=None, min_length=5, max_length=32),
    operational_only: bool = Query(default=True),
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
) -> list[RestaurantResponse]:
    try:
        return restaurant_service.list_restaurants(
            db,
            lat=lat,
            lon=lon,
            radius_km=radius_km,
            tag=tag,
            h3_r7=h3_r7,
            operational_only=operational_only,
            limit=limit,
            offset=offset,
        )
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=str(exc)) from exc


@router.get("/{restaurant_id}", response_model=RestaurantResponse)
def get_restaurant_endpoint(
    restaurant_id: UUID,
    db: Session = Depends(get_db),
) -> RestaurantResponse:
    restaurant = restaurant_service.get_restaurant(db, restaurant_id)
    if restaurant is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Restaurant not found")
    return restaurant


@router.post(
    "/{restaurant_id}/reviews",
    response_model=ReviewResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_review_endpoint(
    restaurant_id: UUID,
    payload: ReviewCreate,
    db: Session = Depends(get_db),
) -> ReviewResponse:
    try:
        review = restaurant_service.create_review(db, restaurant_id, payload)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(exc)) from exc

    if review is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Restaurant not found")
    return review