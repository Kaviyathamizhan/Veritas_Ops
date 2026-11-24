import json
from pathlib import Path
import pytest

from src.cache.sqlite_cache import SQLiteCache
from src.embeddings.cached_provider import CachedEmbeddingProvider
from src.embeddings.mock_provider import MockEmbeddingProvider
from src.indexing.pipeline import run_indexing_pipeline
from src.processing.schemas import DocumentChunk
from src.retrieval.bm25_index import BM25Index, tokenize
from src.retrieval.vector_store import MockVectorStore


def test_sqlite_cache_embeddings(tmp_path: Path):
    db_file = tmp_path / "test_cache.db"
    cache = SQLiteCache(db_path=db_file)
    
    vec = [0.1, 0.2, 0.3, 0.4]
    cache.set_embedding("model-a", "hash123", vec)
    
    cached_vec = cache.get_embedding("model-a", "hash123")
    assert cached_vec is not None
    assert cached_vec == vec
    
    # Cache miss on different model
    assert cache.get_embedding("model-b", "hash123") is None
    # Cache miss on different hash
    assert cache.get_embedding("model-a", "hash999") is None


def test_sqlite_cache_completions(tmp_path: Path):
    db_file = tmp_path / "test_cache.db"
    cache = SQLiteCache(db_path=db_file)
    
    response = {"status": "answered", "answer": "Verified answer"}
    cache.set_llm_completion("groq-70b", "v1.0", "prompt_hash", response, prompt_tokens=50, completion_tokens=20)
    
    cached = cache.get_llm_completion("groq-70b", "v1.0", "prompt_hash")
    assert cached is not None
    assert cached["response"]["answer"] == "Verified answer"
    assert cached["prompt_tokens"] == 50


def test_bm25_index(tmp_path: Path):
    chunks = [
        DocumentChunk(
            chunk_id="chunk:1",
            document_id="doc:1",
            repository="org/repo",
            source_type="issue",
            source_id="1",
            chunk_index=0,
            text="Bug in cache invalidation logic for subgraphs",
            content_sha256="sha1",
            token_count=10,
            url="https://github.com/org/repo/issues/1",
        ),
        DocumentChunk(
            chunk_id="chunk:2",
            document_id="doc:2",
            repository="org/repo",
            source_type="pull_request",
            source_id="2",
            chunk_index=0,
            text="Fixes #1 by correcting subgraph invalidation",
            content_sha256="sha2",
            token_count=10,
            url="https://github.com/org/repo/pull/2",
        ),
        DocumentChunk(
            chunk_id="chunk:3",
            document_id="doc:3",
            repository="org/repo",
            source_type="documentation",
            source_id="3",
            chunk_index=0,
            text="General documentation on agent graph state channels",
            content_sha256="sha3",
            token_count=10,
            url="https://github.com/org/repo/docs/state",
        ),
    ]

    bm25 = BM25Index()
    bm25.build(chunks)
    assert bm25.is_built

    # Search for 'subgraph invalidation'
    results = bm25.search("subgraph invalidation", top_k=2)
    assert len(results) == 2
    top_ids = [r[0] for r in results]
    assert "chunk:1" in top_ids or "chunk:2" in top_ids
    assert results[0][1] > 0.0

    # Test save and load
    index_dir = tmp_path / "bm25"
    bm25.save(index_dir)
    assert (index_dir / "bm25_index.json").exists()

    loaded_bm25 = BM25Index()
    loaded_bm25.load(index_dir)
    loaded_results = loaded_bm25.search("subgraph invalidation", top_k=2)
    assert len(loaded_results) == 2
    assert loaded_results[0][0] == results[0][0]


def test_mock_embedding_provider():
    provider = MockEmbeddingProvider()
    assert provider.model_id == "mock-embed-384"
    assert provider.embedding_dim == 384

    v1 = provider.embed_query("caching bug")
    v2 = provider.embed_query("caching bug")
    v3 = provider.embed_query("different text")

    assert len(v1) == 384
    # Determinism
    assert v1 == v2
    assert v1 != v3


def test_cached_embedding_provider(tmp_path: Path):
    cache = SQLiteCache(db_path=tmp_path / "cache.db")
    mock_provider = MockEmbeddingProvider()
    cached_provider = CachedEmbeddingProvider(mock_provider, cache=cache)

    texts = ["apple", "banana", "cherry"]
    vecs1 = cached_provider.embed_texts(texts)
    assert len(vecs1) == 3
    assert cache.stats()["cached_embeddings"] == 3

    # Subsequent call should be 100% cache hit
    vecs2 = cached_provider.embed_texts(texts)
    assert vecs1 == vecs2
    assert cache.stats()["cached_embeddings"] == 3


def test_mock_vector_store():
    store = MockVectorStore()
    chunk = DocumentChunk(
        chunk_id="chunk:test",
        document_id="doc:test",
        repository="org/repo",
        source_type="issue",
        source_id="1",
        chunk_index=0,
        text="Sample text",
        content_sha256="hash",
        token_count=5,
        url="https://github.com",
    )
    provider = MockEmbeddingProvider()
    vec = provider.embed_query("Sample text")

    indexed = store.index_chunks([chunk], [vec])
    assert indexed == 1

    hits = store.search(vec, top_k=1)
    assert len(hits) == 1
    assert hits[0][0] == "chunk:test"
    assert hits[0][1] > 0.99  # Identical vector should have cosine similarity ~1.0


def test_run_indexing_pipeline(tmp_path: Path):
    chunks_file = tmp_path / "chunks.jsonl"
    idx_dir = tmp_path / "indexes"
    
    chunk = DocumentChunk(
        chunk_id="repo:issue:1:chunk:0",
        document_id="repo:issue:1",
        repository="test-org/test-repo",
        source_type="issue",
        source_id="1",
        chunk_index=0,
        text="Testing indexing pipeline with sample chunk",
        content_sha256="test_sha",
        token_count=8,
        url="https://github.com/test",
    )
    with open(chunks_file, "w", encoding="utf-8") as f:
        f.write(chunk.model_dump_json() + "\n")

    manifest = run_indexing_pipeline(
        chunks_path=chunks_file,
        indexes_dir=idx_dir,
        execution_mode="mock",
        vector_store_type="memory/mock",
    )

    assert manifest["status"] == "completed"
    assert manifest["indexed_chunks"] == 1
    assert manifest["execution_mode"] == "mock"
    assert (idx_dir / "bm25" / "bm25_index.json").exists()
    assert (idx_dir / "manifest.json").exists()
