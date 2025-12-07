"""LLM client port - Abstract interface for language model interactions."""
from typing import Protocol


class LLMClient(Protocol):
    """Port for LLM generation.

    Implementations must be adapter-specific (e.g., Ollama, OpenAI, Anthropic).
    """

    async def generate(
        self, prompt: str, system_prompt: str | None = None, timeout: float = 120.0
    ) -> str:
        """Generate text completion from the LLM.

        Args:
            prompt: User prompt
            system_prompt: Optional system instructions
            timeout: Request timeout in seconds

        Returns:
            Generated text response

        Raises:
            GenerationError: If generation fails
            RateLimitError: If rate limit is exceeded
        """
        ...
