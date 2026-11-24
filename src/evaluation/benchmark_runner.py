"""Benchmark runner comparing Dense, BM25, and Hybrid RRF retrieval on Gold Questions."""

from datetime import datetime, timezone
import json
from pathlib import Path
from typing import Any, Dict, List, Optional
import psutil

from config.settings import get_settings
from src.evaluation.metrics import ndcg_at_k, precision_at_k, recall_at_k, reciprocal_rank
from src.retrieval.bm25_retriever import BM25Retriever
from src.retrieval.dense_retriever import DenseRetriever
from src.retrieval.models import RetrievalResult
from src.retrieval.unified import UnifiedRetriever
from src.utils.logging import get_logger

logger = get_logger("evaluation.benchmark_runner")


def load_gold_questions(gold_file: Path) -> List[Dict[str, Any]]:
    """Loads gold benchmark questions from JSONL."""
    questions = []
    with open(gold_file, "r", encoding="utf-8") as f:
        for line in f:
            if line.strip():
                questions.append(json.loads(line))
    return questions


def evaluate_retriever_on_queries(
    retriever: UnifiedRetriever,
    mode: str,
    questions: List[Dict[str, Any]],
    top_k: int = 10,
) -> Dict[str, Any]:
    """
    Evaluates a retriever configuration across gold questions.
    Returns aggregated metrics (overall and per-category).
    """
    answerable_questions = [q for q in questions if not q.get("is_unanswerable", False)]
    
    recalls_1 = []
    recalls_5 = []
    recalls_10 = []
    precisions_5 = []
    mrrs = []
    ndcgs_10 = []

    category_metrics: Dict[str, Dict[str, List[float]]] = {}
    detailed_results = []

    for q in questions:
        qid = q["id"]
        category = q.get("category", "default")
        query = q["question"]
        relevant_ids = set(q.get("relevant_chunk_ids", []))
        is_unanswerable = q.get("is_unanswerable", False)

        hits: List[RetrievalResult] = retriever.retrieve(query=query, mode=mode, top_k=top_k)
        retrieved_ids = [h.chunk_id for h in hits]

        if not is_unanswerable and relevant_ids:
            r1 = recall_at_k(retrieved_ids, relevant_ids, k=1)
            r5 = recall_at_k(retrieved_ids, relevant_ids, k=5)
            r10 = recall_at_k(retrieved_ids, relevant_ids, k=10)
            p5 = precision_at_k(retrieved_ids, relevant_ids, k=5)
            rr = reciprocal_rank(retrieved_ids, relevant_ids)
            ndcg10 = ndcg_at_k(retrieved_ids, relevant_ids, k=10)

            recalls_1.append(r1)
            recalls_5.append(r5)
            recalls_10.append(r10)
            precisions_5.append(p5)
            mrrs.append(rr)
            ndcgs_10.append(ndcg10)

            if category not in category_metrics:
                category_metrics[category] = {
                    "recall@1": [],
                    "recall@5": [],
                    "recall@10": [],
                    "precision@5": [],
                    "mrr": [],
                    "ndcg@10": [],
                }
            category_metrics[category]["recall@1"].append(r1)
            category_metrics[category]["recall@5"].append(r5)
            category_metrics[category]["recall@10"].append(r10)
            category_metrics[category]["precision@5"].append(p5)
            category_metrics[category]["mrr"].append(rr)
            category_metrics[category]["ndcg@10"].append(ndcg10)

            detailed_results.append({
                "id": qid,
                "category": category,
                "question": query,
                "is_unanswerable": False,
                "relevant_chunk_ids": list(relevant_ids),
                "retrieved_chunk_ids": retrieved_ids[:5],
                "recall@5": round(r5, 4),
                "recall@10": round(r10, 4),
                "mrr": round(rr, 4),
                "ndcg@10": round(ndcg10, 4),
            })
        else:
            detailed_results.append({
                "id": qid,
                "category": category,
                "question": query,
                "is_unanswerable": True,
                "retrieved_chunk_ids": retrieved_ids[:5],
            })

    def _mean(vals: List[float]) -> float:
        return round(sum(vals) / len(vals), 4) if vals else 0.0

    aggregated = {
        "num_questions": len(questions),
        "num_answerable": len(answerable_questions),
        "overall": {
            "recall@1": _mean(recalls_1),
            "recall@5": _mean(recalls_5),
            "recall@10": _mean(recalls_10),
            "precision@5": _mean(precisions_5),
            "mrr": _mean(mrrs),
            "ndcg@10": _mean(ndcgs_10),
        },
        "by_category": {
            cat: {metric: _mean(vals) for metric, vals in metrics.items()}
            for cat, metrics in category_metrics.items()
        },
        "query_details": detailed_results,
    }

    return aggregated


def run_baseline_retrieval_benchmark(
    gold_file: Optional[Path] = None,
    output_file: Optional[Path] = None,
    dense_retriever: Optional[DenseRetriever] = None,
    bm25_retriever: Optional[BM25Retriever] = None,
) -> Dict[str, Any]:
    """
    Executes baseline retrieval benchmarking across BM25-only, Dense-only, and Hybrid RRF.
    Saves and returns evaluation results.
    """
    settings = get_settings()
    process = psutil.Process()
    initial_rss = process.memory_info().rss / (1024 * 1024)

    gold_path = gold_file or (settings.EVALUATION_DIR / "gold_questions.jsonl")
    out_path = output_file or (settings.EVALUATION_DIR / "retrieval_baseline.json")

    logger.info("Starting Baseline Retrieval Benchmark on %s (Initial RSS: %.2f MB)", gold_path, initial_rss)
    questions = load_gold_questions(gold_path)
    logger.info("Loaded %d gold questions (Categories: %s)", len(questions), set(q['category'] for q in questions))

    # Initialize retrievers if not provided
    if bm25_retriever is None:
        bm25_retriever = BM25Retriever()

    if dense_retriever is None:
        if settings.EXECUTION_MODE == "mock":
            from src.embeddings.mock_provider import MockEmbeddingProvider
            from src.retrieval.vector_store import MockVectorStore
            import json
            from src.processing.schemas import DocumentChunk

            embed_prov = MockEmbeddingProvider(embedding_dim=settings.EMBEDDING_DIM)
            vstore = MockVectorStore()
            
            # Populate MockVectorStore with indexed chunks from disk
            if settings.CHUNKS_FILE.exists():
                chunks_to_index = []
                with open(settings.CHUNKS_FILE, "r", encoding="utf-8") as f:
                    for line in f:
                        if line.strip():
                            chunks_to_index.append(DocumentChunk(**json.loads(line)))
                texts = [c.text for c in chunks_to_index]
                vecs = embed_prov.embed_texts(texts)
                vstore.index_chunks(chunks_to_index, vecs)
            dense_retriever = DenseRetriever(embedding_provider=embed_prov, vector_store=vstore)
        else:
            from src.embeddings.cached_provider import CachedEmbeddingProvider
            from src.embeddings.cloud_provider import CloudEmbeddingProvider
            from src.retrieval.vector_store import QdrantVectorStore

            raw_prov = CloudEmbeddingProvider()
            embed_prov = CachedEmbeddingProvider(raw_prov)
            vstore = QdrantVectorStore(collection_name=settings.QDRANT_COLLECTION)
            dense_retriever = DenseRetriever(embedding_provider=embed_prov, vector_store=vstore)

    retriever = UnifiedRetriever(dense_retriever=dense_retriever, bm25_retriever=bm25_retriever, rrf_k=60)

    modes = ["bm25", "dense", "hybrid"]
    results_by_mode = {}

    for mode in modes:
        logger.info("Evaluating retrieval mode: %s...", mode)
        eval_metrics = evaluate_retriever_on_queries(retriever, mode=mode, questions=questions, top_k=10)
        results_by_mode[mode] = eval_metrics
        logger.info(
            "Mode '%s' -> Recall@10: %.4f | MRR: %.4f | nDCG@10: %.4f",
            mode,
            eval_metrics["overall"]["recall@10"],
            eval_metrics["overall"]["mrr"],
            eval_metrics["overall"]["ndcg@10"],
        )

    peak_rss = process.memory_info().rss / (1024 * 1024)

    benchmark_manifest = {
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "execution_mode": settings.EXECUTION_MODE,
        "vector_store": settings.VECTOR_STORE,
        "embedding_model": settings.EMBEDDING_MODEL,
        "num_gold_questions": len(questions),
        "peak_ram_rss_mb": round(peak_rss, 2),
        "ram_target_mb": 2000.0,
        "baselines": results_by_mode,
    }

    out_path.parent.mkdir(parents=True, exist_ok=True)
    with open(out_path, "w", encoding="utf-8") as f:
        json.dump(benchmark_manifest, f, indent=2)

    logger.info("Baseline benchmark complete. Manifest saved to %s (Peak RSS: %.2f MB)", out_path, peak_rss)
    return benchmark_manifest
