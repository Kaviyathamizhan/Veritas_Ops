import math
from typing import Any, Dict, List, Optional, Protocol, Tuple
import uuid

from config.settings import get_settings
from src.processing.schemas import DocumentChunk
from src.utils.logging import get_logger

logger = get_logger("retrieval.vector_store")


class VectorStore(Protocol):
    """Protocol for vector indexing and semantic similarity search."""

    def index_chunks(self, chunks: List[DocumentChunk], vectors: List[List[float]]) -> int:
        """Store chunk vectors and payloads in the collection."""
        ...

    def search(self, query_vector: List[float], top_k: int = 20) -> List[Tuple[str, float, Dict[str, Any]]]:
        """Search top_k chunks by vector similarity. Return (chunk_id, score, payload)."""
        ...


class MockVectorStore:
    """In-memory vector store computing cosine similarity in pure Python for Mock Mode."""

    def __init__(self):
        self._store: Dict[str, Tuple[List[float], Dict[str, Any]]] = {}

    def index_chunks(self, chunks: List[DocumentChunk], vectors: List[List[float]]) -> int:
        for chunk, vec in zip(chunks, vectors):
            payload = {
                "chunk_id": chunk.chunk_id,
                "document_id": chunk.document_id,
                "source_type": chunk.source_type,
                "source_id": chunk.source_id,
                "url": chunk.url,
                "section": chunk.section,
                "text": chunk.text,
            }
            self._store[chunk.chunk_id] = (vec, payload)
        logger.info("MockVectorStore indexed %d chunks (Total: %d)", len(chunks), len(self._store))
        return len(chunks)

    def search(self, query_vector: List[float], top_k: int = 20) -> List[Tuple[str, float, Dict[str, Any]]]:
        scored: List[Tuple[str, float, Dict[str, Any]]] = []
        for chunk_id, (doc_vec, payload) in self._store.items():
            # Dot product for unit-normalized vectors equals cosine similarity
            sim = sum(q * d for q, d in zip(query_vector, doc_vec))
            scored.append((chunk_id, float(sim), payload))

        scored.sort(key=lambda x: x[1], reverse=True)
        return scored[:top_k]


class QdrantVectorStore:
    """Vector store using Qdrant (supporting Qdrant Cloud or local CPU embedded storage)."""

    def __init__(
        self,
        collection_name: Optional[str] = None,
        embedding_dim: int = 384,
        client: Optional[Any] = None,
    ):
        settings = get_settings()
        self.collection_name = collection_name or settings.QDRANT_COLLECTION
        self.embedding_dim = embedding_dim

        if client is not None:
            self._client = client
        else:
            from qdrant_client import QdrantClient
            if settings.VECTOR_STORE == "qdrant_cloud" and settings.QDRANT_URL and "cloud.qdrant.io" in settings.QDRANT_URL:
                logger.info("Connecting to Qdrant Cloud cluster at %s", settings.QDRANT_URL)
                self._client = QdrantClient(
                    url=settings.QDRANT_URL,
                    api_key=settings.QDRANT_API_KEY,
                    timeout=30.0,
                )
            else:
                # Local file-based or in-memory CPU embedded storage
                local_dir = settings.INDEXES_DIR / "qdrant"
                local_dir.mkdir(parents=True, exist_ok=True)
                logger.info("Initializing local file-based Qdrant client at %s", local_dir)
                self._client = QdrantClient(path=str(local_dir))

        self._ensure_collection()

    def _ensure_collection(self):
        from qdrant_client.http import models as qmodels
        collections = [c.name for c in self._client.get_collections().collections]
        if self.collection_name not in collections:
            logger.info("Creating Qdrant collection '%s' (dim=%d, cosine)", self.collection_name, self.embedding_dim)
            self._client.create_collection(
                collection_name=self.collection_name,
                vectors_config=qmodels.VectorParams(
                    size=self.embedding_dim,
                    distance=qmodels.Distance.COSINE,
                ),
            )

    def index_chunks(self, chunks: List[DocumentChunk], vectors: List[List[float]]) -> int:
        from qdrant_client.http import models as qmodels

        points = []
        for chunk, vec in zip(chunks, vectors):
            point_id = str(uuid.uuid5(uuid.NAMESPACE_DNS, chunk.chunk_id))
            payload = {
                "chunk_id": chunk.chunk_id,
                "document_id": chunk.document_id,
                "repository": chunk.repository,
                "source_type": chunk.source_type,
                "source_id": chunk.source_id,
                "url": chunk.url,
                "section": chunk.section,
                "text": chunk.text,
            }
            points.append(
                qmodels.PointStruct(
                    id=point_id,
                    vector=vec,
                    payload=payload,
                )
            )

        # Batch upload to Qdrant
        self._client.upsert(
            collection_name=self.collection_name,
            points=points,
            wait=True,
        )
        logger.info("Successfully upserted %d points to Qdrant collection '%s'", len(points), self.collection_name)
        return len(points)

    def search(self, query_vector: List[float], top_k: int = 20) -> List[Tuple[str, float, Dict[str, Any]]]:
        try:
            hits = self._client.search(
                collection_name=self.collection_name,
                query_vector=query_vector,
                limit=top_k,
                with_payload=True,
            )
            results = []
            for hit in hits:
                chunk_id = hit.payload.get("chunk_id", str(hit.id))
                results.append((chunk_id, float(hit.score), hit.payload or {}))
            return results
        except Exception as e:
            logger.error("Qdrant search error: %s", str(e))
            raise
