"""Unit and integration tests for Phase 7: Grounded Generation, Citations & Failover."""

import pytest

from src.cache.sqlite_cache import SQLiteCache
from src.generation.cached_provider import CachedLLMProvider
from src.generation.citations import CitationValidator
from src.generation.cloud_provider import RateLimitExceededError
from src.generation.failover import FailoverLLMProvider
from src.generation.grounded_generator import GroundedGenerator
from src.generation.mock_provider import MockLLMProvider
from src.retrieval.models import RetrievalResult


@pytest.fixture
def sample_evidence():
    return [
        RetrievalResult(
            chunk_id="langchain-ai/langgraph:pull_request:9631:chunk:0",
            score=0.95,
            rank=1,
            text="PR #9631 skips message conversion in add_messages for plain messages, yielding 2.7x speedup.",
            url="https://github.com/langchain-ai/langgraph/pull/9631",
            source_type="pull_request",
            section="Optimization",
        ),
        RetrievalResult(
            chunk_id="langchain-ai/langgraph:release:1.2.22:chunk:0",
            score=0.88,
            rank=2,
            text="Release 1.2.22 includes perf improvements from PR #9631 and child graph streaming fixes.",
            url="https://github.com/langchain-ai/langgraph/releases/tag/1.2.22",
            source_type="release",
            section="Release 1.2.22",
        ),
    ]


def test_mock_llm_grounded_answer(sample_evidence):
    provider = MockLLMProvider()
    generator = GroundedGenerator(llm_provider=provider)

    query = "What optimization did PR #9631 introduce?"
    response = generator.generate(query=query, evidence_chunks=sample_evidence)

    assert not response.is_abstention
    assert len(response.citations) > 0
    # First citation should resolve to PR 9631 canonical URL
    assert response.citations[0].canonical_url == "https://github.com/langchain-ai/langgraph/pull/9631"
    assert response.citations[0].chunk_id == "langchain-ai/langgraph:pull_request:9631:chunk:0"
    assert len(response.claims) > 0


def test_mock_llm_abstention():
    provider = MockLLMProvider()
    generator = GroundedGenerator(llm_provider=provider)

    # Question on out-of-scope technology
    query = "What CUDA kernel block size is configured for FP8 matrix multiplication in LangGraph?"
    response = generator.generate(query=query, evidence_chunks=[])

    assert response.is_abstention
    assert "insufficient evidence" in response.answer.lower() or response.is_abstention


def test_citation_validator_hallucination_detection(sample_evidence):
    # Text with citation [1] (valid) and [7] (hallucinated since only 2 evidence items exist)
    text = "PR #9631 skips conversion [1], but also activates quantum compression [7]."

    indices = CitationValidator.extract_citation_indices(text)
    assert indices == [1, 7]

    valid, hallucinated = CitationValidator.resolve_citations(indices, sample_evidence)
    assert len(valid) == 1
    assert valid[0].index == 1
    assert hallucinated == [7]


def test_cached_llm_provider(tmp_path):
    db_file = tmp_path / "test_llm_cache.db"
    cache = SQLiteCache(db_path=db_file)
    mock_base = MockLLMProvider()
    cached_llm = CachedLLMProvider(provider=mock_base, cache=cache)

    prompt = "What is LangGraph?"
    # 1. First call: miss
    out1 = cached_llm.generate(prompt)
    assert out1["from_cache"] is False

    stats = cache.stats()
    assert stats["cached_completions"] == 1

    # 2. Second call: hit
    out2 = cached_llm.generate(prompt)
    assert out2["from_cache"] is True
    assert out2["content"] == out1["content"]


def test_failover_llm_provider():
    class FailingProvider:
        @property
        def provider_name(self) -> str:
            return "failing_groq"

        @property
        def model_name(self) -> str:
            return "groq-model"

        def generate(self, prompt, **kwargs):
            raise RateLimitExceededError("Rate limit 429 reached on Groq")

    class WorkingProvider:
        @property
        def provider_name(self) -> str:
            return "backup_gemini"

        @property
        def model_name(self) -> str:
            return "gemini-model"

        def generate(self, prompt, **kwargs):
            return {
                "content": "### Answer\nBackup response from Gemini [1].",
                "prompt_tokens": 10,
                "completion_tokens": 10,
                "model": "gemini-model",
            }

    failover = FailoverLLMProvider(primary=FailingProvider(), secondary=WorkingProvider())
    result = failover.generate("test prompt")

    assert result["provider"] == "backup_gemini"
    assert result.get("failover_occurred") is True
    assert "Rate limit 429" in result.get("primary_error", "")
