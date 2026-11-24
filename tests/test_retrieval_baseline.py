"""Unit and integration tests for Phase 5: Baseline Retrieval & Evaluation."""

import json
from pathlib import Path
import pytest

from src.evaluation.metrics import (
    ndcg_at_k,
    precision_at_k,
    recall_at_k,
    reciprocal_rank,
)
from src.evaluation.benchmark_runner import (
    load_gold_questions,
    run_baseline_retrieval_benchmark,
)
from src.embeddings.mock_provider import MockEmbeddingProvider
from src.processing.schemas import DocumentChunk
from src.retrieval.bm25_index import BM25Index
from src.retrieval.bm25_retriever import BM25Retriever
from src.retrieval.dense_retriever import DenseRetriever
from src.retrieval.hybrid import reciprocal_rank_fusion
from src.retrieval.models import RetrievalResult
from src.retrieval.unified import UnifiedRetriever
from src.retrieval.vector_store import MockVectorStore


def test_retrieval_metrics_exact():
    retrieved = ["docA", "docB", "docC", "docD", "docE"]
    relevant = {"docB", "docD"}

    # Recall
    assert recall_at_k(retrieved, relevant, k=1) == 0.0
    assert recall_at_k(retrieved, relevant, k=2) == 0.5  # docB hit
    assert recall_at_k(retrieved, relevant, k=4) == 1.0  # docB and docD hits
    assert recall_at_k(retrieved, set(), k=5) == 0.0

    # Precision
    assert precision_at_k(retrieved, relevant, k=1) == 0.0
    assert precision_at_k(retrieved, relevant, k=2) == 0.5
    assert precision_at_k(retrieved, relevant, k=4) == 0.5
    assert precision_at_k(retrieved, relevant, k=5) == 2 / 5

    # Reciprocal Rank (first hit is docB at rank 2)
    assert reciprocal_rank(retrieved, relevant) == 0.5
    assert reciprocal_rank(retrieved, {"docA"}) == 1.0
    assert reciprocal_rank(retrieved, {"nonexistent"}) == 0.0

    # nDCG@K
    # IDCG for 2 items: 1/log2(2) + 1/log2(3) = 1.0 + 0.6309 = 1.6309
    # DCG: docB at rank 2 -> 1/log2(3) = 0.6309
    #      docD at rank 4 -> 1/log2(5) = 0.4307
    # Total DCG = 1.0616; nDCG = 1.0616 / 1.6309 ~ 0.6509
    ndcg = ndcg_at_k(retrieved, relevant, k=5)
    assert 0.64 <= ndcg <= 0.66
    assert ndcg_at_k(retrieved, set(), k=5) == 0.0


def test_reciprocal_rank_fusion():
    run1 = [
        RetrievalResult(chunk_id="chunk1", score=10.0, rank=1, text="Text 1"),
        RetrievalResult(chunk_id="chunk2", score=8.0, rank=2, text="Text 2"),
        RetrievalResult(chunk_id="chunk3", score=5.0, rank=3, text="Text 3"),
    ]
    run2 = [
        RetrievalResult(chunk_id="chunk2", score=0.9, rank=1, text="Text 2"),
        RetrievalResult(chunk_id="chunk4", score=0.8, rank=2, text="Text 4"),
        RetrievalResult(chunk_id="chunk1", score=0.7, rank=3, text="Text 1"),
    ]

    fused = reciprocal_rank_fusion([run1, run2], k=60, top_k=4)
    assert len(fused) == 4

    # RRF score for chunk2: 1/(60+2) + 1/(60+1) = 1/62 + 1/61 = 0.016129 + 0.016393 = 0.032522
    # RRF score for chunk1: 1/(60+1) + 1/(60+3) = 1/61 + 1/63 = 0.016393 + 0.015873 = 0.032266
    # chunk2 should rank 1st
    assert fused[0].chunk_id == "chunk2"
    assert fused[0].rank == 1
    assert fused[1].chunk_id == "chunk1"
    assert fused[1].rank == 2
    assert fused[0].score > fused[1].score


def test_bm25_and_dense_retrievers():
    chunks = [
        DocumentChunk(
            chunk_id="c1",
            document_id="d1",
            repository="repo",
            source_type="pull_request",
            source_id="101",
            chunk_index=0,
            section="Optimization",
            text="Fast memory allocation for pregel nodes.",
            url="https://github.com/repo/pull/101",
            content_sha256="sha111",
            token_count=10,
        ),
        DocumentChunk(
            chunk_id="c2",
            document_id="d2",
            repository="repo",
            source_type="release",
            source_id="1.0.0",
            chunk_index=0,
            section="Release 1.0.0",
            text="Release tag 1.0.0 introduced prebuilt agent execution.",
            url="https://github.com/repo/releases/tag/1.0.0",
            content_sha256="sha222",
            token_count=10,
        ),
    ]

    # BM25
    bm25_idx = BM25Index()
    bm25_idx.build(chunks)
    bm25_retriever = BM25Retriever(bm25_index=bm25_idx, chunks_lookup={c.chunk_id: c for c in chunks})
    bm25_res = bm25_retriever.search("prebuilt agent", top_k=2)
    assert len(bm25_res) > 0
    assert bm25_res[0].chunk_id == "c2"

    # Dense
    embed = MockEmbeddingProvider(embedding_dim=64)
    vstore = MockVectorStore()
    vecs = embed.embed_texts([c.text for c in chunks])
    vstore.index_chunks(chunks, vecs)
    dense_retriever = DenseRetriever(embedding_provider=embed, vector_store=vstore)
    dense_res = dense_retriever.search("pregel memory", top_k=2)
    assert len(dense_res) == 2

    # Unified Retriever (Hybrid mode)
    unified = UnifiedRetriever(dense_retriever=dense_retriever, bm25_retriever=bm25_retriever, rrf_k=60)
    hybrid_res = unified.retrieve("agent prebuilt", mode="hybrid", top_k=2)
    assert len(hybrid_res) == 2
    assert hybrid_res[0].rank == 1
    assert hybrid_res[0].chunk_id in ["c1", "c2"]


def test_gold_questions_integrity():
    gold_path = Path("data/evaluation/gold_questions.jsonl")
    assert gold_path.exists(), "gold_questions.jsonl must exist"

    questions = load_gold_questions(gold_path)
    assert len(questions) == 20, f"Expected 20 gold questions, got {len(questions)}"

    categories = set(q["category"] for q in questions)
    assert categories == {"lookup", "semantic", "multi_hop", "unanswerable"}

    unanswerable = [q for q in questions if q["is_unanswerable"]]
    assert len(unanswerable) == 5

    # Check that all relevant chunk IDs in answerable questions exist in chunks.jsonl
    chunks_path = Path("data/chunks/chunks.jsonl")
    with open(chunks_path, "r", encoding="utf-8") as f:
        valid_chunk_ids = set(json.loads(line)["chunk_id"] for line in f)

    for q in questions:
        if not q["is_unanswerable"]:
            assert len(q["relevant_chunk_ids"]) > 0, f"Question {q['id']} must have relevant_chunk_ids"
            for cid in q["relevant_chunk_ids"]:
                assert cid in valid_chunk_ids, f"Question {q['id']} references missing chunk_id {cid}"


def test_baseline_retrieval_benchmark_execution(tmp_path):
    output_file = tmp_path / "test_retrieval_baseline.json"
    result = run_baseline_retrieval_benchmark(output_file=output_file)

    assert output_file.exists()
    assert result["num_gold_questions"] == 20
    assert "bm25" in result["baselines"]
    assert "dense" in result["baselines"]
    assert "hybrid" in result["baselines"]

    # Verify memory compliance
    assert result["peak_ram_rss_mb"] < 2000.0, f"Peak RAM {result['peak_ram_rss_mb']} MB exceeded 2000 MB limit"

    # Verify metrics structure
    for mode in ["bm25", "dense", "hybrid"]:
        overall = result["baselines"][mode]["overall"]
        assert "recall@5" in overall
        assert "recall@10" in overall
        assert "mrr" in overall
        assert "ndcg@10" in overall
        assert 0.0 <= overall["mrr"] <= 1.0
