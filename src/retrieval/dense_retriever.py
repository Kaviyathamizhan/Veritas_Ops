"""Dense Semantic Retriever for VeritasOps."""

from typing import List, Optional

from src.embeddings.base import EmbeddingProvider
from src.retrieval.models import RetrievalResult
from src.retrieval.vector_store import VectorStore
from src.utils.logging import get_logger

logger = get_logger("retrieval.dense_retriever")


class DenseRetriever:
    """Dense semantic retriever querying vector store via remote or mock embedding provider."""

    def __init__(
        self,
        embedding_provider: EmbeddingProvider,
        vector_store: VectorStore,
    ):
        self.embedding_provider = embedding_provider
        self.vector_store = vector_store

    def search(self, query: str, top_k: int = 10) -> List[RetrievalResult]:
        """Generate query embedding and perform cosine search in vector store."""
        query_vector = self.embedding_provider.embed_query(query)
        raw_hits = self.vector_store.search(query_vector, top_k=top_k)

        results: List[RetrievalResult] = []
        for rank, (chunk_id, score, payload) in enumerate(raw_hits, start=1):
            result = RetrievalResult(
                chunk_id=chunk_id,
                score=float(score),
                rank=rank,
                text=payload.get("text", ""),
                url=payload.get("url", ""),
                source_type=payload.get("source_type", ""),
                document_id=payload.get("document_id", ""),
                section=payload.get("section", ""),
                metadata={k: v for k, v in payload.items() if k not in ["text", "url", "source_type", "document_id", "section", "chunk_id"]},
            )
            results.append(result)

        return results
