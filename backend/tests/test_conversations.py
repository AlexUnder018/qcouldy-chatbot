"""Tests for conversation endpoints."""

import pytest
from httpx import AsyncClient


@pytest.mark.asyncio
async def test_create_conversation(client: AsyncClient, auth_headers: dict):
    """Test creating a new conversation."""
    response = await client.post(
        "/api/conversations",
        json={"title": "My Test Chat"},
        headers=auth_headers,
    )

    assert response.status_code == 201
    data = response.json()
    assert data["title"] == "My Test Chat"
    assert "id" in data
    assert "created_at" in data


@pytest.mark.asyncio
async def test_create_conversation_without_title(client: AsyncClient, auth_headers: dict):
    """Test creating conversation without title."""
    response = await client.post(
        "/api/conversations",
        json={},
        headers=auth_headers,
    )

    assert response.status_code == 201
    data = response.json()
    assert data["title"] is None


@pytest.mark.asyncio
async def test_list_conversations(client: AsyncClient, auth_headers: dict, test_conversation):
    """Test listing conversations."""
    response = await client.get(
        "/api/conversations",
        headers=auth_headers,
    )

    assert response.status_code == 200
    data = response.json()
    assert "items" in data
    assert "total" in data
    assert len(data["items"]) >= 1
    assert data["items"][0]["title"] == "Test Conversation"


@pytest.mark.asyncio
async def test_list_conversations_pagination(client: AsyncClient, auth_headers: dict):
    """Test conversation list pagination."""
    # Create multiple conversations
    for i in range(5):
        await client.post(
            "/api/conversations",
            json={"title": f"Chat {i}"},
            headers=auth_headers,
        )

    # Get first page
    response = await client.get(
        "/api/conversations?page=1&limit=3",
        headers=auth_headers,
    )

    assert response.status_code == 200
    data = response.json()
    assert len(data["items"]) == 3
    assert data["total"] >= 5


@pytest.mark.asyncio
async def test_get_conversation_detail(
    client: AsyncClient, auth_headers: dict, test_conversation
):
    """Test getting conversation details."""
    response = await client.get(
        f"/api/conversations/{test_conversation.id}",
        headers=auth_headers,
    )

    assert response.status_code == 200
    data = response.json()
    assert data["id"] == str(test_conversation.id)
    assert data["title"] == "Test Conversation"
    assert "messages" in data


@pytest.mark.asyncio
async def test_get_nonexistent_conversation(client: AsyncClient, auth_headers: dict):
    """Test getting non-existent conversation returns 404."""
    fake_id = "00000000-0000-0000-0000-000000000000"
    response = await client.get(
        f"/api/conversations/{fake_id}",
        headers=auth_headers,
    )

    assert response.status_code == 404


@pytest.mark.asyncio
async def test_delete_conversation(client: AsyncClient, auth_headers: dict):
    """Test deleting a conversation."""
    # Create conversation
    create_response = await client.post(
        "/api/conversations",
        json={"title": "To Delete"},
        headers=auth_headers,
    )
    conv_id = create_response.json()["id"]

    # Delete it
    response = await client.delete(
        f"/api/conversations/{conv_id}",
        headers=auth_headers,
    )

    assert response.status_code == 204

    # Verify it's gone
    get_response = await client.get(
        f"/api/conversations/{conv_id}",
        headers=auth_headers,
    )
    assert get_response.status_code == 404


@pytest.mark.asyncio
async def test_user_cannot_access_other_user_conversation(
    client: AsyncClient, test_conversation
):
    """Test user cannot access another user's conversation."""
    # Register and login as different user
    await client.post(
        "/api/auth/register",
        json={"email": "other@example.com", "password": "pass123"},
    )
    login_response = await client.post(
        "/api/auth/login",
        json={"email": "other@example.com", "password": "pass123"},
    )
    other_headers = {
        "Authorization": f"Bearer {login_response.json()['access_token']}"
    }

    # Try to access first user's conversation
    response = await client.get(
        f"/api/conversations/{test_conversation.id}",
        headers=other_headers,
    )

    assert response.status_code == 404
