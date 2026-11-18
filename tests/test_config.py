import os
from config.settings import Settings, get_settings


def test_default_settings():
    settings = Settings()
    assert settings.REPOSITORY == "langchain-ai/langgraph"
    assert settings.EXECUTION_MODE == "mock"
    assert settings.DEPLOYMENT_TARGET == "local"
    assert settings.VECTOR_STORE == "memory/mock"
    assert settings.RERANKER_PROVIDER == "none"
    assert settings.LLM_MODEL == "llama-3.3-70b-versatile"
    assert settings.SECONDARY_LLM_MODEL == "gemini-2.0-flash"
    assert settings.MAX_RETRIEVAL_ATTEMPTS == 3
    assert settings.TOP_K_DENSE == 20
    assert settings.TOP_K_BM25 == 20
    assert settings.TOP_K_RERANKED == 5
    assert settings.MAX_ISSUES == 50
    assert settings.MAX_PULL_REQUESTS == 100
    assert settings.EMBEDDING_BATCH_SIZE == 32


def test_directory_paths():
    settings = Settings()
    assert settings.BASE_DIR.exists()
    assert settings.DATA_DIR.name == "data"
    assert settings.RAW_DATA_DIR.name == "raw"
    assert settings.PROCESSED_DATA_DIR.name == "processed"
    assert settings.CHUNKS_DATA_DIR.name == "chunks"
    assert settings.CACHE_DIR.name == "cache"
    assert settings.SQLITE_CACHE_PATH.name == "veritas_cache.db"
    assert settings.INDEXES_DIR.name == "indexes"
    assert settings.EVALUATION_DIR.name == "evaluation"


def test_settings_env_override(monkeypatch):
    monkeypatch.setenv("REPOSITORY", "test-org/test-repo")
    monkeypatch.setenv("EXECUTION_MODE", "cloud")
    monkeypatch.setenv("MAX_RETRIEVAL_ATTEMPTS", "5")
    
    settings = Settings()
    assert settings.REPOSITORY == "test-org/test-repo"
    assert settings.EXECUTION_MODE == "cloud"
    assert settings.MAX_RETRIEVAL_ATTEMPTS == 5


def test_get_settings_cached():
    s1 = get_settings()
    s2 = get_settings()
    assert s1 is s2
