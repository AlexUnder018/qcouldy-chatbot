"""Message DTO schemas."""

from datetime import datetime
from uuid import UUID

from pydantic import BaseModel


class MessageResponse(BaseModel):
    id: UUID
    conversation_id: UUID
    role: str
    content: str
    status: str
    provider: str | None = None
    latency_ms: int | None = None
    error: str | None = None
    created_at: datetime

    model_config = {"from_attributes": True}


class SendMessageRequest(BaseModel):
    text: str
    temperature: float | None = None


class SendMessageResponse(BaseModel):
    message_id: UUID
    status: str = "queued"

