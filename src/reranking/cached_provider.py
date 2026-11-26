"""Cached Reranker Provider wrapping any RerankerProvider with SQLite persistence."""

import hashlib
import json
from typing import List, Optional

from src.cache.sqlite_cache import SQLiteCache, get_cache
from src.reranking.base import RerankerProvider
from src.retrieval.models import RetrievalResult
from src.utils.logging import get_logger

logger = get_logger("reranking.cached")


def _hash_text(text: str) -> str:
    return hashlib.sha256(text.strip().encode("utf-8")).hexdigest()


def _hash_candidates(candidates: List[RetrievalResult]) -> str:
    # Hash candidate chunk IDs in order
    ids_str = ":".join(c.chunk_id for c in candidates)
    return hashlib.sha256(ids_str.encode("utf-8")).hexdigest()


class CachedRerankerProvider:
    """Transparently caches reranker responses in SQLite to prevent duplicate API spend."""

    def __init__(
        self,
        provider: RerankerProvider,
        cache: Optional[SQLiteCache] = None,
    ):
        self.provider = provider
        self.cache = cache or get_cache()

    @property
    def provider_name(self) -> str:
        return self.provider.provider_name

    def rerank(
        self,
        query: str,
        candidates: List[RetrievalResult],
        top_k: int = 5,
    ) -> List[RetrievalResult]:
        if not candidates:
            return []

        model_id = self.provider.provider_name
        query_sha = _hash_text(query)
        cand_hash = _hash_candidates(candidates)

        # Check cache
        cached_scores = self.cache.get_reranker_scores(model_id, query_sha, cand_hash)
        if cached_scores is not None:
            logger.debug("Reranker cache HIT for query_sha=%s, cand_hash=%s", query_sha[:8], cand_hash[:8])
            # Reconstruct RetrievalResult list from candidate lookup
            cand_map = {c.chunk_id: c for c in candidates}
            reconstructed: List[RetrievalResult] = []
            for item in cached_scores[:top_k]:
                cid = item["chunk_id"]
                score = item["score"]
                rank = item["rank"]
                orig_c = cand_map.get(cid)
                if orig_c:
                    reconstructed.append(
                        RetrievalResult(
                            chunk_id=cid,
                            score=score,
                            rank=rank,
                            text=orig_c.text,
                            url=orig_c.url,
                            source_type=orig_c.source_type,
                            document_id=orig_c.document_id,
                            section=orig_c.section,
                            metadata=dict(orig_c.metadata, reranker=model_id, from_cache=True),
                        )
                    )
            return reconstructed

        # Cache miss: call underlying provider
        logger.debug("Reranker cache MISS for query_sha=%s. Calling provider '%s'", query_sha[:8], model_id)
        reranked = self.provider.rerank(query, candidates, top_k=top_k)

        # Save to cache
        cache_payload = [
            {"chunk_id": r.chunk_id, "score": r.score, "rank": r.rank}
            for r in reranked
        ]
        self.cache.set_reranker_scores(model_id, query_sha, cand_hash, cache_payload)
        return reranked
