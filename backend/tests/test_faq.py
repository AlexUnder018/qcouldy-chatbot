"""Tests for FAQ endpoints and service."""

import pytest
from httpx import AsyncClient
from services.faq_service import FAQService


@pytest.mark.asyncio
async def test_create_faq_as_admin(client: AsyncClient, admin_headers: dict):
    """Test creating FAQ as admin."""
    response = await client.post(
        "/api/admin/faq",
        json={
            "title": "How to reset password",
            "content": "Click on 'Forgot Password' link on login page.",
            "tags": "password, reset, login",
        },
        headers=admin_headers,
    )

    assert response.status_code == 201
    data = response.json()
    assert data["title"] == "How to reset password"
    assert "id" in data


@pytest.mark.asyncio
async def test_create_faq_as_user_forbidden(client: AsyncClient, auth_headers: dict):
    """Test that regular user cannot create FAQ."""
    response = await client.post(
        "/api/admin/faq",
        json={
            "title": "Test FAQ",
            "content": "Test content",
        },
        headers=auth_headers,
    )

    assert response.status_code == 403


@pytest.mark.asyncio
async def test_list_faqs_as_admin(client: AsyncClient, admin_headers: dict, test_faq):
    """Test listing FAQs as admin."""
    response = await client.get(
        "/api/admin/faq",
        headers=admin_headers,
    )

    assert response.status_code == 200
    data = response.json()
    assert "items" in data
    assert len(data["items"]) >= 1


@pytest.mark.asyncio
async def test_get_faq_by_id(client: AsyncClient, admin_headers: dict, test_faq):
    """Test getting FAQ by ID."""
    response = await client.get(
        f"/api/admin/faq/{test_faq.id}",
        headers=admin_headers,
    )

    assert response.status_code == 200
    data = response.json()
    assert data["id"] == str(test_faq.id)
    assert data["title"] == "Test FAQ"


@pytest.mark.asyncio
async def test_delete_faq(client: AsyncClient, admin_headers: dict, test_faq):
    """Test deleting FAQ."""
    response = await client.delete(
        f"/api/admin/faq/{test_faq.id}",
        headers=admin_headers,
    )

    assert response.status_code == 204

    # Verify it's deleted
    get_response = await client.get(
        f"/api/admin/faq/{test_faq.id}",
        headers=admin_headers,
    )
    assert get_response.status_code == 404


@pytest.mark.asyncio
async def test_faq_search_relevant(db_session, test_faq):
    """Test FAQ search functionality."""
    from db.models import FAQItem
    
    # Create more FAQs
    faq1 = FAQItem(
        title="Business Hours",
        content="We are open Monday-Friday, 9 AM to 5 PM.",
        tags="hours, schedule",
    )
    faq2 = FAQItem(
        title="Contact Support",
        content="Email us at support@example.com",
        tags="contact, email",
    )
    db_session.add(faq1)
    db_session.add(faq2)
    await db_session.commit()

    # Search for "hours"
    results = await FAQService.search_relevant(db_session, "business hours", limit=5)

    assert len(results) > 0
    # Should find the Business Hours FAQ
    found_titles = [faq.title for faq in results]
    assert "Business Hours" in found_titles


@pytest.mark.asyncio
async def test_faq_format_context(db_session):
    """Test FAQ context formatting."""
    from db.models import FAQItem
    
    faq1 = FAQItem(
        title="FAQ 1",
        content="Content 1",
    )
    faq2 = FAQItem(
        title="FAQ 2",
        content="Content 2",
    )

    context = FAQService.format_context([faq1, faq2])

    assert "knowledge base" in context.lower()
    assert "FAQ 1" in context
    assert "Content 1" in context
    assert "FAQ 2" in context
    assert "Content 2" in context


@pytest.mark.asyncio
async def test_faq_search_empty_query(db_session):
    """Test FAQ search with empty query returns empty."""
    results = await FAQService.search_relevant(db_session, "", limit=5)

    assert len(results) == 0


@pytest.mark.asyncio
async def test_faq_search_no_matches(db_session, test_faq):
    """Test FAQ search with no matches."""
    results = await FAQService.search_relevant(db_session, "xyznonexistent", limit=5)

    assert len(results) == 0
