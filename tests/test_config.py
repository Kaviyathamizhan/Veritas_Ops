import os
from config.settings import Settings, get_settings


def test_default_settings():
    settings = Settings()
    assert settings.REPOSITORY == "langchain-ai/langgraph"
    assert settings.MAX_RETRIEVAL_ATTEMPTS == 3
    assert settings.TOP_K_DENSE == 20
    assert settings.TOP_K_BM25 == 20
    assert settings.TOP_K_RERANKED == 5


def test_directory_paths():
    settings = Settings()
    assert settings.BASE_DIR.exists()
    assert settings.DATA_DIR.name == "data"
    assert settings.RAW_DATA_DIR.name == "raw"
    assert settings.PROCESSED_DATA_DIR.name == "processed"
    assert settings.CHUNKS_DATA_DIR.name == "chunks"
    assert settings.INDEXES_DIR.name == "indexes"
    assert settings.EVALUATION_DIR.name == "evaluation"


def test_settings_env_override(monkeypatch):
    monkeypatch.setenv("REPOSITORY", "test-org/test-repo")
    monkeypatch.setenv("MAX_RETRIEVAL_ATTEMPTS", "5")
    
    settings = Settings()
    assert settings.REPOSITORY == "test-org/test-repo"
    assert settings.MAX_RETRIEVAL_ATTEMPTS == 5


def test_get_settings_cached():
    s1 = get_settings()
    s2 = get_settings()
    assert s1 is s2
