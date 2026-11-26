"""Non-ML RRF Fallback Reranker for VeritasOps."""

from typing import List
from src.retrieval.models import RetrievalResult
from src.utils.logging import get_logger

logger = get_logger("reranking.fallback")


class RRFFallbackReranker:
    """
    Zero-ML, zero-cost, zero-latency fallback reranker.
    
    When cloud reranking is disabled (RERANKER_PROVIDER=none), candidates are ranked directly
    by their fused RRF scores from first-stage retrieval. This eliminates cross-encoder
    memory footprint on the local laptop and incurs 0 cloud API costs.
    """

    @property
    def provider_name(self) -> str:
        return "rrf_fallback"

    def rerank(
        self,
        query: str,
        candidates: List[RetrievalResult],
        top_k: int = 5,
    ) -> List[RetrievalResult]:
        """Rank candidates directly by their existing RRF score."""
        if not candidates:
            return []

        # Sort descending by existing score, breaking ties by chunk_id
        sorted_candidates = sorted(
            candidates,
            key=lambda c: (c.score, c.chunk_id),
            reverse=True,
        )

        reranked: List[RetrievalResult] = []
        for rank, c in enumerate(sorted_candidates[:top_k], start=1):
            reranked.append(
                RetrievalResult(
                    chunk_id=c.chunk_id,
                    score=c.score,
                    rank=rank,
                    text=c.text,
                    url=c.url,
                    source_type=c.source_type,
                    document_id=c.document_id,
                    section=c.section,
                    metadata=dict(c.metadata, reranker="rrf_fallback"),
                )
            )

        logger.debug("RRFFallbackReranker processed %d candidates into top %d", len(candidates), len(reranked))
        return reranked
