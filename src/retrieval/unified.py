"""Unified Retriever interface orchestrating Dense, BM25, and Hybrid RRF."""

from typing import Any, List, Literal, Optional

from src.retrieval.bm25_retriever import BM25Retriever
from src.retrieval.dense_retriever import DenseRetriever
from src.retrieval.hybrid import reciprocal_rank_fusion
from src.retrieval.models import RetrievalResult
from src.utils.logging import get_logger

logger = get_logger("retrieval.unified")

RetrievalMode = Literal["dense", "bm25", "hybrid"]


class UnifiedRetriever:
    """Orchestrates query execution across dense semantic search, sparse BM25, and RRF hybrid fusion."""

    def __init__(
        self,
        dense_retriever: Optional[DenseRetriever] = None,
        bm25_retriever: Optional[BM25Retriever] = None,
        reranker: Optional[Any] = None,
        rrf_k: int = 60,
    ):
        self.dense_retriever = dense_retriever
        self.bm25_retriever = bm25_retriever
        self.reranker = reranker
        self.rrf_k = rrf_k

    def retrieve(
        self,
        query: str,
        mode: RetrievalMode = "hybrid",
        top_k: int = 10,
        candidate_pool_size: int = 20,
        rerank: bool = False,
    ) -> List[RetrievalResult]:
        """
        Execute retrieval across requested mode, optionally followed by reranking.
        
        Args:
            query: User or reformulated question.
            mode: 'dense', 'bm25', or 'hybrid'.
            top_k: Number of final ranked candidates to return.
            candidate_pool_size: Candidates fetched from individual retrievers before RRF/reranking.
            rerank: If True and reranker is configured, passes candidates through the reranker.
        """
        fetch_k = candidate_pool_size if rerank else top_k

        if mode == "bm25":
            if not self.bm25_retriever:
                raise ValueError("BM25 retriever is not configured.")
            candidates = self.bm25_retriever.search(query, top_k=fetch_k)

        elif mode == "dense":
            if not self.dense_retriever:
                raise ValueError("Dense retriever is not configured.")
            candidates = self.dense_retriever.search(query, top_k=fetch_k)

        elif mode == "hybrid":
            runs: List[List[RetrievalResult]] = []

            if self.bm25_retriever:
                bm25_hits = self.bm25_retriever.search(query, top_k=candidate_pool_size)
                runs.append(bm25_hits)

            if self.dense_retriever:
                dense_hits = self.dense_retriever.search(query, top_k=candidate_pool_size)
                runs.append(dense_hits)

            if not runs:
                raise ValueError("Neither BM25 nor Dense retriever is available for hybrid search.")

            candidates = reciprocal_rank_fusion(runs, k=self.rrf_k, top_k=fetch_k)

        else:
            raise ValueError(f"Unknown retrieval mode: {mode}")

        if rerank and self.reranker:
            logger.debug("Applying reranker '%s' to %d candidates", getattr(self.reranker, "provider_name", "unknown"), len(candidates))
            return self.reranker.rerank(query=query, candidates=candidates, top_k=top_k)

        return candidates[:top_k]
