"""Reciprocal Rank Fusion (RRF) for Hybrid Retrieval in VeritasOps."""

from typing import Dict, List, Optional
from src.retrieval.models import RetrievalResult
from src.utils.logging import get_logger

logger = get_logger("retrieval.hybrid")


def reciprocal_rank_fusion(
    runs: List[List[RetrievalResult]],
    k: int = 60,
    top_k: int = 10,
) -> List[RetrievalResult]:
    """
    Fuses multiple ranked candidate lists using standard Reciprocal Rank Fusion (RRF).
    
    Formula:
        RRF_score(d) = sum_{r in runs} 1 / (k + rank_r(d))
        
    Args:
        runs: List of ranked candidate lists (e.g., [dense_results, bm25_results]).
        k: Smoothing constant (default 60, recommended in RRF literature).
        top_k: Number of combined candidates to return.
        
    Returns:
        List of fused RetrievalResult instances sorted descending by RRF score.
    """
    if not runs:
        return []

    # Map chunk_id to accumulated RRF score and representative RetrievalResult
    fused_scores: Dict[str, float] = {}
    candidate_map: Dict[str, RetrievalResult] = {}
    best_single_score: Dict[str, float] = {}

    for run in runs:
        for item in run:
            cid = item.chunk_id
            # item.rank is 1-indexed rank
            rrf_contrib = 1.0 / (k + item.rank)
            fused_scores[cid] = fused_scores.get(cid, 0.0) + rrf_contrib

            # Track highest individual retriever score for tie-breaking
            if cid not in best_single_score or item.score > best_single_score[cid]:
                best_single_score[cid] = item.score

            # Save representative object (prefer one with populated text/url)
            if cid not in candidate_map or (not candidate_map[cid].text and item.text):
                candidate_map[cid] = item

    # Sort items by:
    # 1. Fused RRF score (descending)
    # 2. Best individual score (descending)
    # 3. Chunk ID (ascending) for deterministic stability
    sorted_ids = sorted(
        fused_scores.keys(),
        key=lambda cid: (fused_scores[cid], best_single_score.get(cid, 0.0), cid),
        reverse=True,
    )

    fused_results: List[RetrievalResult] = []
    for rank, cid in enumerate(sorted_ids[:top_k], start=1):
        rep = candidate_map[cid]
        fused_result = RetrievalResult(
            chunk_id=rep.chunk_id,
            score=round(fused_scores[cid], 6),
            rank=rank,
            text=rep.text,
            url=rep.url,
            source_type=rep.source_type,
            document_id=rep.document_id,
            section=rep.section,
            metadata=dict(rep.metadata, rrf_score=round(fused_scores[cid], 6)),
        )
        fused_results.append(fused_result)

    return fused_results
