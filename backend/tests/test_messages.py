"""Tests for message endpoints."""

import pytest
from httpx import AsyncClient
from unittest.mock import patch, AsyncMock


@pytest.mark.asyncio
async def test_send_message(client: AsyncClient, auth_headers: dict, test_conversation):
    """Test sending a message."""
    with patch("workers.tasks.generate_reply.delay") as mock_task:
        response = await client.post(
            f"/api/conversations/{test_conversation.id}/messages",
            json={"text": "Hello, bot!"},
            headers=auth_headers,
        )

        assert response.status_code == 201
        data = response.json()
        assert "message_id" in data
        assert data["status"] == "queued"

        # Verify task was triggered
        mock_task.assert_called_once()


@pytest.mark.asyncio
async def test_send_message_to_nonexistent_conversation(
    client: AsyncClient, auth_headers: dict
):
    """Test sending message to non-existent conversation fails."""
    fake_id = "00000000-0000-0000-0000-000000000000"

    with patch("workers.tasks.generate_reply.delay"):
        response = await client.post(
            f"/api/conversations/{fake_id}/messages",
            json={"text": "Hello!"},
            headers=auth_headers,
        )

        assert response.status_code == 404


@pytest.mark.asyncio
async def test_send_empty_message(client: AsyncClient, auth_headers: dict, test_conversation):
    """Test sending empty message fails validation."""
    response = await client.post(
        f"/api/conversations/{test_conversation.id}/messages",
        json={"text": ""},
        headers=auth_headers,
    )

    assert response.status_code == 422


@pytest.mark.asyncio
async def test_send_very_long_message(
    client: AsyncClient, auth_headers: dict, test_conversation
):
    """Test sending very long message (should be truncated or rejected)."""
    long_text = "x" * 10000  # 10k characters

    with patch("workers.tasks.generate_reply.delay"):
        response = await client.post(
            f"/api/conversations/{test_conversation.id}/messages",
            json={"text": long_text},
            headers=auth_headers,
        )

        # Should either accept (and truncate in worker) or reject
        assert response.status_code in [201, 422]


@pytest.mark.asyncio
async def test_get_message_status(
    client: AsyncClient, auth_headers: dict, test_conversation, db_session
):
    """Test getting message status."""
    from db.models import Message

    # Create a message directly in DB
    message = Message(
        conversation_id=test_conversation.id,
        role="assistant",
        content="Test response",
        status="done",
        latency_ms=1500,
        provider="ollama",
    )
    db_session.add(message)
    await db_session.commit()
    await db_session.refresh(message)

    # Get message status
    response = await client.get(
        f"/api/messages/{message.id}",
        headers=auth_headers,
    )

    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "done"
    assert data["content"] == "Test response"
    assert data["latency_ms"] == 1500
    assert data["provider"] == "ollama"


@pytest.mark.asyncio
async def test_message_flow_creates_user_and_assistant_messages(
    client: AsyncClient, auth_headers: dict, test_conversation, db_session
):
    """Test that sending a message creates both user and assistant messages."""
    from db.models import Message
    from sqlalchemy import select

    with patch("workers.tasks.generate_reply.delay"):
        response = await client.post(
            f"/api/conversations/{test_conversation.id}/messages",
            json={"text": "Test message"},
            headers=auth_headers,
        )

        assert response.status_code == 201

    # Check messages in DB
    result = await db_session.execute(
        select(Message)
        .where(Message.conversation_id == test_conversation.id)
        .order_by(Message.created_at)
    )
    messages = list(result.scalars().all())

    assert len(messages) == 2
    assert messages[0].role == "user"
    assert messages[0].content == "Test message"
    assert messages[0].status == "done"

    assert messages[1].role == "assistant"
    assert messages[1].content == ""
    assert messages[1].status == "queued"
