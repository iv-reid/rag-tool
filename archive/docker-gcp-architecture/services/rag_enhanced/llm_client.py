"""LLM Client for Ollama Integration"""

import httpx
from typing import Dict, Any, Optional

from shared.logging_config import get_logger

logger = get_logger(__name__)


class LLMClient:
    """
    Client for Ollama LLM API.

    Supports streaming and non-streaming generation.
    """

    def __init__(self, base_url: str, model: str, temperature: float = 0.7):
        """
        Initialize LLM client.

        Args:
            base_url: Ollama API base URL (e.g., http://ollama:11434)
            model: Model name (e.g., llama3.2)
            temperature: Sampling temperature (0.0-1.0)
        """
        self.base_url = base_url.rstrip("/")
        self.model = model
        self.temperature = temperature
        self.client = httpx.AsyncClient(timeout=120.0)

        logger.info("llm_client_initialized", base_url=base_url, model=model)

    async def generate(
        self,
        prompt: str,
        system: Optional[str] = None,
        max_tokens: Optional[int] = None,
    ) -> str:
        """
        Generate completion from prompt.

        Args:
            prompt: User prompt
            system: Optional system prompt
            max_tokens: Maximum tokens to generate

        Returns:
            Generated text
        """
        payload = {
            "model": self.model,
            "prompt": prompt,
            "stream": False,
            "options": {
                "temperature": self.temperature,
            },
        }

        if system:
            payload["system"] = system

        if max_tokens:
            payload["options"]["num_predict"] = max_tokens

        logger.info(
            "llm_generate_request",
            model=self.model,
            prompt_length=len(prompt),
            temperature=self.temperature,
        )

        try:
            response = await self.client.post(
                f"{self.base_url}/api/generate",
                json=payload,
            )
            response.raise_for_status()

            result = response.json()
            generated_text = result.get("response", "")

            logger.info(
                "llm_generate_success",
                model=self.model,
                response_length=len(generated_text),
                total_duration_ms=result.get("total_duration", 0) / 1_000_000,
            )

            return generated_text

        except httpx.HTTPStatusError as e:
            logger.error("llm_http_error", status_code=e.response.status_code, error=str(e))
            raise
        except Exception as e:
            logger.error("llm_generate_failed", error=str(e))
            raise

    async def chat(
        self,
        messages: list[Dict[str, str]],
        max_tokens: Optional[int] = None,
    ) -> str:
        """
        Generate completion using chat format.

        Args:
            messages: List of message dicts with 'role' and 'content'
            max_tokens: Maximum tokens to generate

        Returns:
            Generated text
        """
        payload = {
            "model": self.model,
            "messages": messages,
            "stream": False,
            "options": {
                "temperature": self.temperature,
            },
        }

        if max_tokens:
            payload["options"]["num_predict"] = max_tokens

        logger.info("llm_chat_request", model=self.model, message_count=len(messages))

        try:
            response = await self.client.post(
                f"{self.base_url}/api/chat",
                json=payload,
            )
            response.raise_for_status()

            result = response.json()
            generated_text = result.get("message", {}).get("content", "")

            logger.info(
                "llm_chat_success",
                model=self.model,
                response_length=len(generated_text),
            )

            return generated_text

        except httpx.HTTPStatusError as e:
            logger.error("llm_http_error", status_code=e.response.status_code, error=str(e))
            raise
        except Exception as e:
            logger.error("llm_chat_failed", error=str(e))
            raise

    async def close(self):
        """Close HTTP client"""
        await self.client.aclose()
