import asyncio
import uuid
from time import sleep

from core.celery_app import celery_app
from db.models import Message
from db.base import get_session_context
from sqlalchemy import select

@celery_app.task(name="generate_reply", bind=True)
def generate_reply(self, message_id: str):
    """
    Background task to generate a reply.
    For Sprint 2, this is a dummy implementation that waits and sets status to DONE.
    """
    # Celery tasks are synchronous by default in Python, but we need to interact with async chain.
    # For simplicity in this sprint, we can use a synchronous wrapper or run_until_complete if needed,
    # OR better: keep the task simple and use a synchronous DB session if possible, 
    # but our stack is async.
    
    # However, since we are in a separate process/worker, we can run async code via asyncio.run() 
    # if we need to reuse our async service logic.
    
    # For now, let's implement the logic to update status and set dummy content.
    asyncio.run(process_reply_task(message_id))
    return f"Reply generated for {message_id}"


async def process_reply_task(message_id: str):
    # Create a fresh engine for this task/loop to avoid sharing issues
    from core.config import settings
    from sqlalchemy.ext.asyncio import create_async_engine, async_sessionmaker, AsyncSession
    
    engine = create_async_engine(settings.DATABASE_URL, echo=False)
    async_session = async_sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)
    
    try:
        async with async_session() as session:
            # 1. Fetch message
            result = await session.execute(select(Message).where(Message.id == uuid.UUID(message_id)))
            message = result.scalars().first()
            
            if not message:
                return  # Should handle error/logging
                
            # 2. Update status to PROCESSING
            message.status = "processing"
            await session.commit()
            
            # 3. Simulate generation delay
            import random
            delay = random.randint(10, 15)
            await asyncio.sleep(delay)
            
            # 4. Set dummy content and DONE
            message.content = "This is a mock response generated after a delay."
            message.status = "done"
            message.latency_ms = delay * 1000
            message.provider = "dummy"
            
            await session.commit()
    finally:
        await engine.dispose()
