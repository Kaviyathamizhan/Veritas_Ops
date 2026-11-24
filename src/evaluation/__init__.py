"""Evaluation package for VeritasOps."""

from src.evaluation.metrics import (
    recall_at_k,
    precision_at_k,
    reciprocal_rank,
    ndcg_at_k,
)
from src.evaluation.benchmark_runner import (
    load_gold_questions,
    evaluate_retriever_on_queries,
    run_baseline_retrieval_benchmark,
)

__all__ = [
    "recall_at_k",
    "precision_at_k",
    "reciprocal_rank",
    "ndcg_at_k",
    "load_gold_questions",
    "evaluate_retriever_on_queries",
    "run_baseline_retrieval_benchmark",
]
