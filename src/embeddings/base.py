from typing import List, Protocol


class EmbeddingProvider(Protocol):
    """Protocol defining standard embedding model interface."""

    @property
    def model_id(self) -> str:
        """Unique model identifier (e.g. 'BAAI/bge-small-en-v1.5' or 'mock-embed-384')."""
        ...

    @property
    def embedding_dim(self) -> int:
        """Vector dimensionality (e.g. 384 or 768)."""
        ...

    def embed_texts(self, texts: List[str]) -> List[List[float]]:
        """Generate dense vector embeddings for a list of document texts."""
        ...

    def embed_query(self, query: str) -> List[float]:
        """Generate dense vector embedding for a single query."""
        ...
