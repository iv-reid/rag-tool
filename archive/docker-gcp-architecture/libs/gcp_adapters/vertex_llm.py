"""
Google Vertex AI LLM Adapter.

Replaces Ollama with Vertex AI Gemini API for LLM inference.
Supports streaming responses and maintains prompt template compatibility.
"""
import logging
import os
from typing import Optional, AsyncIterator

import vertexai
from vertexai.generative_models import GenerativeModel, GenerationConfig, Content, Part, HarmCategory, HarmBlockThreshold

logger = logging.getLogger(__name__)


class VertexLLM:
    """
    Vertex AI Gemini LLM implementation.

    Replaces Ollama for LLM inference with Google's Gemini models.
    Supports both streaming and non-streaming generation.
    """

    def __init__(
        self,
        project_id: Optional[str] = None,
        location: str = "us-central1",
        model_name: str = "gemini-1.5-flash",
        temperature: float = 0.7,
        max_output_tokens: int = 2048,
        top_p: float = 0.95,
        top_k: int = 40,
    ):
        """
        Initialize Vertex AI LLM client.

        Args:
            project_id: GCP project ID (defaults to env var GCP_PROJECT_ID)
            location: GCP region
            model_name: Gemini model name:
                - gemini-1.5-flash: Fast, cost-effective ($0.0001/1K chars)
                - gemini-1.5-pro: Advanced reasoning ($0.0025/1K chars)
                - gemini-1.0-pro: Legacy model
            temperature: Sampling temperature (0.0-1.0)
            max_output_tokens: Maximum tokens in response
            top_p: Nucleus sampling threshold
            top_k: Top-k sampling parameter
        """
        self.project_id = project_id or os.getenv("GCP_PROJECT_ID")
        if not self.project_id:
            raise ValueError("GCP_PROJECT_ID must be set")

        self.location = location
        self.model_name = model_name

        # Initialize Vertex AI
        vertexai.init(project=self.project_id, location=location)

        # Create generation config
        self.generation_config = GenerationConfig(
            temperature=temperature,
            max_output_tokens=max_output_tokens,
            top_p=top_p,
            top_k=top_k,
        )

        # Initialize model
        self.model = GenerativeModel(model_name)

        self.safety_settings = {
            HarmCategory.HARM_CATEGORY_HATE_SPEECH: HarmBlockThreshold.BLOCK_MEDIUM_AND_ABOVE,
            HarmCategory.HARM_CATEGORY_DANGEROUS_CONTENT: HarmBlockThreshold.BLOCK_MEDIUM_AND_ABOVE,
            HarmCategory.HARM_CATEGORY_SEXUALLY_EXPLICIT: HarmBlockThreshold.BLOCK_MEDIUM_AND_ABOVE,
            HarmCategory.HARM_CATEGORY_HARASSMENT: HarmBlockThreshold.BLOCK_MEDIUM_AND_ABOVE,
        }

        logger.info(
            "VertexLLM initialized",
            extra={
                "project_id": self.project_id,
                "location": location,
                "model": model_name,
                "temperature": temperature,
                "max_tokens": max_output_tokens,
            },
        )

    async def generate(
        self,
        prompt: str,
        context: Optional[str] = None,
        system_instruction: Optional[str] = None,
    ) -> str:
        """
        Generate non-streaming response.

        Args:
            prompt: User prompt/question
            context: Optional context to include
            system_instruction: Optional system instruction

        Returns:
            Generated text response
        """
        # Build full prompt
        if context:
            full_prompt = f"Context:\n{context}\n\nQuestion: {prompt}"
        else:
            full_prompt = prompt

        # Check token count (rough estimate: 1 token ≈ 4 chars)
        estimated_tokens = len(full_prompt) // 4
        max_input_tokens = 1_000_000  # Gemini 1.5 Flash limit

        if estimated_tokens > max_input_tokens:
            raise ValueError(f"Prompt too long: ~{estimated_tokens} tokens > {max_input_tokens} limit")

        try:
            response = self.model.generate_content(
                full_prompt,
                generation_config=self.generation_config,
                safety_settings=self.safety_settings,
                stream=False,
            )

            generated_text = response.text

            logger.info(
                "LLM generation completed",
                extra={
                    "model": self.model_name,
                    "prompt_length": len(full_prompt),
                    "response_length": len(generated_text),
                },
            )

            return generated_text

        except Exception as e:
            logger.error(
                "LLM generation failed",
                extra={
                    "model": self.model_name,
                    "error": str(e),
                },
                exc_info=True,
            )
            raise

    async def generate_stream(
        self,
        prompt: str,
        context: Optional[str] = None,
        system_instruction: Optional[str] = None,
    ) -> AsyncIterator[str]:
        """
        Generate streaming response.

        Args:
            prompt: User prompt/question
            context: Optional context to include
            system_instruction: Optional system instruction

        Yields:
            Text chunks as they are generated
        """
        # Build full prompt
        if context:
            full_prompt = f"Context:\n{context}\n\nQuestion: {prompt}"
        else:
            full_prompt = prompt

        try:
            # Generate streaming response
            response = self.model.generate_content(
                full_prompt,
                generation_config=self.generation_config,
                stream=True,
            )

            total_chunks = 0
            total_chars = 0

            for chunk in response:
                if chunk.text:
                    total_chunks += 1
                    total_chars += len(chunk.text)
                    yield chunk.text

            logger.info(
                "Streaming generation completed",
                extra={
                    "model": self.model_name,
                    "prompt_length": len(full_prompt),
                    "total_chunks": total_chunks,
                    "total_chars": total_chars,
                },
            )

        except Exception as e:
            logger.error(
                "Streaming generation failed",
                extra={
                    "model": self.model_name,
                    "error": str(e),
                },
                exc_info=True,
            )
            raise

    async def generate_with_template(
        self,
        template: str,
        context: str,
        stream: bool = True,
        **template_vars,
    ) -> AsyncIterator[str] | str:
        """
        Generate response using a prompt template.

        Args:
            template: Jinja2-style prompt template
            context: Retrieved context documents
            stream: Whether to stream response
            **template_vars: Variables to inject into template

        Returns:
            Streaming iterator or full response string
        """
        # Simple template substitution (can use Jinja2 for complex templates)
        prompt = template.format(context=context, **template_vars)

        if stream:
            return self.generate_stream(prompt)
        else:
            return await self.generate(prompt)

    def get_model_info(self) -> dict[str, str]:
        """
        Get model information.

        Returns:
            Dict with model details
        """
        return {
            "model_name": self.model_name,
            "provider": "vertex-ai",
            "location": self.location,
            "project_id": self.project_id,
        }

    def close(self):
        """Close client (no-op for Vertex AI)."""
        logger.info("VertexLLM closed")

    def __enter__(self):
        """Context manager entry."""
        return self

    def __exit__(self, exc_type, exc_val, exc_tb):
        """Context manager exit."""
        self.close()


class VertexLLMFactory:
    """
    Factory for creating VertexLLM instances.

    Useful for testing and dependency injection.
    """

    @staticmethod
    def create(
        project_id: Optional[str] = None,
        location: str = "us-central1",
        model_name: str = "gemini-1.5-flash",
        temperature: float = 0.7,
    ) -> VertexLLM:
        """
        Create VertexLLM instance.

        Args:
            project_id: GCP project ID
            location: GCP region
            model_name: Gemini model name
            temperature: Sampling temperature

        Returns:
            VertexLLM instance
        """
        return VertexLLM(
            project_id=project_id,
            location=location,
            model_name=model_name,
            temperature=temperature,
        )

    @staticmethod
    def create_from_env() -> VertexLLM:
        """
        Create VertexLLM from environment variables.

        Environment variables:
            - GCP_PROJECT_ID: Project ID
            - GCP_LOCATION: Region (default: us-central1)
            - LLM_MODEL: Model name (default: gemini-1.5-flash)
            - LLM_TEMPERATURE: Temperature (default: 0.7)

        Returns:
            VertexLLM instance
        """
        return VertexLLM(
            project_id=os.getenv("GCP_PROJECT_ID"),
            location=os.getenv("GCP_LOCATION", "us-central1"),
            model_name=os.getenv("LLM_MODEL", "gemini-1.5-flash"),
            temperature=float(os.getenv("LLM_TEMPERATURE", "0.7")),
        )
