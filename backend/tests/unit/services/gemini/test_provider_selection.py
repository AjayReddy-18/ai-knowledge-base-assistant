"""
Unit tests for environment-based provider selection in the app factory.

Validates that create_app() selects between stub and Gemini providers
based on the GEMINI_API_KEY environment variable, and that the overrides
dict always takes precedence.

Covers:
  - UT-340  No GEMINI_API_KEY → stub services used
  - UT-341  GEMINI_API_KEY set → Gemini services used
  - UT-342  GEMINI_API_KEY="" → ValueError raised
  - UT-343  GEMINI_API_KEY="   " → ValueError raised
  - UT-344  overrides dict takes precedence over env key

All Gemini service constructors are mocked to avoid requiring a real key.
"""

from __future__ import annotations

from unittest.mock import MagicMock, patch

import pytest

from app.services.interfaces.embedding_service import EmbeddingServiceInterface
from app.services.interfaces.llm_service import LLMServiceInterface


# =========================================================================
# UT-340 — No GEMINI_API_KEY → stubs used
# =========================================================================


class TestNoApiKey:
    def test_ut340_no_key_uses_stubs(self, monkeypatch):
        monkeypatch.delenv("GEMINI_API_KEY", raising=False)
        from app.main import create_app
        from app.services.stubs.stub_services import (
            StubEmbeddingService,
            StubLLMService,
        )

        app = create_app()

        ingestion = app.state.ingestion_service
        rag = app.state.rag_pipeline_service

        assert isinstance(
            ingestion._embedding_service, StubEmbeddingService
        )
        assert isinstance(rag._llm_service, StubLLMService)


# =========================================================================
# UT-341 — GEMINI_API_KEY set → Gemini services used
# =========================================================================


class TestApiKeySet:
    def test_ut341_valid_key_uses_gemini_services(self, monkeypatch):
        monkeypatch.setenv("GEMINI_API_KEY", "test-key-abc123")

        with patch(
            "app.main.GeminiEmbeddingService"
        ) as MockEmbedding, patch(
            "app.main.GeminiLLMService"
        ) as MockLLM:
            mock_embed_instance = MagicMock()
            mock_llm_instance = MagicMock()
            MockEmbedding.return_value = mock_embed_instance
            MockLLM.return_value = mock_llm_instance

            from app.main import create_app

            app = create_app()

            MockEmbedding.assert_called_once_with(api_key="test-key-abc123")
            MockLLM.assert_called_once_with(api_key="test-key-abc123")

            ingestion = app.state.ingestion_service
            assert ingestion._embedding_service is mock_embed_instance


# =========================================================================
# UT-342 — GEMINI_API_KEY="" → ValueError
# =========================================================================


class TestEmptyApiKey:
    def test_ut342_empty_key_raises_value_error(self, monkeypatch):
        monkeypatch.setenv("GEMINI_API_KEY", "")

        from app.main import create_app

        with pytest.raises(ValueError, match="(?i)GEMINI_API_KEY.*empty"):
            create_app()


# =========================================================================
# UT-343 — GEMINI_API_KEY="   " → ValueError
# =========================================================================


class TestWhitespaceApiKey:
    def test_ut343_whitespace_key_raises_value_error(self, monkeypatch):
        monkeypatch.setenv("GEMINI_API_KEY", "   ")

        from app.main import create_app

        with pytest.raises(ValueError, match="(?i)GEMINI_API_KEY.*empty"):
            create_app()


# =========================================================================
# UT-344 — overrides dict takes precedence
# =========================================================================


class TestOverridesPrecedence:
    def test_ut344_overrides_take_precedence_over_env(self, monkeypatch):
        monkeypatch.setenv("GEMINI_API_KEY", "test-key-abc123")

        mock_embedding = MagicMock()
        mock_llm = MagicMock()

        with patch(
            "app.main.GeminiEmbeddingService"
        ), patch("app.main.GeminiLLMService"):
            from app.main import create_app

            app = create_app(
                overrides={
                    EmbeddingServiceInterface: mock_embedding,
                    LLMServiceInterface: mock_llm,
                }
            )

            ingestion = app.state.ingestion_service
            rag = app.state.rag_pipeline_service

            assert ingestion._embedding_service is mock_embedding
            assert rag._llm_service is mock_llm
