from __future__ import annotations

from dataclasses import dataclass


@dataclass
class Chunk:
    index: int
    text: str
    token_count: int


class TextChunker:
    def __init__(self, chunk_size: int, overlap: int) -> None:
        self.chunk_size = chunk_size
        self.overlap = overlap

    def chunk(self, text: str) -> list[Chunk]:
        text = text.strip()
        if not text:
            return []

        words = text.split()
        step = self.chunk_size - self.overlap
        chunks: list[Chunk] = []
        start = 0
        index = 0

        while start < len(words):
            end = min(start + self.chunk_size, len(words))
            chunk_words = words[start:end]
            chunk_text = " ".join(chunk_words)

            chunks.append(
                Chunk(index=index, text=chunk_text, token_count=len(chunk_words))
            )

            index += 1

            if end >= len(words):
                break

            start += step

        return chunks
