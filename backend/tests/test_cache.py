"""Tests for Redis cache service."""

import pytest
import uuid
from services.cache_service import CacheService


@pytest.mark.asyncio
async def test_cache_set_and_get():
    """Test setting and getting cached messages."""
    cache = CacheService()

    conversation_id = str(uuid.uuid4())
    messages = [
        {"role": "user", "content": "Hello"},
        {"role": "assistant", "content": "Hi there!"},
    ]

    # Set cache
    result = await cache.set_conversation_context(conversation_id, messages)
    assert result is True

    # Get cache
    cached = await cache.get_conversation_context(conversation_id)
    assert cached is not None
    assert len(cached) == 2
    assert cached[0]["role"] == "user"
    assert cached[1]["content"] == "Hi there!"


@pytest.mark.asyncio
async def test_cache_miss():
    """Test cache miss returns None."""
    cache = CacheService()

    conversation_id = str(uuid.uuid4())

    # Try to get non-existent cache
    cached = await cache.get_conversation_context(conversation_id)
    assert cached is None


@pytest.mark.asyncio
async def test_cache_invalidation():
    """Test cache invalidation."""
    cache = CacheService()

    conversation_id = str(uuid.uuid4())
    messages = [{"role": "user", "content": "Test"}]

    # Set cache
    await cache.set_conversation_context(conversation_id, messages)

    # Verify it's there
    cached = await cache.get_conversation_context(conversation_id)
    assert cached is not None

    # Invalidate
    result = await cache.invalidate_conversation(conversation_id)
    assert result is True

    # Verify it's gone
    cached = await cache.get_conversation_context(conversation_id)
    assert cached is None


@pytest.mark.asyncio
async def test_cache_ttl_expiration():
    """Test that cache expires after TTL."""
    import asyncio

    cache = CacheService()
    
    # Temporarily set short TTL
    original_ttl = cache.ttl
    cache.ttl = 1

    conversation_id = str(uuid.uuid4())
    messages = [{"role": "user", "content": "Test"}]

    # Set cache with short TTL
    await cache.set_conversation_context(conversation_id, messages)

    # Immediately should be there
    cached = await cache.get_conversation_context(conversation_id)
    assert cached is not None

    # Wait for expiration
    await asyncio.sleep(2)

    # Should be gone
    cached = await cache.get_conversation_context(conversation_id)
    assert cached is None
    
    # Restore original TTL
    cache.ttl = original_ttl


@pytest.mark.asyncio
async def test_cache_handles_complex_data():
    """Test cache handles complex message data."""
    cache = CacheService()

    conversation_id = str(uuid.uuid4())
    messages = [
        {
            "role": "user",
            "content": "Complex message with special chars: 你好, émojis 🎉",
        },
        {
            "role": "assistant",
            "content": "Response with\nnewlines\nand\ttabs",
        },
    ]

    # Set and get
    await cache.set_conversation_context(conversation_id, messages)
    cached = await cache.get_conversation_context(conversation_id)

    assert cached is not None
    assert cached[0]["content"] == messages[0]["content"]
    assert cached[1]["content"] == messages[1]["content"]

