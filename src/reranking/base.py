"""Abstract base class and protocol for Reranker providers."""

from typing import List, Protocol
from src.retrieval.models import RetrievalResult


class RerankerProvider(Protocol):
    """Protocol for scoring and reranking retrieval candidates against a query."""

    @property
    def provider_name(self) -> str:
        """Name or identifier of the reranker provider."""
        ...

    def rerank(
        self,
        query: str,
        candidates: List[RetrievalResult],
        top_k: int = 5,
    ) -> List[RetrievalResult]:
        """
        Rerank candidates based on deep cross-encoder or algorithmic relevance to query.
        
        Args:
            query: The user query or target question.
            candidates: Candidate chunks retrieved from first-stage retrieval.
            top_k: Number of highest-relevance chunks to return.
            
        Returns:
            List of reranked RetrievalResult instances with updated scores and ranks.
        """
        ...
