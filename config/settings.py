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

    # Repository & Ingestion
    GITHUB_TOKEN: Optional[str] = None
    REPOSITORY: str = "langchain-ai/langgraph"

    # LLM Provider Configuration
    LLM_PROVIDER: str = "openai"
    LLM_API_KEY: Optional[str] = None
    LLM_MODEL: str = "gpt-4o-mini"

    # Embedding & Reranker Models
    EMBEDDING_MODEL: str = "BAAI/bge-small-en-v1.5"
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

    # System & Logging
    LOG_LEVEL: str = "INFO"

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
    def INDEXES_DIR(self) -> Path:
        return self.DATA_DIR / "indexes"

    @property
    def EVALUATION_DIR(self) -> Path:
        return self.DATA_DIR / "evaluation"


@lru_cache()
def get_settings() -> Settings:
    """Return a cached instance of system settings."""
    return Settings()
