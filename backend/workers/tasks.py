"""Celery worker tasks for message generation."""

import asyncio
import logging
import uuid
from typing import List, Dict

from core.celery_app import celery_app
from db.models import Message
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

logger = logging.getLogger(__name__)


@celery_app.task(name="generate_reply", bind=True)
def generate_reply(self, message_id: str):
    """Background task to generate a reply using Ollama.
    
    Args:
        message_id: UUID of the assistant message to generate
        
    Returns:
        Success message string
    """
    asyncio.run(process_reply_task(message_id))
    return f"Reply generated for {message_id}"


async def process_reply_task(message_id: str):
    """Process reply generation with full Ollama integration.
    
    Flow:
    1. Check idempotency (if already done, skip)
    2. Update status to processing
    3. Gather conversation context (last 20 messages)
    4. Search relevant FAQ items (RAG-lite)
    5. Call Ollama provider
    6. Update message with response
    7. Cache conversation context
    """
    from core.config import settings
    from sqlalchemy.ext.asyncio import create_async_engine, async_sessionmaker, AsyncSession
    from providers.ollama_provider import OllamaProvider
    from services.faq_service import FAQService
    from services.cache_service import CacheService
    
    engine = create_async_engine(settings.DATABASE_URL, echo=False)
    async_session = async_sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)
    
    try:
        async with async_session() as session:
            # 1. Fetch message
            result = await session.execute(
                select(Message).where(Message.id == uuid.UUID(message_id))
            )
            message = result.scalars().first()
            
            if not message:
                logger.error(f"Message {message_id} not found")
                return
            
            # Idempotency check
            if message.status == "done":
                logger.info(f"Message {message_id} already done, skipping")
                return
                
            # 2. Update status to processing
            message.status = "processing"
            await session.commit()
            
            try:
                # 3. Gather conversation context (previous complete pairs)
                context_messages = await _get_conversation_context(
                    session, message.conversation_id
                )
                
                # 4. Get the current user message that triggered this generation
                current_user_msg = await _get_latest_user_message(
                    session, message.conversation_id
                )
                
                if not current_user_msg:
                    logger.error(f"No user message found for conversation {message.conversation_id}")
                    message.status = "failed"
                    message.error = "No user message found"
                    await session.commit()
                    return
                
                # 5. Search relevant FAQ (RAG-lite)
                faq_items = await FAQService.search_relevant(session, current_user_msg, limit=3)
                faq_context = FAQService.format_context(faq_items)
                
                if faq_items:
                    logger.info(
                        f"🔍 FAQ SEARCH: Found {len(faq_items)} relevant items for query: '{current_user_msg[:50]}...'"
                    )
                    for idx, item in enumerate(faq_items, 1):
                        logger.info(f"  FAQ {idx}: {item.title[:80]}")
                else:
                    logger.info(f"🔍 FAQ SEARCH: No relevant items found for query: '{current_user_msg[:50]}...'")
                
                # 6. Build messages for LLM (context + current user message)
                llm_messages = _build_llm_messages(
                    context_messages, 
                    current_user_msg,
                    faq_context
                )
                
                # 7. Call Ollama
                provider = OllamaProvider()
                response_text, latency_ms = await provider.generate(
                    llm_messages,
                    temperature=0.7,
                    max_retries=3,
                )
                
                # 8. Update message
                message.content = response_text
                message.status = "done"
                message.latency_ms = latency_ms
                message.provider = "ollama"
                await session.commit()
                
                # 9. Cache conversation context (include new pair)
                cache = CacheService()
                await cache.set_conversation_context(
                    str(message.conversation_id),
                    context_messages + [
                        {"role": "user", "content": current_user_msg},
                        {"role": "assistant", "content": response_text}
                    ]
                )
                
                logger.info(
                    f"Generated reply for {message_id} in {latency_ms}ms "
                    f"(FAQ items: {len(faq_items)})"
                )
                
            except Exception as e:
                # Mark as failed
                message.status = "failed"
                message.error = str(e)
                await session.commit()
                logger.error(f"Failed to generate reply for {message_id}: {e}")
                
    finally:
        await engine.dispose()


async def _get_conversation_context(
    session: AsyncSession,
    conversation_id: uuid.UUID,
    limit: int = 20,
) -> List[Dict[str, str]]:
    """Get last N messages from conversation for context.
    
    Only includes complete user-assistant pairs to maintain conversation structure.
    The CURRENT user message (being processed) is added separately by the caller.
    
    Args:
        session: Database session
        conversation_id: Conversation UUID
        limit: Maximum number of messages (pairs)
        
    Returns:
        List of message dicts with role and content
    """
    # Import here to avoid circular imports
    from services.cache_service import CacheService
    
    # Try cache first
    cache = CacheService()
    cached = await cache.get_conversation_context(str(conversation_id))
    if cached:
        logger.info(f"Cache HIT for conversation {conversation_id}")
        return cached[-limit:]
    
    logger.info(f"Cache MISS for conversation {conversation_id}")
    
    # Fetch from DB - get all done messages with content
    result = await session.execute(
        select(Message)
        .where(Message.conversation_id == conversation_id)
        .where(Message.status == "done")
        .where(Message.content != "")
        .order_by(Message.created_at.asc())
    )
    messages = list(result.scalars().all())
    
    # Build context ensuring proper user-assistant pairing
    # Only include COMPLETE pairs (user + assistant)
    context = []
    i = 0
    while i < len(messages) - 1:  # -1 because we need pairs
        if messages[i].role == "user" and messages[i + 1].role == "assistant":
            context.append({"role": "user", "content": messages[i].content})
            context.append({"role": "assistant", "content": messages[i + 1].content})
            i += 2
        else:
            # Skip malformed sequences
            i += 1
    
    # Return last N messages
    return context[-limit:] if len(context) > limit else context


async def _get_latest_user_message(
    session: AsyncSession,
    conversation_id: uuid.UUID,
) -> str:
    """Get the latest user message content from conversation.
    
    Args:
        session: Database session
        conversation_id: Conversation UUID
        
    Returns:
        User message content or empty string
    """
    result = await session.execute(
        select(Message)
        .where(Message.conversation_id == conversation_id)
        .where(Message.role == "user")
        .where(Message.status == "done")
        .order_by(Message.created_at.desc())
        .limit(1)
    )
    msg = result.scalars().first()
    return msg.content if msg else ""


def _build_llm_messages(
    context_messages: List[Dict[str, str]],
    current_user_message: str,
    faq_context: str,
) -> List[Dict[str, str]]:
    """Build messages list for LLM with system prompt, context, and current message.
    
    Args:
        context_messages: Previous conversation history (complete pairs)
        current_user_message: The current user message to respond to
        faq_context: Formatted FAQ context string
        
    Returns:
        List of message dicts for LLM
    """
    system_prompt = "You are a helpful AI assistant."
    
    if faq_context:
        system_prompt += f"\n\n{faq_context}"
        logger.info(f"✅ FAQ CONTEXT: Added {len(faq_context)} chars of FAQ context to system prompt")
    
    messages = [{"role": "system", "content": system_prompt}]
    messages.extend(context_messages)
    messages.append({"role": "user", "content": current_user_message})
    
    return messages
