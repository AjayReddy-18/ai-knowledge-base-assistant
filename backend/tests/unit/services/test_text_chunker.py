"""
Unit tests for the text chunking service.

Covers:
  - UT-010  Chunk text into segments of configured size
  - UT-011  Single chunk for short text
  - UT-012  Overlap correctness
  - UT-013  Empty text produces no chunks
  - UT-014  Chunk preserves word boundaries

Text chunking is pure deterministic logic — no external calls.
"""

from __future__ import annotations

import pytest

from app.services.text_chunker import TextChunker, Chunk


class TestTextChunker:

    def _make_text(self, word_count: int) -> str:
        """Generate text with *word_count* words for predictable token counting."""
        words = [f"word{i}" for i in range(word_count)]
        return " ".join(words)

    # --- UT-010 ---
    def test_ut010_chunks_text_into_configured_segments(self) -> None:
        """2000-token text with chunk_size=512, overlap=50 → multiple chunks."""
        chunker = TextChunker(chunk_size=512, overlap=50)
        text = self._make_text(2000)
        chunks = chunker.chunk(text)

        assert len(chunks) >= 4
        for chunk in chunks:
            assert chunk.token_count <= 512
            assert isinstance(chunk, Chunk)
            assert len(chunk.text) > 0

    # --- UT-011 ---
    def test_ut011_single_chunk_for_short_text(self) -> None:
        """100-token text → exactly 1 chunk containing all text."""
        chunker = TextChunker(chunk_size=512, overlap=50)
        text = self._make_text(100)
        chunks = chunker.chunk(text)

        assert len(chunks) == 1
        assert chunks[0].text == text
        assert chunks[0].token_count <= 512

    # --- UT-012 ---
    def test_ut012_overlap_correctness(self) -> None:
        """Consecutive chunks share *overlap* tokens at their boundaries."""
        chunker = TextChunker(chunk_size=512, overlap=50)
        text = self._make_text(1024)
        chunks = chunker.chunk(text)

        assert len(chunks) >= 2
        for i in range(1, len(chunks)):
            prev_end_words = chunks[i - 1].text.split()[-50:]
            curr_start_words = chunks[i].text.split()[:50]
            overlap_words = set(prev_end_words) & set(curr_start_words)
            assert len(overlap_words) > 0, (
                f"Chunks {i-1} and {i} have no overlap"
            )

    # --- UT-013 ---
    def test_ut013_empty_text_produces_no_chunks(self) -> None:
        """Empty string → 0 chunks."""
        chunker = TextChunker(chunk_size=512, overlap=50)
        chunks = chunker.chunk("")
        assert chunks == []

    def test_whitespace_only_produces_no_chunks(self) -> None:
        chunker = TextChunker(chunk_size=512, overlap=50)
        chunks = chunker.chunk("   \n\t  ")
        assert chunks == []

    # --- UT-014 ---
    def test_ut014_preserves_word_boundaries(self) -> None:
        """Chunk boundaries MUST NOT split words."""
        chunker = TextChunker(chunk_size=10, overlap=2)
        text = "the quick brown fox jumps over the lazy dog and more words follow"
        chunks = chunker.chunk(text)

        for chunk in chunks:
            first_char = chunk.text[0]
            last_char = chunk.text[-1]
            assert first_char != " ", "Chunk starts with space"
            assert last_char != " ", "Chunk ends with space"
            words = chunk.text.split()
            rejoined = " ".join(words)
            assert rejoined == chunk.text.strip(), "Chunk contains broken words"

    # --- Additional: chunk index is sequential ---
    def test_chunk_indices_are_sequential(self) -> None:
        chunker = TextChunker(chunk_size=512, overlap=50)
        text = self._make_text(2000)
        chunks = chunker.chunk(text)

        for i, chunk in enumerate(chunks):
            assert chunk.index == i

    # --- Additional: configurable parameters ---
    def test_custom_chunk_size(self) -> None:
        chunker = TextChunker(chunk_size=100, overlap=10)
        text = self._make_text(500)
        chunks = chunker.chunk(text)

        for chunk in chunks:
            assert chunk.token_count <= 100
