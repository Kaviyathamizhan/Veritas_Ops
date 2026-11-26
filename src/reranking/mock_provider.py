"""Deterministic Mock Reranker for offline testing and verification."""

import re
from typing import List
from src.retrieval.models import RetrievalResult
from src.utils.logging import get_logger

logger = get_logger("reranking.mock")

TOKEN_PATTERN = re.compile(r"[a-zA-Z0-9_#]+", re.UNICODE)


class MockRerankerProvider:
    """
    Deterministic reranker computing lexical query overlap and original candidate rank
    to produce repeatable relevance scores in Mock Mode without external APIs.
    """

    def __init__(self, model_id: str = "mock-reranker"):
        self._model_id = model_id

    @property
    def provider_name(self) -> str:
        return self._model_id

    def rerank(
        self,
        query: str,
        candidates: List[RetrievalResult],
        top_k: int = 5,
    ) -> List[RetrievalResult]:
        if not candidates:
            return []

        q_tokens = set(t.lower() for t in TOKEN_PATTERN.findall(query) if len(t) > 1)

        scored: List[tuple[float, RetrievalResult]] = []
        for c in candidates:
            c_tokens = set(t.lower() for t in TOKEN_PATTERN.findall(c.text) if len(t) > 1)
            overlap = len(q_tokens.intersection(c_tokens))
            overlap_ratio = overlap / max(len(q_tokens), 1)

            # Combined score: 70% query overlap + 30% first-stage score contribution
            combined_score = round(0.7 * overlap_ratio + 0.3 * min(c.score, 1.0), 4)
            scored.append((combined_score, c))

        # Sort descending by combined_score, then chunk_id
        scored.sort(key=lambda x: (x[0], x[1].score, x[1].chunk_id), reverse=True)

        reranked: List[RetrievalResult] = []
        for rank, (score, c) in enumerate(scored[:top_k], start=1):
            reranked.append(
                RetrievalResult(
                    chunk_id=c.chunk_id,
                    score=score,
                    rank=rank,
                    text=c.text,
                    url=c.url,
                    source_type=c.source_type,
                    document_id=c.document_id,
                    section=c.section,
                    metadata=dict(c.metadata, reranker=self._model_id),
                )
            )

        logger.debug("MockRerankerProvider reranked %d candidates to top %d", len(candidates), len(reranked))
        return reranked
