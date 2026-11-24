"""BM25 Lexical Retriever for VeritasOps."""

from pathlib import Path
from typing import Dict, List, Optional
import json

from config.settings import get_settings
from src.processing.schemas import DocumentChunk
from src.retrieval.bm25_index import BM25Index
from src.retrieval.models import RetrievalResult
from src.utils.logging import get_logger

logger = get_logger("retrieval.bm25_retriever")


class BM25Retriever:
    """Sparse lexical retriever backed by BM25Okapi index."""

    def __init__(
        self,
        bm25_index: Optional[BM25Index] = None,
        chunks_lookup: Optional[Dict[str, DocumentChunk]] = None,
    ):
        settings = get_settings()
        self.bm25_index = bm25_index or BM25Index()
        self.chunks_lookup: Dict[str, DocumentChunk] = chunks_lookup or {}

        if not self.bm25_index.is_built:
            index_dir = settings.INDEXES_DIR / "bm25"
            if (index_dir / "bm25_index.json").exists():
                self.bm25_index.load(index_dir)
            else:
                logger.warning("BM25 index not found on disk at %s; please build index first.", index_dir)

        if not self.chunks_lookup:
            self._load_chunks_lookup(settings.CHUNKS_FILE)

    def _load_chunks_lookup(self, chunks_file: Path):
        """Loads lightweight chunk metadata for fast retrieval payload construction."""
        if not chunks_file.exists():
            return
        logger.info("Loading chunk metadata lookup from %s", chunks_file)
        with open(chunks_file, "r", encoding="utf-8") as f:
            for line in f:
                if line.strip():
                    chunk_dict = json.loads(line)
                    chunk = DocumentChunk(**chunk_dict)
                    self.chunks_lookup[chunk.chunk_id] = chunk

    def search(self, query: str, top_k: int = 10) -> List[RetrievalResult]:
        """Query BM25 index and return ranked RetrievalResult objects."""
        raw_hits = self.bm25_index.search(query, top_k=top_k)
        results: List[RetrievalResult] = []

        for rank, (chunk_id, score) in enumerate(raw_hits, start=1):
            chunk = self.chunks_lookup.get(chunk_id)
            if chunk:
                result = RetrievalResult(
                    chunk_id=chunk.chunk_id,
                    score=float(score),
                    rank=rank,
                    text=chunk.text,
                    url=str(chunk.url),
                    source_type=chunk.source_type,
                    document_id=chunk.document_id,
                    section=chunk.section or "",
                    metadata=chunk.metadata,
                )
            else:
                result = RetrievalResult(
                    chunk_id=chunk_id,
                    score=float(score),
                    rank=rank,
                )
            results.append(result)

        return results
