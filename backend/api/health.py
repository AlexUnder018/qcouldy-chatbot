"""Health check endpoint — verifies DB and Redis connectivity."""

import httpx
import redis.asyncio as aioredis
from fastapi import APIRouter
from sqlalchemy import text

from core.config import settings
from db.base import async_session

router = APIRouter(tags=["health"])


@router.get("/health")
async def health():
    """Check that DB, Redis, and Ollama are reachable."""
    result = {"status": "ok", "db": False, "redis": False, "ollama": False}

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

    # Check Ollama
    try:
        async with httpx.AsyncClient(timeout=5.0) as client:
            response = await client.get(f"{settings.OLLAMA_BASE_URL}/api/tags")
            response.raise_for_status()
            result["ollama"] = True
    except Exception:
        result["status"] = "degraded"

    return result
