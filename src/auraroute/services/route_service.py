import h3
from sqlalchemy import text
from sqlalchemy.orm import Session

from auraroute.schemas.route import RouteStopMatch, RouteStopQuery, RouteStopResponse


def _compute_corridor_h3_cells(waypoints: list[tuple[float, float]], max_detour_km: float) -> list[str]:
    """
    Compute unique H3 resolution-7 cells along sampled route segments expanded by a ring buffer.
    At resolution 7, average edge length is ~1.22 km (~2.1 km center-to-center).
    """
    k_ring = min(max(int(max_detour_km / 1.8) + 2, 2), 25)
    cells: set[str] = set()

    for idx in range(len(waypoints)):
        lat1, lon1 = waypoints[idx]
        base_cell = h3.latlng_to_cell(lat1, lon1, 7)
        cells.update(h3.grid_disk(base_cell, k_ring))

        if idx + 1 < len(waypoints):
            lat2, lon2 = waypoints[idx + 1]
            # Interpolate intermediate points every ~5 km so long straight segments don't skip cells
            approx_deg_dist = ((lat2 - lat1) ** 2 + (lon2 - lon1) ** 2) ** 0.5
            steps = max(1, int(approx_deg_dist / 0.045))
            for step in range(1, steps):
                frac = step / steps
                interp_lat = lat1 + (lat2 - lat1) * frac
                interp_lon = lon1 + (lon2 - lon1) * frac
                mid_cell = h3.latlng_to_cell(interp_lat, interp_lon, 7)
                cells.update(h3.grid_disk(mid_cell, k_ring))

    return sorted(cells)


def find_stops_along_route(db: Session, payload: RouteStopQuery) -> RouteStopResponse:
    coords = [(wp.lat, wp.lon) for wp in payload.waypoints]
    h3_cells = _compute_corridor_h3_cells(coords, payload.max_detour_km)

    # Build WKT LINESTRING(lon lat, ...)
    wkt_points = ", ".join(f"{wp.lon} {wp.lat}" for wp in payload.waypoints)
    route_wkt = f"LINESTRING({wkt_points})"

    conditions = [
        "is_operational = TRUE",
        "h3_r7 = ANY(:h3_cells)",
        "ST_DWithin(location, ST_GeogFromText(:route_wkt), :max_detour_meters)",
    ]
    params: dict[str, object] = {
        "h3_cells": h3_cells,
        "route_wkt": route_wkt,
        "max_detour_meters": payload.max_detour_km * 1000.0,
        "limit": payload.limit,
    }

    if payload.max_stop_minutes is not None:
        conditions.append("avg_stop_minutes <= :max_stop_minutes")
        params["max_stop_minutes"] = payload.max_stop_minutes

    cleaned_tags = [t.strip().lower() for t in payload.tags if t.strip()]
    if cleaned_tags:
        # Match stops containing all requested constraint tags (e.g. ["pure_veg", "highway_stop"])
        conditions.append("uniqueness_tags @> CAST(:required_tags AS text[])")
        params["required_tags"] = cleaned_tags

    if payload.min_rating is not None:
        conditions.append(
            """
            (
                CASE
                    WHEN user_review_count > 5 THEN (user_rating_sum::numeric / user_review_count)
                    ELSE llm_score
                END
            ) >= :min_rating
            """
        )
        params["min_rating"] = payload.min_rating

    where_clause = " AND ".join(conditions)

    query = text(
        f"""
        WITH route_line AS (
            SELECT
                ST_GeomFromText(:route_wkt, 4326) AS geom,
                ST_GeogFromText(:route_wkt) AS geog
        )
        SELECT
            r.id,
            r.google_place_id,
            r.overture_id,
            r.name,
            r.town_name,
            r.state_name,
            r.h3_r7,
            ST_Y(r.location::geometry) AS latitude,
            ST_X(r.location::geometry) AS longitude,
            r.signature_dish,
            r.uniqueness_summary,
            r.uniqueness_tags,
            r.avg_stop_minutes,
            r.llm_score::float8 AS llm_score,
            r.user_review_count,
            r.user_rating_sum,
            r.is_operational,
            r.needs_reverification,
            r.last_verified_at,
            ROUND((ST_Distance(r.location, rl.geog) / 1000.0)::numeric, 3)::float8 AS detour_km,
            ROUND((ST_LineLocatePoint(rl.geom, r.location::geometry) * 100.0)::numeric, 2)::float8 AS route_progress_pct
        FROM restaurants r
        CROSS JOIN route_line rl
        WHERE {where_clause}
        ORDER BY route_progress_pct ASC, detour_km ASC, r.llm_score DESC
        LIMIT :limit;
        """
    )

    rows = db.execute(query, params).fetchall()
    matches = [RouteStopMatch.model_validate(dict(row._mapping)) for row in rows]

    return RouteStopResponse(
        total_matches=len(matches),
        max_detour_km=payload.max_detour_km,
        h3_cells_searched=len(h3_cells),
        stops=matches,
    )