import hashlib
import math
import random
from typing import List


class MockEmbeddingProvider:
    """Deterministic, zero-cost, offline embedding provider for Mock Mode and tests."""

    def __init__(self, model_id: str = "mock-embed-384", embedding_dim: int = 384):
        self._model_id = model_id
        self._embedding_dim = embedding_dim

    @property
    def model_id(self) -> str:
        return self._model_id

    @property
    def embedding_dim(self) -> int:
        return self._embedding_dim

    def _generate_vector(self, text: str) -> List[float]:
        # Hash text to an integer seed for repeatable pseudo-randomness
        seed_int = int(hashlib.sha256(text.strip().encode("utf-8")).hexdigest(), 16) % (2**32)
        rng = random.Random(seed_int)
        
        # Generate raw floats
        raw_values = [rng.uniform(-1.0, 1.0) for _ in range(self._embedding_dim)]
        
        # Normalize to unit length (L2 norm) so cosine similarity = dot product
        l2_norm = math.sqrt(sum(v * v for v in raw_values)) or 1.0
        return [round(v / l2_norm, 6) for v in raw_values]

    def embed_texts(self, texts: List[str]) -> List[List[float]]:
        return [self._generate_vector(t) for t in texts]

    def embed_query(self, query: str) -> List[float]:
        return self._generate_vector(query)
