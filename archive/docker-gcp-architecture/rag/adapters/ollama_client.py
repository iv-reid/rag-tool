"""Ollama LLM client adapter with retry and circuit breaker."""
import asyncio
import logging
from typing import Any

import httpx

from rag.adapters.resilience import CircuitBreaker, retry_with_backoff
from rag.domain.errors import GenerationError, RateLimitError

logger = logging.getLogger(__name__)


class OllamaClient:
    """Ollama LLM adapter with resilience patterns.

    Implements retry with exponential backoff and circuit breaker
    to handle transient failures gracefully.
    """

    def __init__(
        self,
        base_url: str,
        model: str,
        max_concurrent: int = 5,
        timeout: float = 120.0,
    ) -> None:
        """Initialize Ollama client.

        Args:
            base_url: Ollama server URL
            model: Model name (e.g., "llama3.1")
            max_concurrent: Maximum concurrent requests (bulkhead pattern)
            timeout: Request timeout in seconds
        """
        self._base_url = base_url.rstrip("/")
        self._model = model
        self._timeout = timeout
        self._semaphore = asyncio.Semaphore(max_concurrent)
        self._circuit_breaker = CircuitBreaker(
            failure_threshold=5, timeout=60.0, recovery_timeout=30.0
        )

    async def generate(
        self, prompt: str, system_prompt: str | None = None, timeout: float = 120.0
    ) -> str:
        """Generate completion from Ollama with resilience patterns.

        Args:
            prompt: User prompt
            system_prompt: Optional system instructions
            timeout: Request timeout

        Returns:
            Generated text

        Raises:
            GenerationError: If generation fails after retries
            RateLimitError: If rate limit is exceeded
        """
        # Apply bulkhead pattern (concurrency limit)
        async with self._semaphore:
            # Apply circuit breaker
            return await self._circuit_breaker.call(
                self._generate_with_retry, prompt, system_prompt, timeout
            )

    async def _generate_with_retry(
        self, prompt: str, system_prompt: str | None, timeout: float
    ) -> str:
        """Generate with retry logic.

        Args:
            prompt: User prompt
            system_prompt: System instructions
            timeout: Timeout in seconds

        Returns:
            Generated text

        Raises:
            GenerationError: If generation fails
        """

        async def _call_ollama() -> str:
            return await self._call_api(prompt, system_prompt, timeout)

        try:
            return await retry_with_backoff(
                _call_ollama, max_retries=3, initial_delay=1.0, max_delay=10.0
            )
        except Exception as e:
            logger.error(f"Ollama generation failed after retries: {e}")
            raise GenerationError(f"LLM generation failed: {e}") from e

    async def _call_api(
        self, prompt: str, system_prompt: str | None, timeout: float
    ) -> str:
        """Call Ollama API.

        Args:
            prompt: User prompt
            system_prompt: System instructions
            timeout: Timeout

        Returns:
            Generated response

        Raises:
            RateLimitError: If rate limited
            GenerationError: If request fails
        """
        payload = {
            "model": self._model,
            "prompt": prompt,
            "stream": False,
        }

        if system_prompt:
            payload["system"] = system_prompt

        try:
            async with httpx.AsyncClient(timeout=timeout) as client:
                response = await client.post(
                    f"{self._base_url}/api/generate", json=payload
                )

                # Handle rate limiting
                if response.status_code == 429:
                    raise RateLimitError("Ollama rate limit exceeded")

                response.raise_for_status()
                data = response.json()
                return str(data.get("response", "")).strip()

        except httpx.HTTPStatusError as e:
            if e.response.status_code == 429:
                raise RateLimitError("Ollama rate limit exceeded") from e
            raise GenerationError(f"HTTP error: {e}") from e
        except httpx.RequestError as e:
            raise GenerationError(f"Request error: {e}") from e
