import json
from pathlib import Path
import re
from typing import Dict, List, Optional, Tuple, Union
from rank_bm25 import BM25Okapi, BM25Plus

from src.processing.schemas import DocumentChunk
from src.utils.logging import get_logger

logger = get_logger("retrieval.bm25")

# Tokenizer matching words, technical identifiers, issue/PR numbers with #, snake_case, etc.
TOKEN_PATTERN = re.compile(r"[a-zA-Z0-9_#]+", re.UNICODE)


def tokenize(text: str) -> List[str]:
    """Tokenize text into lowercase alphanumeric and identifier tokens."""
    return [t.lower() for t in TOKEN_PATTERN.findall(text) if len(t) > 1]


class BM25Index:
    """In-memory and persisted BM25 keyword index over exact DocumentChunk IDs."""

    def __init__(self):
        self.chunk_ids: List[str] = []
        self.corpus_tokens: List[List[str]] = []
        self._bm25: Optional[Union[BM25Okapi, BM25Plus]] = None

    @property
    def is_built(self) -> bool:
        return self._bm25 is not None and len(self.chunk_ids) > 0

    def build(self, chunks: List[DocumentChunk]):
        """Build BM25 index over a list of DocumentChunks."""
        logger.info("Building BM25 index over %d chunks...", len(chunks))
        self.chunk_ids = []
        self.corpus_tokens = []

        for chunk in chunks:
            self.chunk_ids.append(chunk.chunk_id)
            tokens = tokenize(chunk.text)
            self.corpus_tokens.append(tokens)

        # BM25Plus avoids zero/negative IDF on small corpora while providing strong keyword ranking
        self._bm25 = BM25Plus(self.corpus_tokens)
        logger.info("BM25 index successfully constructed with %d indexed chunks", len(self.chunk_ids))

    def save(self, dir_path: Path):
        """Persist BM25 index data to disk."""
        dir_path.mkdir(parents=True, exist_ok=True)
        data_file = dir_path / "bm25_index.json"
        logger.info("Saving BM25 index to %s", data_file)
        payload = {
            "chunk_ids": self.chunk_ids,
            "corpus_tokens": self.corpus_tokens,
        }
        with open(data_file, "w", encoding="utf-8") as f:
            json.dump(payload, f)

    def load(self, dir_path: Path):
        """Load persisted BM25 index from disk."""
        data_file = dir_path / "bm25_index.json"
        if not data_file.exists():
            raise FileNotFoundError(f"BM25 index file not found at {data_file}")
        
        logger.info("Loading BM25 index from %s", data_file)
        with open(data_file, "r", encoding="utf-8") as f:
            payload = json.load(f)

        self.chunk_ids = payload["chunk_ids"]
        self.corpus_tokens = payload["corpus_tokens"]
        self._bm25 = BM25Plus(self.corpus_tokens)
        logger.info("Loaded BM25 index with %d chunks", len(self.chunk_ids))

    def search(self, query: str, top_k: int = 20) -> List[Tuple[str, float]]:
        """Search BM25 index with query string and return ranked (chunk_id, bm25_score) tuples."""
        if not self.is_built:
            raise RuntimeError("BM25Index must be built or loaded before search.")

        query_tokens = tokenize(query)
        if not query_tokens:
            return []

        doc_scores = self._bm25.get_scores(query_tokens)
        
        # Pair chunk_id with score and sort descending
        scored_pairs = []
        for idx, score in enumerate(doc_scores):
            if score > 0.0:  # Only return non-zero matching candidates
                scored_pairs.append((self.chunk_ids[idx], float(score)))

        scored_pairs.sort(key=lambda x: x[1], reverse=True)
        return scored_pairs[:top_k]
