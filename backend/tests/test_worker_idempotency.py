"""Tests for worker idempotency."""

import pytest
import uuid
from unittest.mock import patch, AsyncMock
from workers.tasks import process_reply_task
from db.models import Message, Conversation


@pytest.mark.asyncio
async def test_worker_idempotency_skips_done_message(
    db_session, test_conversation
):
    """Test that worker skips processing if message is already done."""
    # Create a message that's already done
    message = Message(
        conversation_id=test_conversation.id,
        role="assistant",
        content="Already processed",
        status="done",
        latency_ms=1000,
        provider="ollama",
    )
    db_session.add(message)
    await db_session.commit()
    await db_session.refresh(message)

    # Mock OllamaProvider to track if it's called
    with patch("workers.tasks.OllamaProvider") as mock_provider:
        mock_instance = AsyncMock()
        mock_provider.return_value = mock_instance

        # Run the worker task
        await process_reply_task(str(message.id))

        # Verify OllamaProvider was NOT called
        mock_instance.generate.assert_not_called()

    # Verify message is still done with original content
    await db_session.refresh(message)
    assert message.status == "done"
    assert message.content == "Already processed"


@pytest.mark.asyncio
async def test_worker_processes_queued_message(
    db_session, test_conversation
):
    """Test that worker processes queued message."""
    # Create a queued message
    message = Message(
        conversation_id=test_conversation.id,
        role="assistant",
        content="",
        status="queued",
    )
    db_session.add(message)
    await db_session.commit()
    await db_session.refresh(message)

    # Mock OllamaProvider
    with patch("workers.tasks.OllamaProvider") as mock_provider:
        mock_instance = AsyncMock()
        mock_instance.generate = AsyncMock(
            return_value=("Generated response", 2000)
        )
        mock_provider.return_value = mock_instance

        # Mock cache service
        with patch("workers.tasks.CacheService") as mock_cache:
            mock_cache_instance = AsyncMock()
            mock_cache_instance.get_last_messages = AsyncMock(return_value=None)
            mock_cache_instance.set_last_messages = AsyncMock(return_value=True)
            mock_cache_instance.invalidate_conversation = AsyncMock(return_value=True)
            mock_cache.return_value = mock_cache_instance

            # Mock FAQ service
            with patch("workers.tasks.FAQService") as mock_faq:
                mock_faq_instance = AsyncMock()
                mock_faq_instance.search_relevant = AsyncMock(return_value=[])
                mock_faq_instance.format_context = AsyncMock(return_value="")
                mock_faq.return_value = mock_faq_instance

                # Run the worker task
                await process_reply_task(str(message.id))

    # Verify message was processed
    await db_session.refresh(message)
    assert message.status == "done"
    assert message.content == "Generated response"
    assert message.latency_ms == 2000
    assert message.provider == "ollama"


@pytest.mark.asyncio
async def test_worker_handles_generation_error(
    db_session, test_conversation
):
    """Test that worker handles generation errors properly."""
    # Create a queued message
    message = Message(
        conversation_id=test_conversation.id,
        role="assistant",
        content="",
        status="queued",
    )
    db_session.add(message)
    await db_session.commit()
    await db_session.refresh(message)

    # Mock OllamaProvider to raise error
    with patch("workers.tasks.OllamaProvider") as mock_provider:
        mock_instance = AsyncMock()
        mock_instance.generate = AsyncMock(
            side_effect=Exception("Ollama connection failed")
        )
        mock_provider.return_value = mock_instance

        # Mock cache and FAQ services
        with patch("workers.tasks.CacheService") as mock_cache:
            mock_cache_instance = AsyncMock()
            mock_cache_instance.get_last_messages = AsyncMock(return_value=None)
            mock_cache_instance.set_last_messages = AsyncMock(return_value=True)
            mock_cache.return_value = mock_cache_instance

            with patch("workers.tasks.FAQService") as mock_faq:
                mock_faq_instance = AsyncMock()
                mock_faq_instance.search_relevant = AsyncMock(return_value=[])
                mock_faq_instance.format_context = AsyncMock(return_value="")
                mock_faq.return_value = mock_faq_instance

                # Run the worker task (should not raise)
                try:
                    await process_reply_task(str(message.id))
                except Exception:
                    pass  # Expected to raise, but should mark message as failed

    # Verify message was marked as failed
    await db_session.refresh(message)
    assert message.status == "failed"
    assert message.error is not None
    assert "Ollama connection failed" in message.error


@pytest.mark.asyncio
async def test_worker_updates_status_to_processing(
    db_session, test_conversation
):
    """Test that worker updates status to processing before generation."""
    # Create a queued message
    message = Message(
        conversation_id=test_conversation.id,
        role="assistant",
        content="",
        status="queued",
    )
    db_session.add(message)
    await db_session.commit()
    await db_session.refresh(message)

    # Track status changes
    status_changes = []

    original_commit = db_session.commit

    async def track_commit():
        await db_session.refresh(message)
        status_changes.append(message.status)
        await original_commit()

    with patch.object(db_session, "commit", side_effect=track_commit):
        with patch("workers.tasks.OllamaProvider") as mock_provider:
            mock_instance = AsyncMock()
            mock_instance.generate = AsyncMock(
                return_value=("Response", 1000)
            )
            mock_provider.return_value = mock_instance

            with patch("workers.tasks.CacheService") as mock_cache:
                mock_cache_instance = AsyncMock()
                mock_cache_instance.get_last_messages = AsyncMock(return_value=None)
                mock_cache_instance.set_last_messages = AsyncMock(return_value=True)
                mock_cache_instance.invalidate_conversation = AsyncMock(return_value=True)
                mock_cache.return_value = mock_cache_instance

                with patch("workers.tasks.FAQService") as mock_faq:
                    mock_faq_instance = AsyncMock()
                    mock_faq_instance.search_relevant = AsyncMock(return_value=[])
                    mock_faq_instance.format_context = AsyncMock(return_value="")
                    mock_faq.return_value = mock_faq_instance

                    await process_reply_task(str(message.id))

    # Verify status went through: processing -> done
    assert "processing" in status_changes
    assert "done" in status_changes
