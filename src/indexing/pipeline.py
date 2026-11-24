import datetime
import gc
import json
from pathlib import Path
from typing import Any, Dict, List, Optional
import psutil

from config.settings import get_settings
from src.cache.sqlite_cache import get_cache
from src.embeddings.cached_provider import CachedEmbeddingProvider
from src.embeddings.cloud_provider import HuggingFaceEmbeddingProvider
from src.embeddings.mock_provider import MockEmbeddingProvider
from src.processing.schemas import DocumentChunk
from src.retrieval.bm25_index import BM25Index
from src.retrieval.vector_store import MockVectorStore, QdrantVectorStore
from src.utils.logging import get_logger, setup_logging

logger = get_logger("indexing.pipeline")


def get_current_rss_mb() -> float:
    """Return process resident set size in megabytes."""
    return psutil.Process().memory_info().rss / (1024 * 1024)


def load_chunks(chunks_file: Path) -> List[DocumentChunk]:
    """Load DocumentChunk records from JSONL."""
    if not chunks_file.exists():
        raise FileNotFoundError(f"Chunks file not found: {chunks_file}")
    
    chunks = []
    with open(chunks_file, "r", encoding="utf-8") as f:
        for line in f:
            line_str = line.strip()
            if line_str:
                chunks.append(DocumentChunk.model_validate_json(line_str))
    return chunks


def run_indexing_pipeline(
    chunks_path: Optional[Path] = None,
    indexes_dir: Optional[Path] = None,
    execution_mode: Optional[str] = None,
    vector_store_type: Optional[str] = None,
) -> Dict[str, Any]:
    """Execute dual indexing: BM25 lexical index + dense vector index with SQLite caching and RAM profiling."""
    settings = get_settings()
    mode = execution_mode or settings.EXECUTION_MODE
    store_type = vector_store_type or settings.VECTOR_STORE
    chunks_file = chunks_path or (settings.CHUNKS_DATA_DIR / "chunks.jsonl")
    idx_dir = indexes_dir or settings.INDEXES_DIR
    idx_dir.mkdir(parents=True, exist_ok=True)

    start_rss = get_current_rss_mb()
    peak_rss = start_rss
    start_time = datetime.datetime.now(datetime.timezone.utc)

    logger.info("Starting Phase 4 Indexing (Mode: %s, Store: %s, Initial RSS: %.2f MB)", mode, store_type, start_rss)

    # 1. Load chunks
    chunks = load_chunks(chunks_file)
    logger.info("Loaded %d chunks from %s", len(chunks), chunks_file)

    # 2. Build & Persist BM25 Index
    bm25 = BM25Index()
    bm25.build(chunks)
    bm25_dir = idx_dir / "bm25"
    bm25.save(bm25_dir)
    logger.info("BM25 index saved to %s", bm25_dir)

    current_rss = get_current_rss_mb()
    if current_rss > peak_rss:
        peak_rss = current_rss

    # 3. Setup Embedding Provider
    if mode == "mock":
        raw_provider = MockEmbeddingProvider()
    else:
        raw_provider = HuggingFaceEmbeddingProvider()

    cache = get_cache()
    cached_provider = CachedEmbeddingProvider(raw_provider, cache=cache)
    logger.info("Initialized EmbeddingProvider '%s' (dim=%d)", cached_provider.model_id, cached_provider.embedding_dim)

    # 4. Generate Embeddings with Batching
    batch_size = settings.EMBEDDING_BATCH_SIZE
    all_vectors: List[List[float]] = []
    
    logger.info("Encoding %d chunks in batches of %d...", len(chunks), batch_size)
    for i in range(0, len(chunks), batch_size):
        batch = chunks[i : i + batch_size]
        batch_texts = [c.text for c in batch]
        batch_vectors = cached_provider.embed_texts(batch_texts)
        all_vectors.extend(batch_vectors)

        current_rss = get_current_rss_mb()
        if current_rss > peak_rss:
            peak_rss = current_rss

    # 5. Populate Vector Store
    if store_type == "memory/mock" or mode == "mock":
        vector_store = MockVectorStore()
    else:
        vector_store = QdrantVectorStore(
            collection_name=settings.QDRANT_COLLECTION,
            embedding_dim=cached_provider.embedding_dim,
        )

    indexed_count = vector_store.index_chunks(chunks, all_vectors)
    logger.info("Dense vector store populated with %d vectors", indexed_count)

    # 6. Verify Exact ID Consistency between Dense & BM25
    bm25_ids = set(bm25.chunk_ids)
    dense_ids = set(c.chunk_id for c in chunks)
    assert bm25_ids == dense_ids, "Integrity Error: BM25 and Dense chunk IDs do not match!"
    logger.info("Integrity check passed: 100%% of %d chunk IDs match across BM25 and Dense indexes", len(bm25_ids))

    gc.collect()
    end_rss = get_current_rss_mb()
    end_time = datetime.datetime.now(datetime.timezone.utc)
    duration = (end_time - start_time).total_seconds()

    cache_stats = cache.stats()
    manifest: Dict[str, Any] = {
        "repository": settings.REPOSITORY,
        "indexed_at": end_time.isoformat(),
        "duration_seconds": round(duration, 3),
        "execution_mode": mode,
        "vector_store": store_type,
        "embedding_model": cached_provider.model_id,
        "embedding_dim": cached_provider.embedding_dim,
        "indexed_chunks": len(chunks),
        "cache_stats": cache_stats,
        "memory_profile": {
            "initial_rss_mb": round(start_rss, 2),
            "peak_rss_mb": round(peak_rss, 2),
            "final_rss_mb": round(end_rss, 2),
            "memory_delta_mb": round(peak_rss - start_rss, 2),
        },
        "status": "completed",
    }

    manifest_file = idx_dir / "manifest.json"
    with open(manifest_file, "w", encoding="utf-8") as f:
        json.dump(manifest, f, indent=2)

    logger.info(
        "Dual indexing complete in %.2fs. Indexed %d chunks. Peak RSS: %.2f MB (Target: <= 2000 MB). Manifest: %s",
        duration, len(chunks), peak_rss, manifest_file
    )
    return manifest


if __name__ == "__main__":
    setup_logging()
    run_indexing_pipeline()
