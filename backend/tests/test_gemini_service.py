"""Tests for the Google Gemini LLM service."""
import pytest
import tenacity
from unittest.mock import patch, AsyncMock, MagicMock
from pydantic import BaseModel

from backend.services.gemini_service import GeminiService


class DummySchema(BaseModel):
    result: str
    score: float = 0.0


class TestGeminiService:
    """Test GeminiService with mocked ChatGoogleGenerativeAI calls."""

    @pytest.fixture
    def svc(self):
        with patch("backend.services.gemini_service.ChatGoogleGenerativeAI") as mock_chat:
            service = GeminiService(model="gemini-3.5-flash-lite", api_key="test-gemini-key")
            yield service, mock_chat

    @pytest.mark.asyncio
    async def test_generate_structured_output_success(self, svc):
        service, mock_chat = svc
        expected = DummySchema(result="success", score=0.95)
        mock_structured = AsyncMock()
        mock_structured.ainvoke.return_value = expected
        mock_chat.return_value.with_structured_output = MagicMock(return_value=mock_structured)

        result = await service.generate_structured_output("test prompt", DummySchema)
        assert result.result == "success"
        assert result.score == 0.95
        mock_chat.assert_called_once_with(
            model="gemini-3.5-flash-lite",
            google_api_key="test-gemini-key",
        )

    @pytest.mark.asyncio
    async def test_generate_structured_output_raises_on_failure(self, svc):
        service, mock_chat = svc
        mock_structured = AsyncMock()
        mock_structured.ainvoke.side_effect = Exception("Parse error")
        mock_chat.return_value.with_structured_output = MagicMock(return_value=mock_structured)

        with pytest.raises(tenacity.RetryError):
            await service.generate_structured_output("bad prompt", DummySchema)

    @pytest.mark.asyncio
    async def test_missing_api_key_fails_fast(self):
        with patch("backend.services.gemini_service.settings") as mock_settings:
            mock_settings.GEMINI_MODEL = "gemini-3.5-flash-lite"
            mock_settings.GEMINI_API_KEY = None
            service = GeminiService()
            with pytest.raises(RuntimeError, match="GEMINI_API_KEY is not configured"):
                await service.generate_structured_output("test prompt", DummySchema)

    @pytest.mark.asyncio
    async def test_model_name_stored(self, svc):
        service, _ = svc
        assert service.model == "gemini-3.5-flash-lite"

    @pytest.mark.asyncio
    async def test_rate_limiter_created_on_access(self, svc):
        service, _ = svc
        assert service._limiter is None
        limiter = service.limiter
        assert limiter is not None
        assert service.limiter is limiter

    @pytest.mark.asyncio
    async def test_default_model_from_settings(self):
        """GeminiService with no model arg should use settings.GEMINI_MODEL."""
        with patch("backend.services.gemini_service.settings") as mock_settings:
            mock_settings.GEMINI_MODEL = "gemini-3.5-flash-lite"
            mock_settings.GEMINI_API_KEY = "dummy-key"
            service = GeminiService()
            assert service.model == "gemini-3.5-flash-lite"
            assert service.api_key == "dummy-key"
