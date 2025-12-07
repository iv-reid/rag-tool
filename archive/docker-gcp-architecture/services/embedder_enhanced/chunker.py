"""Document Chunking Service"""

from dataclasses import dataclass
from typing import List


@dataclass
class ChunkingConfig:
    """Chunking configuration"""
    chunk_size: int = 600  # tokens
    chunk_overlap: int = 100  # tokens


@dataclass
class Chunk:
    """Text chunk with metadata"""
    text: str
    start_pos: int
    end_pos: int


class DocumentChunker:
    """
    Chunks documents into overlapping segments for embedding.

    Uses simple word-based chunking with overlap to maintain context.
    """

    def __init__(self, config: ChunkingConfig):
        self.config = config

    def chunk_text(self, text: str) -> List[Chunk]:
        """
        Chunk text into overlapping segments.

        Args:
            text: Input text to chunk

        Returns:
            List of text chunks with metadata
        """
        # Simple word-based chunking (approximation of tokens)
        words = text.split()

        if len(words) <= self.config.chunk_size:
            # Document is small enough, return as single chunk
            return [Chunk(text=text, start_pos=0, end_pos=len(text))]

        chunks = []
        start_idx = 0

        while start_idx < len(words):
            # Get chunk of words
            end_idx = min(start_idx + self.config.chunk_size, len(words))
            chunk_words = words[start_idx:end_idx]
            chunk_text = " ".join(chunk_words)

            # Calculate character positions (approximate)
            start_pos = sum(len(w) + 1 for w in words[:start_idx])
            end_pos = start_pos + len(chunk_text)

            chunks.append(
                Chunk(
                    text=chunk_text,
                    start_pos=start_pos,
                    end_pos=end_pos,
                )
            )

            # Move to next chunk with overlap
            if end_idx >= len(words):
                break

            start_idx += self.config.chunk_size - self.config.chunk_overlap

        return chunks
