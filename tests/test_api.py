"""Integration and unit tests for Phase 10: FastAPI Service & Streamlit UI."""

from fastapi.testclient import TestClient
import pytest

from src.api.app import app, _agents
from src.generation.cloud_provider import LLMProviderError, RateLimitExceededError
from src.ui.app import run_query_inprocess


@pytest.fixture
def client():
    _agents.clear()
    with TestClient(app) as test_client:
        yield test_client


def test_health_endpoint(client):
    resp = client.get("/health")
    assert resp.status_code == 200
    data = resp.json()
    assert data["status"] == "ok"
    assert data["repository"] == "langchain-ai/langgraph"
    assert data["execution_mode"] in ("mock", "cloud")
    assert data["indexed_chunks_count"] > 0
    assert data["current_ram_rss_mb"] < 2000.0


def test_ask_answerable_mock_mode(client):
    resp = client.post(
        "/ask",
        json={
            "question": "Who authored pull request #9631 and what optimization did it implement?",
            "execution_mode": "mock",
        },
    )
    assert resp.status_code == 200
    data = resp.json()
    assert data["status"] == "answered"
    assert len(data["answer"]) > 0
    assert len(data["citations"]) > 0
    assert data["citations"][0]["url"].startswith("https://github.com/")
    assert data["metadata"]["execution_mode"] == "mock"
    assert data["metadata"]["peak_ram_rss_mb"] < 500.0


def test_ask_unanswerable_abstention(client):
    resp = client.post(
        "/ask",
        json={
            "question": "What is the CUDA kernel block size configuration used for FP8 matrix multiplication in LangGraph?",
            "execution_mode": "mock",
        },
    )
    assert resp.status_code == 200
    data = resp.json()
    assert data["status"] == "abstained"
    assert "sufficient evidence" in data["answer"].lower()
    assert len(data["limitations"]) >= 1


def test_ask_source_type_filter(client):
    resp = client.post(
        "/ask",
        json={
            "question": "What optimization did pull request #9631 implement?",
            "source_type_filter": ["pull_request"],
            "execution_mode": "mock",
        },
    )
    assert resp.status_code == 200
    data = resp.json()
    assert data["status"] in ("answered", "abstained")
    for cit in data["citations"]:
        assert cit["source_type"] == "pull_request"


def test_ask_quota_exhaustion_handling(client, monkeypatch):
    class QuotaMockAgent:
        def investigate(self, **kwargs):
            raise RateLimitExceededError("Groq daily token limit exceeded (429)")

    monkeypatch.setattr("src.api.app.get_agent", lambda execution_mode=None: QuotaMockAgent())
    resp = client.post(
        "/ask",
        json={"question": "What changed in release 1.2.22?", "execution_mode": "cloud"},
    )
    assert resp.status_code == 200
    data = resp.json()
    assert data["status"] == "quota_exhausted"
    assert "quota" in data["answer"].lower()


def test_ask_service_limitation_handling(client, monkeypatch):
    class FailingMockAgent:
        def investigate(self, **kwargs):
            raise LLMProviderError("Upstream 503 unavailable")

    monkeypatch.setattr("src.api.app.get_agent", lambda execution_mode=None: FailingMockAgent())
    resp = client.post(
        "/ask",
        json={"question": "What changed in release 1.2.22?", "execution_mode": "cloud"},
    )
    assert resp.status_code == 200
    data = resp.json()
    assert data["status"] == "service_limitation"


def test_get_source_document_found_and_not_found(client):
    doc_id = "langchain-ai/langgraph:pull_request:9631"
    resp = client.get(f"/sources/{doc_id}")
    assert resp.status_code == 200
    data = resp.json()
    assert data["document_id"] == doc_id
    assert data["source_type"] == "pull_request"
    assert data["url"] == "https://github.com/langchain-ai/langgraph/pull/9631"
    assert len(data["chunks"]) > 0

    missing = client.get("/sources/langchain-ai/langgraph:issue:9999999")
    assert missing.status_code == 404


def test_admin_index_endpoint(client):
    resp = client.post("/admin/index", json={"execution_mode": "mock", "vector_store": "memory/mock"})
    assert resp.status_code == 200
    data = resp.json()
    assert data["status"] == "completed"
    assert data["chunks_indexed"] > 0
    assert data["peak_ram_rss_mb"] < 500.0


def test_streamlit_inprocess_helper():
    result = run_query_inprocess(
        question="Who authored pull request #9631 and what optimization did it implement?",
        execution_mode="mock",
    )
    assert result["status"] == "answered"
    assert len(result["citations"]) > 0
    assert result["metadata"]["peak_ram_rss_mb"] < 500.0
