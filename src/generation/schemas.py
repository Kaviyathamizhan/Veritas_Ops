"""Pydantic schemas for evidence-grounded generation and citations."""

from typing import Any, List, Literal, Optional
from pydantic import BaseModel, Field


class Citation(BaseModel):
    """Represents a validated citation mapped to an indexed chunk and canonical URL."""
    index: int  # 1-based index corresponding to [1], [2], etc.
    chunk_id: str
    canonical_url: str
    title: str = ""
    source_type: str = ""


class Claim(BaseModel):
    """An atomic factual claim extracted from the generated answer."""
    claim_text: str
    citation_indices: List[int] = Field(default_factory=list)
    verification_status: Literal["supported", "insufficient", "contradicted", "unverified"] = "unverified"
    evidence_chunk_ids: List[str] = Field(default_factory=list)


class GenerationResponse(BaseModel):
    """Complete structured response from the grounded generation engine."""
    query: str
    answer: str
    claims: List[Claim] = Field(default_factory=list)
    citations: List[Citation] = Field(default_factory=list)
    is_abstention: bool = False
    abstention_reason: Optional[str] = None
    model_used: str = ""
    provider_used: str = ""
    prompt_tokens: int = 0
    completion_tokens: int = 0
    from_cache: bool = False
    execution_time_sec: float = 0.0
