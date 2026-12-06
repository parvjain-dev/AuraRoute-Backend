from fastapi import FastAPI
from auraroute.api import api_router
from auraroute.core.config import get_settings

settings = get_settings()

app = FastAPI(
    title=settings.app_name,
    version="0.1.0",
)

app.include_router(api_router, prefix=settings.api_v1_prefix)