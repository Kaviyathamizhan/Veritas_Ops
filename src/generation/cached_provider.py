"""Cached LLM Provider wrapping any LLMProvider with SQLite persistence."""

import hashlib
from typing import Any, Dict, Optional

from src.cache.sqlite_cache import SQLiteCache, get_cache
from src.generation.base import LLMProvider
from src.utils.logging import get_logger

logger = get_logger("generation.cached")

PROMPT_VERSION = "v1.1"


def _hash_text(text: str) -> str:
    return hashlib.sha256(text.strip().encode("utf-8")).hexdigest()


class CachedLLMProvider:
    """Transparently caches LLM responses in SQLite to prevent duplicate API token consumption."""

    def __init__(
        self,
        provider: LLMProvider,
        cache: Optional[SQLiteCache] = None,
        prompt_version: str = PROMPT_VERSION,
    ):
        self.provider = provider
        self.cache = cache or get_cache()
        self.prompt_version = prompt_version

    @property
    def provider_name(self) -> str:
        return self.provider.provider_name

    @property
    def model_name(self) -> str:
        return self.provider.model_name

    def generate(
        self,
        prompt: str,
        system_prompt: Optional[str] = None,
        temperature: float = 0.0,
    ) -> Dict[str, Any]:
        combined_text = f"sys:{system_prompt or ''}\nusr:{prompt}"
        prompt_sha = _hash_text(combined_text)
        model_id = f"{self.provider.provider_name}:{self.provider.model_name}"

        # 1. Check cache
        cached_entry = self.cache.get_llm_completion(
            model_id=model_id,
            prompt_version=self.prompt_version,
            prompt_sha256=prompt_sha,
            temperature=temperature,
        )

        if cached_entry is not None:
            logger.debug("LLM cache HIT for model=%s, prompt_sha=%s", model_id, prompt_sha[:8])
            return {
                "content": cached_entry["response"],
                "prompt_tokens": cached_entry.get("prompt_tokens", 0),
                "completion_tokens": cached_entry.get("completion_tokens", 0),
                "model": self.provider.model_name,
                "provider": self.provider.provider_name,
                "from_cache": True,
            }

        # 2. Cache miss: invoke underlying provider
        logger.debug("LLM cache MISS for model=%s. Querying provider...", model_id)
        result = self.provider.generate(prompt, system_prompt=system_prompt, temperature=temperature)

        # 3. Save to cache
        self.cache.set_llm_completion(
            model_id=model_id,
            prompt_version=self.prompt_version,
            prompt_sha256=prompt_sha,
            response_data=result["content"],
            prompt_tokens=result.get("prompt_tokens", 0),
            completion_tokens=result.get("completion_tokens", 0),
            temperature=temperature,
        )
        result["from_cache"] = False
        return result
