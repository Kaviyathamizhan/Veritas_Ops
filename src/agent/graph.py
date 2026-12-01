"""LangGraph StateGraph compilation for VeritasOps Agentic Workflow."""

from typing import Any, Dict, Optional
from langgraph.graph import StateGraph, END
import psutil

from config.settings import get_settings
from src.agent.grader import EvidenceGrader
from src.agent.reformulator import QueryReformulator
from src.agent.state import AgentState
from src.agent.verifier import ClaimVerifier
from src.generation.grounded_generator import GroundedGenerator
from src.retrieval.models import RetrievalResult
from src.retrieval.unified import UnifiedRetriever
from src.utils.logging import get_logger

logger = get_logger("agent.graph")


def create_agent_graph(
    retriever: UnifiedRetriever,
    generator: GroundedGenerator,
    max_retrieval_attempts: int = 3,
) -> Any:
    """
    Constructs and compiles the cyclic LangGraph agent workflow:
    retrieve -> grade_evidence -> [conditional] -> generate -> verify_claims -> [conditional] -> finalize / abstain
    """
    settings = get_settings()

    # --- Node Definitions ---

    def retrieve_node(state: AgentState) -> Dict[str, Any]:
        attempt = state.get("retrieval_attempts", 0) + 1
        query = state.get("query", "")
        source_filter = state.get("source_type_filter")
        logger.info("[Node: retrieve] Attempt %d: '%s'", attempt, query)

        # Retrieve top candidates using hybrid fusion (fetch more if filtering)
        fetch_top_k = 15 if source_filter else 5
        new_hits = retriever.retrieve(query=query, mode="hybrid", top_k=fetch_top_k, rerank=True)
        if source_filter:
            allowed = {s.lower() for s in source_filter}
            new_hits = [h for h in new_hits if h.source_type.lower() in allowed][:5]

        # Accumulate and deduplicate chunks by chunk_id
        existing = state.get("retrieved_chunks", [])
        existing_ids = {c.chunk_id for c in existing}
        combined = list(existing)
        for h in new_hits:
            if h.chunk_id not in existing_ids:
                combined.append(h)
                existing_ids.add(h.chunk_id)

        trace = list(state.get("trace_steps", []))
        trace.append(f"retrieve (attempt {attempt}: {len(new_hits)} hits)")

        return {
            "retrieval_attempts": attempt,
            "retrieved_chunks": combined,
            "trace_steps": trace,
        }

    def grade_evidence_node(state: AgentState) -> Dict[str, Any]:
        query = state.get("original_query", state.get("query", ""))
        chunks = state.get("retrieved_chunks", [])
        is_sufficient, reason, missing = EvidenceGrader.grade(query, chunks)
        logger.info("[Node: grade_evidence] Sufficient: %s, Missing: %s", is_sufficient, missing)

        trace = list(state.get("trace_steps", []))
        trace.append(f"grade_evidence (sufficient={is_sufficient})")

        return {
            "is_sufficient": is_sufficient,
            "insufficiency_reason": reason,
            "missing_facets": missing,
            "trace_steps": trace,
        }

    def reformulate_node(state: AgentState) -> Dict[str, Any]:
        orig = state.get("original_query", "")
        current = state.get("query", "")
        missing = state.get("missing_facets", [])
        attempt = state.get("retrieval_attempts", 1)

        reformulated = QueryReformulator.reformulate(orig, current, missing, attempt)
        history = list(state.get("reformulation_history", []))
        history.append(reformulated)

        trace = list(state.get("trace_steps", []))
        trace.append(f"reformulate (query='{reformulated}')")

        logger.info("[Node: reformulate] New query: '%s'", reformulated)
        return {
            "query": reformulated,
            "reformulation_history": history,
            "trace_steps": trace,
        }

    def generate_node(state: AgentState) -> Dict[str, Any]:
        query = state.get("original_query", state.get("query", ""))
        chunks = state.get("retrieved_chunks", [])
        logger.info("[Node: generate] Generating grounded response with %d evidence chunks", len(chunks))

        resp = generator.generate(query=query, evidence_chunks=chunks)
        trace = list(state.get("trace_steps", []))
        trace.append("generate")

        return {
            "generation_response": resp,
            "claims": resp.claims,
            "citations": resp.citations,
            "is_abstention": resp.is_abstention,
            "trace_steps": trace,
        }

    def verify_claims_node(state: AgentState) -> Dict[str, Any]:
        claims = state.get("claims", [])
        chunks = state.get("retrieved_chunks", [])
        logger.info("[Node: verify_claims] Verifying %d claims", len(claims))

        verified, all_supported = ClaimVerifier.verify(claims, chunks)
        trace = list(state.get("trace_steps", []))
        trace.append(f"verify_claims (all_supported={all_supported})")

        return {
            "claims": verified,
            "all_claims_supported": all_supported,
            "trace_steps": trace,
        }

    def abstain_node(state: AgentState) -> Dict[str, Any]:
        logger.info("[Node: abstain] Returning explicit abstention.")
        trace = list(state.get("trace_steps", []))
        trace.append("abstain")

        return {
            "is_abstention": True,
            "final_answer": "I do not possess sufficient evidence in the repository to answer this question.",
            "citations": [],
            "trace_steps": trace,
        }

    def finalize_node(state: AgentState) -> Dict[str, Any]:
        logger.info("[Node: finalize] Finalizing response.")
        resp = state.get("generation_response")
        final_text = resp.answer if resp else state.get("final_answer", "")

        process = psutil.Process()
        peak_rss = round(process.memory_info().rss / (1024 * 1024), 2)

        trace = list(state.get("trace_steps", []))
        trace.append(f"finalize (RSS: {peak_rss} MB)")

        return {
            "final_answer": final_text,
            "peak_ram_rss_mb": peak_rss,
            "trace_steps": trace,
        }

    # --- Routing Conditions ---

    def route_after_grade(state: AgentState) -> str:
        if state.get("is_sufficient", False):
            return "generate"
        if state.get("retrieval_attempts", 0) < max_retrieval_attempts:
            return "reformulate"
        return "abstain"

    def route_after_verify(state: AgentState) -> str:
        if state.get("is_abstention", False):
            return "abstain"
        if state.get("all_claims_supported", False):
            return "finalize"
        if state.get("retrieval_attempts", 0) < max_retrieval_attempts:
            return "reformulate"
        return "abstain"

    # --- Build StateGraph ---
    workflow = StateGraph(AgentState)

    workflow.add_node("retrieve", retrieve_node)
    workflow.add_node("grade_evidence", grade_evidence_node)
    workflow.add_node("reformulate", reformulate_node)
    workflow.add_node("generate", generate_node)
    workflow.add_node("verify_claims", verify_claims_node)
    workflow.add_node("abstain", abstain_node)
    workflow.add_node("finalize", finalize_node)

    # Entry edge
    workflow.set_entry_point("retrieve")
    workflow.add_edge("retrieve", "grade_evidence")

    # Conditional edge after grading
    workflow.add_conditional_edges(
        "grade_evidence",
        route_after_grade,
        {
            "generate": "generate",
            "reformulate": "reformulate",
            "abstain": "abstain",
        },
    )

    # Loop back from reformulate to retrieve
    workflow.add_edge("reformulate", "retrieve")

    # After generation, verify claims
    workflow.add_edge("generate", "verify_claims")

    # Conditional edge after verification
    workflow.add_conditional_edges(
        "verify_claims",
        route_after_verify,
        {
            "finalize": "finalize",
            "reformulate": "reformulate",
            "abstain": "abstain",
        },
    )

    # Terminal edges
    workflow.add_edge("finalize", END)
    workflow.add_edge("abstain", END)

    return workflow.compile()
