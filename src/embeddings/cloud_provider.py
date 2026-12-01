import time
from typing import List, Optional
import httpx

from config.settings import get_settings
from src.utils.logging import get_logger

logger = get_logger("embeddings.cloud")


class HuggingFaceEmbeddingProvider:
    """Cloud embedding provider using Hugging Face Serverless Inference API."""

    def __init__(
        self,
        api_key: Optional[str] = None,
        model_id: str = "BAAI/bge-small-en-v1.5",
        embedding_dim: int = 384,
        timeout: float = 30.0,
        max_retries: int = 3,
    ):
        settings = get_settings()
        self._api_key = api_key or settings.EMBEDDING_API_KEY
        self._model_id = model_id
        self._embedding_dim = embedding_dim
        self.timeout = timeout
        self.max_retries = max_retries
        self.endpoint = f"https://api-inference.huggingface.co/pipeline/feature-extraction/{self._model_id}"

    @property
    def model_id(self) -> str:
        return self._model_id

    @property
    def embedding_dim(self) -> int:
        return self._embedding_dim

    def _call_api(self, texts: List[str]) -> List[List[float]]:
        headers = {"Content-Type": "application/json"}
        if self._api_key:
            headers["Authorization"] = f"Bearer {self._api_key}"

        payload = {"inputs": texts, "options": {"wait_for_model": True}}

        for attempt in range(1, self.max_retries + 1):
            try:
                with httpx.Client(timeout=self.timeout) as client:
                    resp = client.post(self.endpoint, headers=headers, json=payload)
                    
                    if resp.status_code == 429:
                        retry_after = int(resp.headers.get("Retry-After", 10))
                        logger.warning("HF Inference 429 rate limit. Backing off %ds (attempt %d/%d)", retry_after, attempt, self.max_retries)
                        if attempt < self.max_retries:
                            time.sleep(retry_after)
                            continue
                        resp.raise_for_status()

                    if resp.status_code in (500, 502, 503, 504):
                        logger.warning("HF Inference transient error %d. Retrying...", resp.status_code)
                        if attempt < self.max_retries:
                            time.sleep(1.5 ** attempt)
                            continue
                    
                    resp.raise_for_status()
                    data = resp.json()
                    
                    # Handle single vs batch response structure
                    if isinstance(data, list) and data and isinstance(data[0], list):
                        return data
                    elif isinstance(data, list) and data and isinstance(data[0], float):
                        return [data]
                    else:
                        raise ValueError(f"Unexpected response structure from HF: {data}")

            except Exception as e:
                logger.error("Embedding API request failed on attempt %d: %s", attempt, str(e))
                if attempt == self.max_retries:
                    raise

        raise RuntimeError(f"Failed to generate embeddings via HF after {self.max_retries} attempts.")

    def embed_texts(self, texts: List[str]) -> List[List[float]]:
        if not texts:
            return []
        return self._call_api(texts)

    def embed_query(self, query: str) -> List[float]:
        results = self._call_api([query])
        return results[0]


CloudEmbeddingProvider = HuggingFaceEmbeddingProvider
