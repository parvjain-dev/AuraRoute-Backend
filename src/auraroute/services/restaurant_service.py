from typing import Any
from uuid import UUID
import h3
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from auraroute.schemas.restaurant import RestaurantCreate, RestaurantResponse, ReviewCreate, ReviewResponse

_RESTAURANT_SELECT_FIELDS = """
    id,
    google_place_id,
    overture_id,
    name,
    town_name,
    state_name,
    h3_r7,
    ST_Y(location::geometry) AS latitude,
    ST_X(location::geometry) AS longitude,
    signature_dish,
    uniqueness_summary,
    uniqueness_tags,
    avg_stop_minutes,
    llm_score::float8 AS llm_score,
    user_review_count,
    user_rating_sum,
    is_operational,
    needs_reverification,
    last_verified_at
"""


def _row_to_restaurant(row: Any, distance_km: float | None = None) -> RestaurantResponse:
    data = dict(row._mapping)
    data["distance_km"] = round(float(distance_km), 3) if distance_km is not None else None
    return RestaurantResponse.model_validate(data)


def create_restaurant(db: Session, payload: RestaurantCreate) -> RestaurantResponse:
    h3_cell = payload.h3_r7 or h3.latlng_to_cell(payload.latitude, payload.longitude, 7)
    tags = [tag.strip().lower() for tag in payload.uniqueness_tags if tag.strip()]

    query = text(
        f"""
        INSERT INTO restaurants (
            google_place_id,
            overture_id,
            name,
            town_name,
            state_name,
            h3_r7,
            location,
            signature_dish,
            uniqueness_summary,
            uniqueness_tags,
            avg_stop_minutes,
            llm_score,
            llm_confidence,
            is_operational
        )
        VALUES (
            :google_place_id,
            :overture_id,
            :name,
            :town_name,
            :state_name,
            :h3_r7,
            ST_SetSRID(ST_MakePoint(:lon, :lat), 4326)::geography,
            :signature_dish,
            :uniqueness_summary,
            :uniqueness_tags,
            :avg_stop_minutes,
            :llm_score,
            :llm_confidence,
            :is_operational
        )
        RETURNING {_RESTAURANT_SELECT_FIELDS};
        """
    )

    try:
        row = db.execute(
            query,
            {
                "google_place_id": payload.google_place_id,
                "overture_id": payload.overture_id,
                "name": payload.name.strip(),
                "town_name": payload.town_name.strip() if payload.town_name else None,
                "state_name": payload.state_name.strip(),
                "h3_r7": h3_cell,
                "lat": payload.latitude,
                "lon": payload.longitude,
                "signature_dish": payload.signature_dish.strip(),
                "uniqueness_summary": payload.uniqueness_summary.strip(),
                "uniqueness_tags": tags,
                "avg_stop_minutes": payload.avg_stop_minutes,
                "llm_score": payload.llm_score,
                "llm_confidence": payload.llm_confidence,
                "is_operational": payload.is_operational,
            },
        ).one()
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise ValueError("A restaurant with this external identifier already exists") from exc

    return _row_to_restaurant(row)


def list_restaurants(
    db: Session,
    *,
    lat: float | None = None,
    lon: float | None = None,
    radius_km: float = 15.0,
    tag: str | None = None,
    h3_r7: str | None = None,
    operational_only: bool = True,
    limit: int = 50,
    offset: int = 0,
) -> list[RestaurantResponse]:
    if (lat is None) ^ (lon is None):
        raise ValueError("Both lat and lon must be provided together for spatial search")

    conditions = ["1=1"]
    params: dict[str, Any] = {
        "limit": limit,
        "offset": offset,
    }
    distance_expr = "NULL::float8 AS distance_km"
    order_by = "created_at DESC"

    if operational_only:
        conditions.append("is_operational = TRUE")

    if h3_r7:
        conditions.append("h3_r7 = :h3_r7")
        params["h3_r7"] = h3_r7

    if tag:
        conditions.append(":tag = ANY(uniqueness_tags)")
        params["tag"] = tag.strip().lower()

    if lat is not None and lon is not None:
        radius_meters = radius_km * 1000.0
        params["lat"] = lat
        params["lon"] = lon
        params["radius_meters"] = radius_meters
        conditions.append(
            "ST_DWithin(location, ST_SetSRID(ST_MakePoint(:lon, :lat), 4326)::geography, :radius_meters)"
        )
        distance_expr = (
            "(ST_Distance(location, ST_SetSRID(ST_MakePoint(:lon, :lat), 4326)::geography) / 1000.0) "
            "AS distance_km"
        )
        order_by = "distance_km ASC, llm_score DESC"

    where_clause = " AND ".join(conditions)
    query = text(
        f"""
        SELECT
            {_RESTAURANT_SELECT_FIELDS},
            {distance_expr}
        FROM restaurants
        WHERE {where_clause}
        ORDER BY {order_by}
        LIMIT :limit OFFSET :offset;
        """
    )

    rows = db.execute(query, params).fetchall()
    return [_row_to_restaurant(row, distance_km=row._mapping.get("distance_km")) for row in rows]


def get_restaurant(db: Session, restaurant_id: UUID) -> RestaurantResponse | None:
    query = text(
        f"""
        SELECT {_RESTAURANT_SELECT_FIELDS}
        FROM restaurants
        WHERE id = :restaurant_id;
        """
    )
    row = db.execute(query, {"restaurant_id": str(restaurant_id)}).first()
    if row is None:
        return None
    return _row_to_restaurant(row)


def create_review(db: Session, restaurant_id: UUID, payload: ReviewCreate) -> ReviewResponse | None:
    exists = db.execute(
        text("SELECT 1 FROM restaurants WHERE id = :restaurant_id;"),
        {"restaurant_id": str(restaurant_id)},
    ).first()
    if exists is None:
        return None

    insert_query = text(
        """
        INSERT INTO stop_reviews (
            restaurant_id,
            user_id,
            rating,
            dish_verified,
            comment
        )
        VALUES (
            :restaurant_id,
            :user_id,
            :rating,
            :dish_verified,
            :comment
        )
        RETURNING id, restaurant_id, user_id, rating, dish_verified, comment, created_at;
        """
    )

    try:
        row = db.execute(
            insert_query,
            {
                "restaurant_id": str(restaurant_id),
                "user_id": str(payload.user_id),
                "rating": payload.rating,
                "dish_verified": payload.dish_verified,
                "comment": payload.comment.strip() if payload.comment else None,
            },
        ).one()
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise ValueError("This user has already reviewed this restaurant") from exc

    return ReviewResponse.model_validate(dict(row._mapping))