"""
Google Gemini LLM Service — cloud-hosted LLM inference for deployment.

Replaces local Ollama inference with Google Gemini API (`langchain-google-genai`)
using a single configurable model (`settings.GEMINI_MODEL`, default: gemini-2.5-flash)
across all agent stages so the stack deploys cleanly without local GPU/model hosting.
"""

import logging
import httpx
from typing import TypeVar, Type

from pydantic import BaseModel
from tenacity import retry, wait_exponential, stop_after_attempt, retry_if_exception_type
from aiolimiter import AsyncLimiter
from langchain_google_genai import ChatGoogleGenerativeAI
from google.genai.errors import APIError

from backend.core.config import settings

logger = logging.getLogger(__name__)

T = TypeVar("T", bound=BaseModel)

MODEL_DEFAULT = "gemini-3.5-flash-lite"


def _build_llm(
    model: str,
    api_key: str,
) -> ChatGoogleGenerativeAI:
    """Build a ChatGoogleGenerativeAI client configured for structured JSON output."""
    return ChatGoogleGenerativeAI(
        model=model,
        google_api_key=api_key,
    )


class GeminiService:
    """
    Wrapper around ChatGoogleGenerativeAI that provides:
    - Lazy client initialization (safe to import without an API key configured)
    - Pydantic structured-output enforcement
    - Automatic retry with exponential back-off
    - Per-instance async rate limiting
    """

    def __init__(
        self,
        model: str | None = None,
        api_key: str | None = None,
        temperature: float = 0.1,
    ):
        self.model = model or settings.GEMINI_MODEL
        self.api_key = api_key if api_key is not None else settings.GEMINI_API_KEY
        self.temperature = temperature
        self._llm: ChatGoogleGenerativeAI | None = None
        self._limiter: AsyncLimiter | None = None
        if not self.api_key:
            logger.warning("GEMINI_API_KEY is not set; GeminiService calls will fail until configured.")
        logger.info("GeminiService initialized with model=%s", self.model)

    @property
    def llm(self) -> ChatGoogleGenerativeAI:
        if self._llm is None:
            if not self.api_key:
                raise RuntimeError(
                    "GEMINI_API_KEY is not configured. Set GEMINI_API_KEY in your environment or .env file."
                )
            self._llm = _build_llm(self.model, self.api_key)
        return self._llm

    @llm.setter
    def llm(self, value: ChatGoogleGenerativeAI) -> None:
        self._llm = value

    @property
    def limiter(self) -> AsyncLimiter:
        if self._limiter is None:
            self._limiter = AsyncLimiter(15, 1)
        return self._limiter

    @retry(
        wait=wait_exponential(multiplier=1, min=1, max=20),
        stop=stop_after_attempt(4),
        retry=retry_if_exception_type((httpx.HTTPError, APIError, ValueError)),
    )
    async def generate_structured_output(
        self, prompt: str, schema: Type[T], api_key: str | None = None
    ) -> T:
        """
        Invoke the Gemini LLM and parse the response into the given Pydantic schema.
        Uses an optional per-repository api_key if supplied, else the server default.
        """
        llm_client = _build_llm(self.model, api_key) if api_key else self.llm
        async with self.limiter:
            structured_llm = llm_client.with_structured_output(schema)
            try:
                result = await structured_llm.ainvoke(prompt)
                if result is None:
                    raise ValueError("Gemini returned empty structured output")
                return result
            except Exception as e:
                logger.error("Failed to parse structured output from Gemini (%s): %s", self.model, e)
                raise ValueError(f"AI response did not match schema: {e}")


# ---------------------------------------------------------------------------
# Shared service instance used across all AgentSystem stages
# ---------------------------------------------------------------------------
gemini_service = GeminiService()
llm_service = gemini_service
