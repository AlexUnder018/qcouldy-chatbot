"""FastAPI application entry point."""

from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from api.auth import router as auth_router
from api.conversations import router as conversations_router
from api.health import router as health_router
from core.config import settings
from core.logging import setup_logging


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Application startup/shutdown events."""
    setup_logging(settings.LOG_LEVEL)
    yield


app = FastAPI(
    title="AI ChatBot API",
    version="0.1.0",
    lifespan=lifespan,
)

# CORS — allow all origins in development
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Include routers
app.include_router(health_router)
app.include_router(auth_router)
app.include_router(conversations_router)
from api.messages import router as messages_router
app.include_router(messages_router)
