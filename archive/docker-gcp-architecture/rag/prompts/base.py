"""
Base prompt template class.
"""

from abc import ABC, abstractmethod
from typing import Dict, List, Any


class PromptTemplate(ABC):
    """Base class for RAG prompt templates."""

    def __init__(self):
        self.system_message = self._get_system_message()
        self.few_shot_examples = self._get_few_shot_examples()

    @abstractmethod
    def _get_system_message(self) -> str:
        """Get the system message for this template."""
        pass

    @abstractmethod
    def _get_few_shot_examples(self) -> List[Dict[str, str]]:
        """Get few-shot examples for this template."""
        pass

    @abstractmethod
    def format(self, **kwargs) -> str:
        """Format the prompt with given parameters."""
        pass

    def build_messages(self, user_query: str, context: List[str]) -> List[Dict[str, str]]:
        """
        Build message list for LLM API.

        Args:
            user_query: The user's question or request
            context: List of relevant context chunks from RAG

        Returns:
            List of message dicts with role and content
        """
        messages = [{"role": "system", "content": self.system_message}]

        # Add few-shot examples
        for example in self.few_shot_examples:
            messages.append({"role": "user", "content": example["user"]})
            messages.append({"role": "assistant", "content": example["assistant"]})

        # Add context and user query
        context_str = "\n\n".join([f"[Document {i+1}]\n{chunk}" for i, chunk in enumerate(context)])

        user_message = f"""Context from similar documents:

{context_str}

User Request:
{user_query}"""

        messages.append({"role": "user", "content": user_message})

        return messages
