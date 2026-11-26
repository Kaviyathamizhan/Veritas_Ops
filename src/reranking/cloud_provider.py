"""Cloud-hosted Cross-Encoder Reranker via Hugging Face Serverless or Cohere."""

import time
from typing import List, Optional
import httpx

from config.settings import get_settings
from src.retrieval.models import RetrievalResult
from src.utils.logging import get_logger

logger = get_logger("reranking.cloud")


class CloudCrossEncoderProvider:
    """
    Reranks retrieval candidates using remote cloud cross-encoder endpoints.
    Eliminates local GPU/RAM requirement on the developer laptop.
    """

    def __init__(
        self,
        model_id: Optional[str] = None,
        api_key: Optional[str] = None,
        provider: str = "huggingface",
        timeout: float = 20.0,
        max_retries: int = 3,
    ):
        settings = get_settings()
        self.provider = provider
        self.model_id = model_id or settings.RERANKER_MODEL
        self.api_key = api_key or settings.RERANKER_API_KEY
        self.timeout = timeout
        self.max_retries = max_retries

    @property
    def provider_name(self) -> str:
        return f"{self.provider}:{self.model_id}"

    def rerank(
        self,
        query: str,
        candidates: List[RetrievalResult],
        top_k: int = 5,
    ) -> List[RetrievalResult]:
        if not candidates:
            return []

        if not self.api_key:
            logger.warning("No API key configured for cloud reranker; returning unranked candidates.")
            return candidates[:top_k]

        if self.provider == "cohere":
            return self._rerank_cohere(query, candidates, top_k)
        else:
            return self._rerank_huggingface(query, candidates, top_k)

    def _rerank_huggingface(
        self,
        query: str,
        candidates: List[RetrievalResult],
        top_k: int,
    ) -> List[RetrievalResult]:
        url = f"https://api-inference.huggingface.co/models/{self.model_id}"
        headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json",
        }
        # HF cross-encoder input schema
        payload = {
            "inputs": {
                "source_sentence": query,
                "sentences": [c.text for c in candidates],
            }
        }

        for attempt in range(1, self.max_retries + 1):
            try:
                with httpx.Client(timeout=self.timeout) as client:
                    resp = client.post(url, headers=headers, json=payload)

                if resp.status_code == 200:
                    scores = resp.json()  # list of floats or list of dicts
                    # Handle raw float scores or dictionary responses
                    parsed_scores: List[float] = []
                    if isinstance(scores, list):
                        for item in scores:
                            if isinstance(item, (int, float)):
                                parsed_scores.append(float(item))
                            elif isinstance(item, dict) and "score" in item:
                                parsed_scores.append(float(item["score"]))
                            else:
                                parsed_scores.append(0.0)

                    # Pair candidates with scores
                    scored_candidates = []
                    for idx, c in enumerate(candidates):
                        s = parsed_scores[idx] if idx < len(parsed_scores) else c.score
                        scored_candidates.append((s, c))

                    scored_candidates.sort(key=lambda x: (x[0], x[1].chunk_id), reverse=True)

                    reranked = []
                    for rank, (score, c) in enumerate(scored_candidates[:top_k], start=1):
                        reranked.append(
                            RetrievalResult(
                                chunk_id=c.chunk_id,
                                score=round(score, 6),
                                rank=rank,
                                text=c.text,
                                url=c.url,
                                source_type=c.source_type,
                                document_id=c.document_id,
                                section=c.section,
                                metadata=dict(c.metadata, reranker=self.model_id),
                            )
                        )
                    return reranked

                elif resp.status_code == 503 and attempt < self.max_retries:
                    # Model loading on Hugging Face Serverless
                    wait_time = min(attempt * 3.0, 15.0)
                    logger.warning("HF model %s loading (503). Retrying in %.1fs...", self.model_id, wait_time)
                    time.sleep(wait_time)
                else:
                    logger.error("HuggingFace reranker failed with HTTP %d: %s", resp.status_code, resp.text)
                    break

            except Exception as e:
                logger.error("Exception during HF reranker request (attempt %d): %s", attempt, str(e))
                if attempt < self.max_retries:
                    time.sleep(attempt * 2.0)

        # Fallback to returning original top_k candidates if remote API fails
        logger.warning("Cloud reranking failed; falling back to original first-stage ranking.")
        return candidates[:top_k]

    def _rerank_cohere(
        self,
        query: str,
        candidates: List[RetrievalResult],
        top_k: int,
    ) -> List[RetrievalResult]:
        url = "https://api.cohere.com/v1/rerank"
        headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json",
        }
        payload = {
            "model": self.model_id,
            "query": query,
            "documents": [c.text for c in candidates],
            "top_n": top_k,
        }

        try:
            with httpx.Client(timeout=self.timeout) as client:
                resp = client.post(url, headers=headers, json=payload)

            if resp.status_code == 200:
                data = resp.json()
                results_list = data.get("results", [])
                reranked = []
                for rank, hit in enumerate(results_list, start=1):
                    orig_idx = hit.get("index", 0)
                    orig_c = candidates[orig_idx]
                    score = hit.get("relevance_score", 0.0)
                    reranked.append(
                        RetrievalResult(
                            chunk_id=orig_c.chunk_id,
                            score=round(score, 6),
                            rank=rank,
                            text=orig_c.text,
                            url=orig_c.url,
                            source_type=orig_c.source_type,
                            document_id=orig_c.document_id,
                            section=orig_c.section,
                            metadata=dict(orig_c.metadata, reranker=self.model_id),
                        )
                    )
                return reranked
            else:
                logger.error("Cohere reranker failed with HTTP %d: %s", resp.status_code, resp.text)
        except Exception as e:
            logger.error("Cohere reranker request exception: %s", str(e))

        return candidates[:top_k]
