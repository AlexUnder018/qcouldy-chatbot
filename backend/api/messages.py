from uuid import UUID
import asyncio
import json
import logging

from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.responses import StreamingResponse
from sqlalchemy.ext.asyncio import AsyncSession

from core.dependencies import get_current_user, get_db
from db.models import User, Message, Conversation
from schemas.message import MessageResponse, SendMessageRequest, SendMessageResponse
from services.message_service import MessageService
from services.faq_service import FAQService
from providers.ollama_provider import OllamaProvider
from sqlalchemy import select

router = APIRouter(tags=["messages"])
logger = logging.getLogger(__name__)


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


@router.post("/conversations/{conversation_id}/messages/stream")
async def send_message_stream(
    conversation_id: UUID,
    body: SendMessageRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Send a message and stream the AI response in real-time using SSE.
    
    This endpoint:
    1. Creates user message and assistant message (empty, status=processing)
    2. Searches FAQ for relevant context
    3. Streams AI response as it's generated
    4. Updates assistant message when done
    
    Returns:
        StreamingResponse with Server-Sent Events (SSE)
    """
    svc = MessageService(db)
    
    # Verify conversation exists and user has access
    result = await db.execute(
        select(Conversation).where(
            Conversation.id == conversation_id,
            Conversation.owner_user_id == current_user.id
        )
    )
    conversation = result.scalars().first()
    if not conversation:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Conversation not found"
        )
    
    # Create user message
    user_message = Message(
        conversation_id=conversation_id,
        role="user",
        content=body.text,
        status="done",
    )
    db.add(user_message)
    
    # Create assistant message (empty, will be filled by streaming)
    assistant_message = Message(
        conversation_id=conversation_id,
        role="assistant",
        content="",
        status="processing",
        provider="ollama",
    )
    db.add(assistant_message)
    await db.commit()
    await db.refresh(assistant_message)
    
    async def event_stream():
        """Generate SSE events for streaming response."""
        try:
            # Send message_id first
            yield f"data: {json.dumps({'type': 'message_id', 'message_id': str(assistant_message.id)})}\n\n"
            
            # Get conversation context (last 20 messages)
            result = await db.execute(
                select(Message)
                .where(Message.conversation_id == conversation_id)
                .where(Message.status == "done")
                .where(Message.content != "")
                .order_by(Message.created_at.asc())
            )
            messages = list(result.scalars().all())
            
            # Build context (complete pairs only, excluding current messages)
            context = []
            i = 0
            while i < len(messages) - 2:  # -2 to exclude the user message we just created
                if messages[i].role == "user" and i + 1 < len(messages) and messages[i + 1].role == "assistant":
                    context.append({"role": "user", "content": messages[i].content})
                    context.append({"role": "assistant", "content": messages[i + 1].content})
                    i += 2
                else:
                    i += 1
            
            # Take last 20 messages
            context = context[-20:]
            
            # Search FAQ
            faq_items = await FAQService.search_relevant(db, body.text, limit=3)
            faq_context = FAQService.format_context(faq_items)
            
            logger.info(f"🔍 Streaming: Found {len(faq_items)} FAQ items for query: '{body.text[:50]}...'")
            
            # Build LLM messages
            system_prompt = "You are a helpful AI assistant."
            if faq_context:
                system_prompt += f"\n\n{faq_context}"
                logger.info(f"✅ Streaming: Added FAQ context ({len(faq_context)} chars)")
            
            llm_messages = [{"role": "system", "content": system_prompt}]
            llm_messages.extend(context)
            llm_messages.append({"role": "user", "content": body.text})
            
            # Stream from Ollama
            provider = OllamaProvider()
            full_response = ""
            
            async for chunk in provider.generate_stream(llm_messages, temperature=0.7):
                full_response += chunk
                # Send chunk to client
                yield f"data: {json.dumps({'type': 'content', 'content': chunk})}\n\n"
                await asyncio.sleep(0)  # Allow other tasks to run
            
            # Update assistant message with full response
            assistant_message.content = full_response
            assistant_message.status = "done"
            await db.commit()
            
            # Send completion event
            yield f"data: {json.dumps({'type': 'done', 'message_id': str(assistant_message.id)})}\n\n"
            
            logger.info(f"✅ Streaming complete for message {assistant_message.id}")
            
        except Exception as e:
            logger.error(f"❌ Streaming error: {e}")
            # Update message as failed
            assistant_message.status = "failed"
            assistant_message.error = str(e)
            await db.commit()
            
            # Send error event
            yield f"data: {json.dumps({'type': 'error', 'error': str(e)})}\n\n"
    
    return StreamingResponse(
        event_stream(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",  # Disable nginx buffering
        }
    )
