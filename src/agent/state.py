"""State definitions for VeritasOps LangGraph Agent."""

from typing import Any, Dict, List, Optional, TypedDict
from src.generation.schemas import Citation, Claim, GenerationResponse
from src.retrieval.models import RetrievalResult


class AgentState(TypedDict, total=False):
    """LangGraph agent state tracking multi-step investigation."""
    query: str
    original_query: str
    source_type_filter: Optional[List[str]]
    reformulation_history: List[str]
    retrieval_attempts: int
    max_retrieval_attempts: int
    retrieved_chunks: List[RetrievalResult]
    is_sufficient: bool
    insufficiency_reason: Optional[str]
    missing_facets: List[str]
    generation_response: Optional[GenerationResponse]
    verification_results: List[Dict[str, Any]]
    all_claims_supported: bool
    is_abstention: bool
    final_answer: str
    citations: List[Citation]
    claims: List[Claim]
    execution_mode: str
    peak_ram_rss_mb: float
    trace_steps: List[str]
