"""Factory for instantiating reranker providers based on runtime settings."""

from typing import Optional

from config.settings import get_settings
from src.reranking.base import RerankerProvider
from src.reranking.cached_provider import CachedRerankerProvider
from src.reranking.fallback_reranker import RRFFallbackReranker
from src.reranking.mock_provider import MockRerankerProvider
from src.reranking.cloud_provider import CloudCrossEncoderProvider
from src.utils.logging import get_logger

logger = get_logger("reranking.factory")


def get_reranker(override_provider: Optional[str] = None) -> RerankerProvider:
    """
    Returns configured RerankerProvider wrapped in SQLite cache (if applicable).
    
    Providers:
        - 'none': Non-ML RRF fallback (0 ML overhead, zero cost)
        - 'mock': Deterministic lexical reranker for tests
        - 'huggingface' | 'cohere': Cloud cross-encoder with SQLite caching
    """
    settings = get_settings()
    provider_type = (override_provider or settings.RERANKER_PROVIDER).lower()

    if provider_type == "none":
        logger.info("Reranker provider is 'none'; using Non-ML RRFFallbackReranker.")
        return RRFFallbackReranker()

    elif provider_type in ["huggingface", "cohere"]:
        logger.info("Initializing CloudCrossEncoderProvider (%s: %s)", provider_type, settings.RERANKER_MODEL)
        cloud_raw = CloudCrossEncoderProvider(
            provider=provider_type,
            model_id=settings.RERANKER_MODEL,
            api_key=settings.RERANKER_API_KEY,
        )
        return CachedRerankerProvider(cloud_raw)

    elif provider_type == "mock" or settings.EXECUTION_MODE == "mock":
        logger.info("Using MockRerankerProvider (Execution Mode: %s)", settings.EXECUTION_MODE)
        raw_mock = MockRerankerProvider(model_id="mock-cross-encoder")
        return CachedRerankerProvider(raw_mock)

    else:
        logger.warning("Unrecognized reranker provider '%s'; defaulting to RRFFallbackReranker.", provider_type)
        return RRFFallbackReranker()
