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


# Legacy endpoints removed - use streaming endpoint only
# Old Celery-based message generation is deprecated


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
            
            # Re-fetch the assistant message to ensure session is valid
            result = await db.execute(
                select(Message).where(Message.id == assistant_message.id)
            )
            msg = result.scalar_one()
            
            # Update assistant message with full response
            msg.content = full_response
            msg.status = "done"
            await db.commit()
            
            # Auto-generate conversation title from first user message if still "New Chat"
            result = await db.execute(
                select(Conversation).where(Conversation.id == conversation_id)
            )
            conv = result.scalar_one()
            if conv.title == "New Chat":
                # Use first user message as title (truncated to 60 chars)
                title = body.text.strip()
                if len(title) > 60:
                    title = title[:57] + "..."
                conv.title = title
                await db.commit()
                logger.info(f"✅ Auto-generated title for conversation {conversation_id}: {title}")
            
            # Send completion event
            yield f"data: {json.dumps({'type': 'done', 'message_id': str(assistant_message.id)})}\n\n"
            
            logger.info(f"✅ Streaming complete for message {assistant_message.id}")
            
        except Exception as e:
            logger.error(f"❌ Streaming error: {e}")
            # Re-fetch and update message as failed
            try:
                result = await db.execute(
                    select(Message).where(Message.id == assistant_message.id)
                )
                msg = result.scalar_one()
                msg.status = "failed"
                msg.error = str(e)
                await db.commit()
            except Exception as db_error:
                logger.error(f"❌ Failed to update message status: {db_error}")
            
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
