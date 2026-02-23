"""Redis cache service for conversation context."""

import json
from typing import List, Dict, Optional
import redis.asyncio as aioredis
from core.config import settings


class CacheService:
    """Service for Redis caching operations."""

    def __init__(self):
        """Initialize cache service."""
        self.redis_url = settings.REDIS_URL
        self.ttl = 120  # 2 minutes TTL

    async def get_conversation_context(
        self, conversation_id: str
    ) -> Optional[List[Dict[str, str]]]:
        """Get cached conversation context.
        
        Args:
            conversation_id: Conversation UUID
            
        Returns:
            List of message dicts or None if not cached
        """
        try:
            redis = aioredis.from_url(self.redis_url)
            key = f"conversation:{conversation_id}:context"
            
            data = await redis.get(key)
            await redis.aclose()
            
            if data:
                return json.loads(data)
            return None
        except Exception:
            return None

    async def set_conversation_context(
        self, conversation_id: str, messages: List[Dict[str, str]]
    ) -> bool:
        """Cache conversation context.
        
        Args:
            conversation_id: Conversation UUID
            messages: List of message dicts
            
        Returns:
            True if successful, False otherwise
        """
        try:
            redis = aioredis.from_url(self.redis_url)
            key = f"conversation:{conversation_id}:context"
            
            await redis.setex(
                key,
                self.ttl,
                json.dumps(messages),
            )
            await redis.aclose()
            return True
        except Exception:
            return False

    async def invalidate_conversation(self, conversation_id: str) -> bool:
        """Invalidate cached conversation context.
        
        Args:
            conversation_id: Conversation UUID
            
        Returns:
            True if successful, False otherwise
        """
        try:
            redis = aioredis.from_url(self.redis_url)
            key = f"conversation:{conversation_id}:context"
            
            await redis.delete(key)
            await redis.aclose()
            return True
        except Exception:
            return False
