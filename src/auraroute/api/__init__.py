from fastapi import APIRouter

from auraroute.api.routes import health, restaurants, routes

api_router = APIRouter()
api_router.include_router(health.router, tags=["health"])
api_router.include_router(restaurants.router)
api_router.include_router(routes.router)