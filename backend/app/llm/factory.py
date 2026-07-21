"""Selects an LLM provider from configuration (provider-agnostic).

Default is Mistral 7B Instruct over an OpenAI-compatible endpoint. If the
inference endpoint is unreachable / misconfigured, the lab falls back to the
deterministic mock provider (with a clear logged warning) so the research
platform stays usable and never crashes on a missing model server.

Resolution:
  mistral  -> Mistral endpoint (falls back to mock if unreachable)
  openai   -> OpenAI-compatible endpoint
  mock     -> deterministic offline provider
  auto     -> mistral if reachable, else mock
"""
from __future__ import annotations

from functools import lru_cache

from app.config.settings import settings
from app.core.logging_layer import logger
from app.llm.base import LLMProvider
from app.llm.mock_provider import MockProvider


def _mistral():
    from app.llm.mistral_provider import MistralProvider
    return MistralProvider(settings.mistral_base_url, settings.mistral_api_key,
                           settings.mistral_model, timeout=settings.llm_timeout)


def _openai():
    from app.llm.openai_provider import OpenAIProvider
    return OpenAIProvider(settings.openai_api_key, settings.openai_model)


@lru_cache
def get_llm() -> LLMProvider:
    provider = settings.llm_provider.lower()
    chosen: LLMProvider

    try:
        if provider in ("mistral", "auto"):
            m = _mistral()
            if m.ping():
                chosen = m
            else:
                logger.log("configuration",
                           f"Mistral endpoint unreachable at {settings.mistral_base_url} "
                           f"(model '{settings.mistral_model}') - falling back to mock. "
                           f"Start a local server (e.g. `ollama run mistral:7b-instruct`) or set "
                           f"MISTRAL_BASE_URL/MISTRAL_API_KEY to enable it.",
                           data={"base_url": settings.mistral_base_url, "model": settings.mistral_model})
                chosen = MockProvider()
        elif provider == "openai":
            chosen = _openai()
        else:
            chosen = MockProvider()
    except Exception as exc:  # never let provider init crash the app
        logger.log("configuration", f"LLM init failed ({exc}); using mock", data={"error": str(exc)})
        chosen = MockProvider()

    logger.log("configuration", f"LLM provider active: {chosen.name} ({chosen.model})")
    return chosen
