"""Health check endpoint — verifies DB and Redis connectivity."""

import redis.asyncio as aioredis
from fastapi import APIRouter
from sqlalchemy import text

from core.config import settings
from db.base import async_session

router = APIRouter(tags=["health"])


@router.get("/health")
async def health():
    """Check that DB and Redis are reachable."""
    result = {"status": "ok", "db": False, "redis": False}

    # Check DB
    try:
        async with async_session() as session:
            await session.execute(text("SELECT 1"))
        result["db"] = True
    except Exception:
        result["status"] = "degraded"

    # Check Redis
    try:
        r = aioredis.from_url(settings.REDIS_URL)
        await r.ping()
        await r.aclose()
        result["redis"] = True
    except Exception:
        result["status"] = "degraded"

    return result
