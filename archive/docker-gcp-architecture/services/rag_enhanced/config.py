"""Configuration for RAG Enhanced Service"""

import os
from dataclasses import dataclass


@dataclass
class Config:
    """RAG Service configuration"""

    qdrant_url: str
    llm_base_url: str
    llm_model: str
    embedding_model: str
    max_context_tokens: int
    temperature: float
    top_k: int

    @classmethod
    def from_env(cls) -> "Config":
        """Load configuration from environment variables"""
        return cls(
            qdrant_url=os.getenv("QDRANT_URL", "http://localhost:6333"),
            llm_base_url=os.getenv("LLM_BASE_URL", "http://ollama:11434"),
            llm_model=os.getenv("LLM_MODEL", "llama3.2"),
            embedding_model=os.getenv("EMB_MODEL", "sentence-transformers/all-MiniLM-L6-v2"),
            max_context_tokens=int(os.getenv("MAX_CONTEXT_TOKENS", "3000")),
            temperature=float(os.getenv("LLM_TEMPERATURE", "0.7")),
            top_k=int(os.getenv("SEARCH_TOP_K", "5")),
        )
