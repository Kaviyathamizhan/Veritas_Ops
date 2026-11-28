"""Unit and integration tests for Phase 8: LangGraph Agentic Workflow & Verification."""

import pytest

from src.agent.grader import EvidenceGrader
from src.agent.pipeline import VeritasAgent
from src.agent.reformulator import QueryReformulator
from src.agent.verifier import ClaimVerifier
from src.generation.schemas import Claim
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


def test_evidence_grader_sufficient(sample_evidence):
    query = "What release included PR #9631?"
    is_sufficient, reason, missing = EvidenceGrader.grade(query, sample_evidence)
    assert is_sufficient is True
    assert len(missing) == 0


def test_evidence_grader_unanswerable():
    query = "What CUDA kernel block size is configured for FP8 matrix multiplication?"
    is_sufficient, reason, missing = EvidenceGrader.grade(query, [])
    assert is_sufficient is False
    assert "out_of_scope" in missing or "all_evidence" in missing


def test_query_reformulator():
    orig_query = "Which release included pull request #9631?"
    reformulated = QueryReformulator.reformulate(
        original_query=orig_query,
        current_query=orig_query,
        missing_facets=["release_association"],
        attempt=1,
    )
    assert "release" in reformulated.lower()
    assert "9631" in reformulated


def test_claim_verifier(sample_evidence):
    claims = [
        Claim(
            claim_text="PR #9631 skips message conversion for plain messages",
            citation_indices=[1],
            evidence_chunk_ids=["langchain-ai/langgraph:pull_request:9631:chunk:0"],
        ),
        Claim(
            claim_text="LangGraph was deployed on Ethereum blockchain smart contracts",
            citation_indices=[1],
            evidence_chunk_ids=["langchain-ai/langgraph:pull_request:9631:chunk:0"],
        ),
    ]

    verified, all_supported = ClaimVerifier.verify(claims, sample_evidence)
    assert len(verified) == 2
    assert verified[0].verification_status == "supported"
    assert verified[1].verification_status == "insufficient"
    assert all_supported is False


def test_agent_investigate_answerable():
    agent = VeritasAgent()
    query = "Who authored pull request #9631 and what optimization did it implement?"

    result = agent.investigate(query)

    assert result["query"] == query
    assert len(result["answer"]) > 0
    assert result["is_abstention"] is False
    assert result["retrieval_attempts"] >= 1
    assert len(result["trace_steps"]) > 0
    assert result["peak_ram_rss_mb"] < 2000.0, "RAM exceeded 2000 MB limit"


def test_agent_investigate_unanswerable_abstention():
    agent = VeritasAgent()
    query = "What is the CUDA kernel configuration used for FP8 matrix multiplication in LangGraph?"

    result = agent.investigate(query)

    assert result["is_abstention"] is True
    assert "sufficient evidence" in result["answer"].lower()
    assert any("abstain" in step for step in result["trace_steps"])


def test_agent_bounded_retries():
    agent = VeritasAgent(max_retrieval_attempts=2)
    # A query with missing facets that cannot be satisfied in 2 attempts
    query = "Which release contains mythical patch #99999 for quantum teleportation?"

    result = agent.investigate(query)

    # Must terminate within max_retrieval_attempts (2) and abstain
    assert result["retrieval_attempts"] <= 2
    assert result["is_abstention"] is True
