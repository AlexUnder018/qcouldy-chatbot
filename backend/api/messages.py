from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from core.dependencies import get_current_user, get_db
from db.models import User
from schemas.message import MessageResponse, SendMessageRequest, SendMessageResponse
from services.message_service import MessageService

router = APIRouter(tags=["messages"])


@router.post("/conversations/{conversation_id}/messages", status_code=status.HTTP_201_CREATED, response_model=SendMessageResponse)
async def send_message(
    conversation_id: UUID,
    body: SendMessageRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Send a message to a conversation."""
    svc = MessageService(db)
    # TODO: Verify user owns conversation or has access (if strict ownership needed)
    # For now, simplistic check in service or relying on middleware/logic.
    # Ideally service should check ownership.
    
    # We can add a quick check here if we want strict ownership enforcement before service call
    # or let service handle it.
    
    message_id = await svc.send_message(conversation_id, body.text)
    if not message_id:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Conversation not found")
        
    return SendMessageResponse(message_id=message_id, status="queued")


@router.get("/messages/{message_id}", response_model=MessageResponse)
async def get_message(
    message_id: UUID,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Get message details/status."""
    svc = MessageService(db)
    message = await svc.get_by_id(message_id)
    if not message:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Message not found")
    
    # Optional: Check if user owns the conversation this message belongs to.
    
    return message
