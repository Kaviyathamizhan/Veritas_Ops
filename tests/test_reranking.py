"""Unit tests for Phase 6: Reranking & Non-ML Fallback."""

from pathlib import Path
import pytest

from src.cache.sqlite_cache import SQLiteCache
from src.reranking.base import RerankerProvider
from src.reranking.cached_provider import CachedRerankerProvider
from src.reranking.cloud_provider import CloudCrossEncoderProvider
from src.reranking.factory import get_reranker
from src.reranking.fallback_reranker import RRFFallbackReranker
from src.reranking.mock_provider import MockRerankerProvider
from src.retrieval.models import RetrievalResult
from src.retrieval.unified import UnifiedRetriever


@pytest.fixture
def sample_candidates():
    return [
        RetrievalResult(
            chunk_id="c1",
            score=0.03,
            rank=1,
            text="General python script for data processing without models.",
            url="https://github.com/repo/pull/1",
        ),
        RetrievalResult(
            chunk_id="c2",
            score=0.025,
            rank=2,
            text="Fast memory allocation for Pregel nodes and Pregel graph states.",
            url="https://github.com/repo/pull/2",
        ),
        RetrievalResult(
            chunk_id="c3",
            score=0.02,
            rank=3,
            text="Documentation for installing LangGraph via pip and poetry.",
            url="https://github.com/repo/blob/README.md",
        ),
    ]


def test_rrf_fallback_reranker(sample_candidates):
    reranker = RRFFallbackReranker()
    assert reranker.provider_name == "rrf_fallback"

    results = reranker.rerank(
        query="Pregel graph memory",
        candidates=sample_candidates,
        top_k=2,
    )
    assert len(results) == 2
    # Preserves order from input scores (c1=0.03, c2=0.025)
    assert results[0].chunk_id == "c1"
    assert results[0].rank == 1
    assert results[1].chunk_id == "c2"
    assert results[1].rank == 2
    assert results[0].metadata.get("reranker") == "rrf_fallback"


def test_mock_reranker_provider(sample_candidates):
    reranker = MockRerankerProvider(model_id="mock-cross-encoder")
    assert reranker.provider_name == "mock-cross-encoder"

    # Query with high overlap for c2 ("Pregel", "graph", "memory")
    results = reranker.rerank(
        query="Pregel graph memory allocation",
        candidates=sample_candidates,
        top_k=3,
    )
    assert len(results) == 3
    # c2 has highest lexical overlap and should be boosted to rank 1
    assert results[0].chunk_id == "c2"
    assert results[0].rank == 1
    assert results[0].score > results[1].score
    assert results[0].metadata.get("reranker") == "mock-cross-encoder"


def test_cached_reranker_provider(tmp_path, sample_candidates):
    db_file = tmp_path / "test_cache.db"
    cache = SQLiteCache(db_path=db_file)
    mock_inner = MockRerankerProvider(model_id="mock-test")
    cached = CachedRerankerProvider(provider=mock_inner, cache=cache)

    query = "Pregel memory"
    # First invocation: cache miss
    first_res = cached.rerank(query, sample_candidates, top_k=2)
    assert len(first_res) == 2
    assert first_res[0].metadata.get("from_cache") is not True

    # Check cache has 1 reranker entry
    stats = cache.stats()
    assert stats["cached_rerankings"] == 1

    # Second invocation: cache hit
    second_res = cached.rerank(query, sample_candidates, top_k=2)
    assert len(second_res) == 2
    assert second_res[0].chunk_id == first_res[0].chunk_id
    assert second_res[0].metadata.get("from_cache") is True


def test_get_reranker_factory(monkeypatch):
    # Test 'none' provider
    reranker_none = get_reranker(override_provider="none")
    assert isinstance(reranker_none, RRFFallbackReranker)

    # Test 'mock' provider
    reranker_mock = get_reranker(override_provider="mock")
    assert isinstance(reranker_mock, CachedRerankerProvider)
    assert isinstance(reranker_mock.provider, MockRerankerProvider)

    # Test 'huggingface' provider
    monkeypatch.setenv("EXECUTION_MODE", "cloud")
    reranker_hf = get_reranker(override_provider="huggingface")
    assert isinstance(reranker_hf, CachedRerankerProvider)
    assert isinstance(reranker_hf.provider, CloudCrossEncoderProvider)


def test_unified_retriever_with_reranking(sample_candidates):
    from unittest.mock import MagicMock

    mock_bm25 = MagicMock()
    mock_bm25.search.return_value = sample_candidates

    mock_reranker = MockRerankerProvider()

    unified = UnifiedRetriever(
        bm25_retriever=mock_bm25,
        reranker=mock_reranker,
    )

    # Retrieve with reranking enabled
    results = unified.retrieve(
        query="Pregel graph memory allocation",
        mode="bm25",
        top_k=2,
        rerank=True,
    )
    assert len(results) == 2
    # c2 should be at rank 1 due to reranking
    assert results[0].chunk_id == "c2"
    assert results[0].rank == 1
