from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from auraroute.db.session import get_db
from auraroute.schemas.route import RouteStopQuery, RouteStopResponse
from auraroute.services import route_service

router = APIRouter(prefix="/routes", tags=["routes"])


@router.post("/stops", response_model=RouteStopResponse)
def search_route_stops_endpoint(
    payload: RouteStopQuery,
    db: Session = Depends(get_db),
) -> RouteStopResponse:
    return route_service.find_stops_along_route(db, payload)