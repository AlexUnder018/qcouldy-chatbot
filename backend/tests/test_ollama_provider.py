"""Tests for OllamaProvider."""

import pytest
from unittest.mock import AsyncMock, patch, MagicMock
from providers.ollama_provider import OllamaProvider


@pytest.mark.asyncio
async def test_ollama_generate_success():
    """Test successful generation from Ollama."""
    provider = OllamaProvider(
        base_url="http://test-ollama:11434",
        model="test-model",
        timeout=30,
    )

    mock_response = MagicMock()
    mock_response.json.return_value = {
        "message": {"content": "Hello! How can I help you?"}
    }
    mock_response.raise_for_status = MagicMock()

    with patch("httpx.AsyncClient") as mock_client:
        mock_client.return_value.__aenter__.return_value.post = AsyncMock(
            return_value=mock_response
        )

        messages = [
            {"role": "system", "content": "You are helpful."},
            {"role": "user", "content": "Hello!"},
        ]

        response, latency = await provider.generate(messages, temperature=0.7)

        assert response == "Hello! How can I help you?"
        assert latency > 0
        assert isinstance(latency, int)


@pytest.mark.asyncio
async def test_ollama_generate_empty_response():
    """Test handling of empty response from Ollama."""
    provider = OllamaProvider()

    mock_response = MagicMock()
    mock_response.json.return_value = {"message": {"content": ""}}
    mock_response.raise_for_status = MagicMock()

    with patch("httpx.AsyncClient") as mock_client:
        mock_client.return_value.__aenter__.return_value.post = AsyncMock(
            return_value=mock_response
        )

        messages = [{"role": "user", "content": "Test"}]

        with pytest.raises(Exception, match="Empty response"):
            await provider.generate(messages)


@pytest.mark.asyncio
async def test_ollama_generate_timeout():
    """Test timeout handling."""
    provider = OllamaProvider(timeout=1)

    with patch("httpx.AsyncClient") as mock_client:
        from httpx import TimeoutException

        mock_client.return_value.__aenter__.return_value.post = AsyncMock(
            side_effect=TimeoutException("Timeout")
        )

        messages = [{"role": "user", "content": "Test"}]

        with pytest.raises(Exception, match="failed after 3 attempts"):
            await provider.generate(messages, max_retries=3)


@pytest.mark.asyncio
async def test_ollama_generate_http_error():
    """Test HTTP error handling."""
    provider = OllamaProvider()

    with patch("httpx.AsyncClient") as mock_client:
        from httpx import HTTPStatusError, Response, Request

        mock_response = Response(
            status_code=500,
            text="Internal Server Error",
            request=Request("POST", "http://test"),
        )

        mock_client.return_value.__aenter__.return_value.post = AsyncMock(
            side_effect=HTTPStatusError(
                "Server error", request=mock_response.request, response=mock_response
            )
        )

        messages = [{"role": "user", "content": "Test"}]

        with pytest.raises(Exception, match="failed after 3 attempts"):
            await provider.generate(messages, max_retries=3)


@pytest.mark.asyncio
async def test_ollama_generate_retry_success():
    """Test successful generation after retry."""
    provider = OllamaProvider()

    mock_success_response = MagicMock()
    mock_success_response.json.return_value = {
        "message": {"content": "Success after retry"}
    }
    mock_success_response.raise_for_status = MagicMock()

    call_count = 0

    async def mock_post(*args, **kwargs):
        nonlocal call_count
        call_count += 1
        if call_count < 2:
            from httpx import TimeoutException

            raise TimeoutException("Timeout")
        return mock_success_response

    with patch("httpx.AsyncClient") as mock_client:
        mock_client.return_value.__aenter__.return_value.post = mock_post

        messages = [{"role": "user", "content": "Test"}]

        response, latency = await provider.generate(messages, max_retries=3)

        assert response == "Success after retry"
        assert call_count == 2  # Failed once, succeeded on second try


@pytest.mark.asyncio
async def test_ollama_health_check_success():
    """Test successful health check."""
    provider = OllamaProvider()

    mock_response = MagicMock()
    mock_response.raise_for_status = MagicMock()

    with patch("httpx.AsyncClient") as mock_client:
        mock_client.return_value.__aenter__.return_value.get = AsyncMock(
            return_value=mock_response
        )

        result = await provider.health_check()

        assert result is True


@pytest.mark.asyncio
async def test_ollama_health_check_failure():
    """Test failed health check."""
    provider = OllamaProvider()

    with patch("httpx.AsyncClient") as mock_client:
        mock_client.return_value.__aenter__.return_value.get = AsyncMock(
            side_effect=Exception("Connection failed")
        )

        result = await provider.health_check()

        assert result is False
