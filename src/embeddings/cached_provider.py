import hashlib
from typing import List, Optional

from src.cache.sqlite_cache import SQLiteCache, get_cache
from src.embeddings.base import EmbeddingProvider
from src.utils.logging import get_logger

logger = get_logger("embeddings.cached")


def compute_text_sha256(text: str) -> str:
    return hashlib.sha256(text.strip().encode("utf-8")).hexdigest()


class CachedEmbeddingProvider:
    """Wrapper that caches all remote embedding calls in persistent SQLite storage."""

    def __init__(self, provider: EmbeddingProvider, cache: Optional[SQLiteCache] = None):
        self._provider = provider
        self._cache = cache or get_cache()

    @property
    def model_id(self) -> str:
        return self._provider.model_id

    @property
    def embedding_dim(self) -> int:
        return self._provider.embedding_dim

    def embed_texts(self, texts: List[str]) -> List[List[float]]:
        if not texts:
            return []

        results: List[Optional[List[float]]] = [None] * len(texts)
        missing_indices: List[int] = []
        missing_texts: List[str] = []
        missing_hashes: List[str] = []

        # 1. Check cache for each text
        for idx, text in enumerate(texts):
            sha = compute_text_sha256(text)
            cached_vector = self._cache.get_embedding(self.model_id, sha)
            if cached_vector is not None:
                results[idx] = cached_vector
            else:
                missing_indices.append(idx)
                missing_texts.append(text)
                missing_hashes.append(sha)

        cache_hits = len(texts) - len(missing_texts)
        if cache_hits > 0:
            logger.debug("Embedding cache: %d/%d hits for model %s", cache_hits, len(texts), self.model_id)

        # 2. Fetch missing vectors in one batch
        if missing_texts:
            logger.info(
                "Fetching %d embeddings from provider '%s' (Cache hits: %d)",
                len(missing_texts), self.model_id, cache_hits
            )
            new_vectors = self._provider.embed_texts(missing_texts)
            if len(new_vectors) != len(missing_texts):
                raise ValueError(
                    f"Provider returned {len(new_vectors)} vectors for {len(missing_texts)} inputs."
                )

            # Store in cache and populate results
            for idx, sha, vec in zip(missing_indices, missing_hashes, new_vectors):
                self._cache.set_embedding(self.model_id, sha, vec)
                results[idx] = vec

        return [v for v in results if v is not None]

    def embed_query(self, query: str) -> List[float]:
        sha = compute_text_sha256(query)
        cached = self._cache.get_embedding(self.model_id, sha)
        if cached is not None:
            return cached

        vector = self._provider.embed_query(query)
        self._cache.set_embedding(self.model_id, sha, vector)
        return vector
