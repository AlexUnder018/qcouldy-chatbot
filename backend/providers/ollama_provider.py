"""Ollama LLM Provider with retry and timeout handling."""

import asyncio
import json
import time
from typing import List, Dict, Tuple, AsyncGenerator
import httpx
from core.config import settings


class OllamaProvider:
    """Provider for Ollama LLM with retry logic and health checks."""

    def __init__(
        self,
        base_url: str = None,
        model: str = None,
        timeout: float = 60.0,
    ):
        """Initialize Ollama provider.
        
        Args:
            base_url: Ollama API base URL (default from settings)
            model: Model name (default from settings)
            timeout: Request timeout in seconds
        """
        self.base_url = base_url or settings.OLLAMA_BASE_URL
        self.model = model or settings.OLLAMA_MODEL
        self.timeout = timeout

    async def generate(
        self,
        messages: List[Dict[str, str]],
        temperature: float = 0.7,
        max_retries: int = 3,
    ) -> Tuple[str, int]:
        """Generate response from Ollama with retry logic.
        
        Args:
            messages: List of message dicts with 'role' and 'content'
            temperature: Sampling temperature (0.0-1.0)
            max_retries: Maximum number of retry attempts
            
        Returns:
            Tuple of (response_text, latency_ms)
            
        Raises:
            Exception: If generation fails after all retries
        """
        start_time = time.time()
        last_error = None

        for attempt in range(max_retries):
            try:
                async with httpx.AsyncClient(timeout=self.timeout) as client:
                    payload = {
                        "model": self.model,
                        "messages": messages,
                        "stream": False,
                        "options": {"temperature": temperature},
                    }
                    
                    # Debug logging
                    import logging
                    import json
                    logger = logging.getLogger(__name__)
                    logger.info(f"Sending to Ollama - Message count: {len(messages)}")
                    logger.info(f"Full messages payload: {json.dumps(messages, indent=2)}")

                    response = await client.post(
                        f"{self.base_url}/api/chat",
                        json=payload,
                    )
                    response.raise_for_status()

                    result = response.json()
                    
                    # Debug logging
                    logger.info(f"Ollama eval_count: {result.get('eval_count')}, content length: {len(result.get('message', {}).get('content', ''))}")
                    
                    content = result.get("message", {}).get("content", "").strip()

                    if not content:
                        logger.error(f"Empty content! Full response: {result}")
                        raise Exception("Empty response from Ollama")

                    latency_ms = int((time.time() - start_time) * 1000)
                    return content, latency_ms

            except (httpx.TimeoutException, httpx.HTTPStatusError, Exception) as e:
                last_error = e
                if attempt < max_retries - 1:
                    # Exponential backoff: 1s, 2s, 4s
                    wait_time = 2**attempt
                    await asyncio.sleep(wait_time)
                continue

        # All retries failed
        raise Exception(
            f"Ollama generation failed after {max_retries} attempts: {last_error}"
        )

    async def generate_stream(
        self,
        messages: List[Dict[str, str]],
        temperature: float = 0.7,
    ) -> AsyncGenerator[str, None]:
        """Generate response from Ollama with streaming.
        
        Args:
            messages: List of message dicts with 'role' and 'content'
            temperature: Sampling temperature (0.0-1.0)
            
        Yields:
            Response text chunks as they are generated
            
        Raises:
            Exception: If generation fails
        """
        try:
            async with httpx.AsyncClient(timeout=self.timeout) as client:
                payload = {
                    "model": self.model,
                    "messages": messages,
                    "stream": True,  # Enable streaming
                    "options": {"temperature": temperature},
                }

                async with client.stream(
                    "POST",
                    f"{self.base_url}/api/chat",
                    json=payload,
                ) as response:
                    response.raise_for_status()
                    
                    async for line in response.aiter_lines():
                        if line.strip():
                            try:
                                data = json.loads(line)
                                
                                # Ollama returns chunks with 'message' field
                                if "message" in data:
                                    content = data["message"].get("content", "")
                                    if content:
                                        yield content
                                
                                # Check if done
                                if data.get("done", False):
                                    break
                                    
                            except json.JSONDecodeError:
                                continue
                                
        except Exception as e:
            raise Exception(f"Ollama streaming failed: {e}")

    async def health_check(self) -> bool:
        """Check if Ollama is reachable.
        
        Returns:
            True if Ollama is healthy, False otherwise
        """
        try:
            async with httpx.AsyncClient(timeout=5.0) as client:
                response = await client.get(f"{self.base_url}/api/tags")
                response.raise_for_status()
                return True
        except Exception:
            return False
