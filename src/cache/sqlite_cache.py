import datetime
import json
from pathlib import Path
import sqlite3
from typing import Any, Dict, List, Optional

from config.settings import get_settings
from src.utils.logging import get_logger

logger = get_logger("cache.sqlite")


class SQLiteCache:
    """Persistent SQLite cache for remote embeddings, LLM completions, and reranker scores."""

    def __init__(self, db_path: Optional[Path] = None):
        settings = get_settings()
        self.db_path = db_path or settings.SQLITE_CACHE_PATH
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._init_db()

    def _get_connection(self) -> sqlite3.Connection:
        conn = sqlite3.connect(str(self.db_path), timeout=30.0)
        conn.row_factory = sqlite3.Row
        return conn

    def _init_db(self):
        with self._get_connection() as conn:
            cursor = conn.cursor()
            # 1. Embedding Cache
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS embedding_cache (
                    model_id TEXT NOT NULL,
                    text_sha256 TEXT NOT NULL,
                    embedding_dim INTEGER NOT NULL,
                    vector_json TEXT NOT NULL,
                    created_at TEXT NOT NULL,
                    PRIMARY KEY (model_id, text_sha256)
                )
            """)
            # 2. LLM Completion Cache
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS llm_completion_cache (
                    model_id TEXT NOT NULL,
                    prompt_version TEXT NOT NULL,
                    prompt_sha256 TEXT NOT NULL,
                    temperature REAL NOT NULL,
                    response_json TEXT NOT NULL,
                    prompt_tokens INTEGER,
                    completion_tokens INTEGER,
                    created_at TEXT NOT NULL,
                    PRIMARY KEY (model_id, prompt_version, prompt_sha256, temperature)
                )
            """)
            # 3. Reranker Score Cache
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS reranker_cache (
                    model_id TEXT NOT NULL,
                    query_sha256 TEXT NOT NULL,
                    candidate_ids_hash TEXT NOT NULL,
                    ranked_scores_json TEXT NOT NULL,
                    created_at TEXT NOT NULL,
                    PRIMARY KEY (model_id, query_sha256, candidate_ids_hash)
                )
            """)
            conn.commit()

    # --- Embedding Cache Operations ---

    def get_embedding(self, model_id: str, text_sha256: str) -> Optional[List[float]]:
        """Retrieve cached vector floats by model_id and text SHA256 hash."""
        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute(
                "SELECT vector_json FROM embedding_cache WHERE model_id = ? AND text_sha256 = ?",
                (model_id, text_sha256)
            )
            row = cursor.fetchone()
            if row:
                return json.loads(row["vector_json"])
        return None

    def set_embedding(self, model_id: str, text_sha256: str, vector: List[float]):
        """Store vector in persistent cache."""
        now = datetime.datetime.now(datetime.timezone.utc).isoformat()
        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute(
                """
                INSERT OR REPLACE INTO embedding_cache 
                (model_id, text_sha256, embedding_dim, vector_json, created_at)
                VALUES (?, ?, ?, ?, ?)
                """,
                (model_id, text_sha256, len(vector), json.dumps(vector), now)
            )
            conn.commit()

    # --- LLM Completion Cache Operations ---

    def get_llm_completion(
        self, model_id: str, prompt_version: str, prompt_sha256: str, temperature: float = 0.0
    ) -> Optional[Dict[str, Any]]:
        """Retrieve cached LLM completion."""
        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute(
                """
                SELECT response_json, prompt_tokens, completion_tokens FROM llm_completion_cache
                WHERE model_id = ? AND prompt_version = ? AND prompt_sha256 = ? AND temperature = ?
                """,
                (model_id, prompt_version, prompt_sha256, temperature)
            )
            row = cursor.fetchone()
            if row:
                return {
                    "response": json.loads(row["response_json"]),
                    "prompt_tokens": row["prompt_tokens"],
                    "completion_tokens": row["completion_tokens"],
                }
        return None

    def set_llm_completion(
        self,
        model_id: str,
        prompt_version: str,
        prompt_sha256: str,
        response_data: Any,
        prompt_tokens: int = 0,
        completion_tokens: int = 0,
        temperature: float = 0.0,
    ):
        """Store LLM response in cache."""
        now = datetime.datetime.now(datetime.timezone.utc).isoformat()
        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute(
                """
                INSERT OR REPLACE INTO llm_completion_cache
                (model_id, prompt_version, prompt_sha256, temperature, response_json, prompt_tokens, completion_tokens, created_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    model_id,
                    prompt_version,
                    prompt_sha256,
                    temperature,
                    json.dumps(response_data),
                    prompt_tokens,
                    completion_tokens,
                    now,
                )
            )
            conn.commit()

    # --- Reranker Score Cache Operations ---

    def get_reranker_scores(
        self, model_id: str, query_sha256: str, candidate_ids_hash: str
    ) -> Optional[List[Dict[str, Any]]]:
        """Retrieve cached reranker scores."""
        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute(
                """
                SELECT ranked_scores_json FROM reranker_cache
                WHERE model_id = ? AND query_sha256 = ? AND candidate_ids_hash = ?
                """,
                (model_id, query_sha256, candidate_ids_hash)
            )
            row = cursor.fetchone()
            if row:
                return json.loads(row["ranked_scores_json"])
        return None

    def set_reranker_scores(
        self, model_id: str, query_sha256: str, candidate_ids_hash: str, ranked_scores: List[Any]
    ):
        """Store reranker scores in cache."""
        now = datetime.datetime.now(datetime.timezone.utc).isoformat()
        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute(
                """
                INSERT OR REPLACE INTO reranker_cache
                (model_id, query_sha256, candidate_ids_hash, ranked_scores_json, created_at)
                VALUES (?, ?, ?, ?, ?)
                """,
                (model_id, query_sha256, candidate_ids_hash, json.dumps(ranked_scores), now)
            )
            conn.commit()

    def stats(self) -> Dict[str, int]:
        """Return counts of cached entries across all tables."""
        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("SELECT COUNT(*) FROM embedding_cache")
            embeddings = cursor.fetchone()[0]
            cursor.execute("SELECT COUNT(*) FROM llm_completion_cache")
            completions = cursor.fetchone()[0]
            cursor.execute("SELECT COUNT(*) FROM reranker_cache")
            rerankers = cursor.fetchone()[0]
        return {
            "cached_embeddings": embeddings,
            "cached_completions": completions,
            "cached_rerankings": rerankers,
        }


_cache_instance: Optional[SQLiteCache] = None


def get_cache() -> SQLiteCache:
    """Return singleton SQLiteCache instance."""
    global _cache_instance
    if _cache_instance is None:
        _cache_instance = SQLiteCache()
    return _cache_instance
