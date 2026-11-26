"""Factory for instantiating LLM providers with caching and failover."""

from typing import Optional

from config.settings import get_settings
from src.generation.base import LLMProvider
from src.generation.cached_provider import CachedLLMProvider
from src.generation.cloud_provider import GeminiProvider, GroqProvider, HuggingFaceLLMProvider
from src.generation.failover import FailoverLLMProvider
from src.generation.mock_provider import MockLLMProvider
from src.utils.logging import get_logger

logger = get_logger("generation.factory")


def _create_single_provider(provider_type: str, model_name: Optional[str] = None, api_key: Optional[str] = None) -> LLMProvider:
    provider_type = provider_type.lower()
    if provider_type == "mock":
        return MockLLMProvider(model_name=model_name or "mock-llama-3.3-70b")
    elif provider_type == "groq":
        return GroqProvider(model_name=model_name, api_key=api_key)
    elif provider_type == "gemini":
        return GeminiProvider(model_name=model_name, api_key=api_key)
    elif provider_type == "huggingface":
        return HuggingFaceLLMProvider(model_name=model_name, api_key=api_key)
    else:
        logger.warning("Unknown LLM provider '%s'; defaulting to MockLLMProvider", provider_type)
        return MockLLMProvider(model_name="mock-fallback")


def get_llm_provider(
    override_provider: Optional[str] = None,
    with_caching: bool = True,
    with_failover: bool = True,
) -> LLMProvider:
    """
    Constructs configured LLMProvider pipeline:
    Base Provider -> (Optional Failover) -> (Optional SQLite Cache)
    """
    settings = get_settings()

    if settings.EXECUTION_MODE == "mock" and not override_provider:
        logger.info("Initializing MockLLMProvider (EXECUTION_MODE=mock)")
        base_provider = MockLLMProvider()
        return CachedLLMProvider(base_provider) if with_caching else base_provider

    primary_name = override_provider or settings.LLM_PROVIDER
    primary_provider = _create_single_provider(
        provider_type=primary_name,
        model_name=settings.LLM_MODEL,
        api_key=settings.LLM_API_KEY,
    )

    if with_failover and settings.SECONDARY_LLM_PROVIDER and settings.SECONDARY_LLM_PROVIDER != primary_name:
        secondary_provider = _create_single_provider(
            provider_type=settings.SECONDARY_LLM_PROVIDER,
            model_name=settings.SECONDARY_LLM_MODEL,
            api_key=settings.SECONDARY_LLM_API_KEY,
        )
        provider_chain = FailoverLLMProvider(primary=primary_provider, secondary=secondary_provider)
    else:
        provider_chain = primary_provider

    if with_caching:
        return CachedLLMProvider(provider_chain)
    return provider_chain
