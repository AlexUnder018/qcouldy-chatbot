"""Conversation DTO schemas."""

from datetime import datetime
from uuid import UUID

from pydantic import BaseModel

from schemas.message import MessageResponse


class ConversationCreate(BaseModel):
    title: str | None = None


class ConversationResponse(BaseModel):
    id: UUID
    owner_user_id: UUID
    title: str | None
    created_at: datetime

    model_config = {"from_attributes": True}


class ConversationDetailResponse(ConversationResponse):
    messages: list[MessageResponse] = []


class ConversationListResponse(BaseModel):
    items: list[ConversationResponse]
    total: int
    page: int
    limit: int
