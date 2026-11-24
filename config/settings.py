from functools import lru_cache
from pathlib import Path
from typing import Optional
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore"
    )

    # Orthogonal Configuration Dimensions
    EXECUTION_MODE: str = "mock"             # mock | cloud
    DEPLOYMENT_TARGET: str = "local"         # local | cloud
    VECTOR_STORE: str = "memory/mock"        # memory/mock | qdrant_cloud
    RERANKER_PROVIDER: str = "none"          # none | hosted_provider

    # Repository & Ingestion Target
    GITHUB_TOKEN: Optional[str] = None
    REPOSITORY: str = "langchain-ai/langgraph"

    # Primary Cloud LLM Provider
    LLM_PROVIDER: str = "groq"
    LLM_API_KEY: Optional[str] = None
    LLM_MODEL: str = "llama-3.3-70b-versatile"
    LLM_TEMPERATURE: float = 0.0

    # Secondary Failover LLM Provider
    SECONDARY_LLM_PROVIDER: Optional[str] = "gemini"
    SECONDARY_LLM_API_KEY: Optional[str] = None
    SECONDARY_LLM_MODEL: str = "gemini-2.0-flash"

    # Embedding Provider Configuration
    EMBEDDING_PROVIDER: str = "huggingface"
    EMBEDDING_API_KEY: Optional[str] = None
    EMBEDDING_MODEL: str = "BAAI/bge-small-en-v1.5"
    EMBEDDING_DIM: int = 384

    # Reranker Configuration
    RERANKER_API_KEY: Optional[str] = None
    RERANKER_MODEL: str = "cross-encoder/ms-marco-MiniLM-L-6-v2"

    # Vector Database (Qdrant)
    QDRANT_URL: str = "http://localhost:6333"
    QDRANT_API_KEY: Optional[str] = None
    QDRANT_COLLECTION: str = "veritasops_langgraph"

    # Retrieval & Agent Parameters
    MAX_RETRIEVAL_ATTEMPTS: int = 3
    TOP_K_DENSE: int = 20
    TOP_K_BM25: int = 20
    TOP_K_RERANKED: int = 5

    # Ingestion Budget Limits
    MAX_ISSUES: int = 50
    MAX_PULL_REQUESTS: int = 100
    MAX_COMMENTS_PER_ITEM: int = 20
    MAX_REVIEWS_PER_PR: int = 10
    MAX_DOCS: int = 20
    MAX_CHUNKS: int = 1000
    EMBEDDING_BATCH_SIZE: int = 32
    MAX_EMBEDDING_REQUESTS_PER_RUN: int = 100

    # System, Caching & Telemetry
    LOG_LEVEL: str = "INFO"
    ENABLE_SQLITE_CACHE: bool = True
    PROFILE_MEMORY: bool = True

    # Directory Paths
    @property
    def BASE_DIR(self) -> Path:
        return Path(__file__).resolve().parent.parent

    @property
    def DATA_DIR(self) -> Path:
        return self.BASE_DIR / "data"

    @property
    def RAW_DATA_DIR(self) -> Path:
        return self.DATA_DIR / "raw"

    @property
    def PROCESSED_DATA_DIR(self) -> Path:
        return self.DATA_DIR / "processed"

    @property
    def CHUNKS_DATA_DIR(self) -> Path:
        return self.DATA_DIR / "chunks"

    @property
    def CHUNKS_FILE(self) -> Path:
        return self.CHUNKS_DATA_DIR / "chunks.jsonl"

    @property
    def CACHE_DIR(self) -> Path:
        return self.DATA_DIR / "cache"

    @property
    def SQLITE_CACHE_PATH(self) -> Path:
        return self.CACHE_DIR / "veritas_cache.db"

    @property
    def INDEXES_DIR(self) -> Path:
        return self.DATA_DIR / "indexes"

    @property
    def EVALUATION_DIR(self) -> Path:
        return self.DATA_DIR / "evaluation"


@lru_cache()
def get_settings() -> Settings:
    """Return a cached instance of system settings."""
    return Settings()
