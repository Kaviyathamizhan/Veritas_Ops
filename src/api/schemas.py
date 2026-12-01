"""Pydantic request and response schemas for VeritasOps FastAPI service."""

from typing import Any, Dict, List, Literal, Optional
from pydantic import BaseModel, Field


class HealthResponse(BaseModel):
    """System health, configuration dimensions, and memory telemetry."""
    status: Literal["ok", "degraded"] = "ok"
    repository: str
    execution_mode: str
    deployment_target: str
    vector_store: str
    reranker_provider: str
    llm_provider: str
    llm_model: str
    indexed_chunks_count: int = 0
    cache_stats: Dict[str, int] = Field(default_factory=dict)
    current_ram_rss_mb: float
    ram_target_mb: float = 2000.0


class AskRequest(BaseModel):
    """Request contract for POST /ask."""
    question: str = Field(..., min_length=3, max_length=2000, description="Technical repository investigation query.")
    repository: Optional[str] = Field(default=None, description="Target repository identifier.")
    source_type_filter: Optional[List[str]] = Field(
        default=None,
        description="Optional source types filter (issue, pull_request, commit, release, documentation).",
    )
    execution_mode: Optional[Literal["mock", "cloud"]] = Field(
        default=None,
        description="Optional runtime execution mode override.",
    )


class CitationResponse(BaseModel):
    """Resolved citation returned by POST /ask."""
    citation_id: int
    chunk_id: str
    source_type: str
    title: str
    url: str
    excerpt: str = ""
    score: Optional[float] = None


class ClaimResponse(BaseModel):
    """Atomic claim and verification verdict."""
    claim_text: str
    citation_indices: List[int] = Field(default_factory=list)
    verification_status: str = "unverified"
    evidence_chunk_ids: List[str] = Field(default_factory=list)


class TokenUsageResponse(BaseModel):
    """Token consumption breakdown."""
    prompt_tokens: int = 0
    completion_tokens: int = 0
    total_tokens: int = 0


class AskMetadata(BaseModel):
    """Operational, provider, and RAM telemetry for an investigation turn."""
    execution_mode: str
    vector_store: str
    reranker_provider: str
    retrieval_attempts: int = 1
    verification_status: str = "passed"
    cloud_provider: str = "mock"
    llm_model: str = "mock"
    failover_occurred: bool = False
    from_cache: bool = False
    peak_ram_rss_mb: float = 0.0
    latency_ms: float = 0.0
    tokens: TokenUsageResponse = Field(default_factory=TokenUsageResponse)
    estimated_cost_usd: float = 0.0
    trace_steps: List[str] = Field(default_factory=list)


class AskResponse(BaseModel):
    """Structured response contract for POST /ask."""
    status: Literal["answered", "abstained", "quota_exhausted", "service_limitation", "error"]
    answer: str
    citations: List[CitationResponse] = Field(default_factory=list)
    claims: List[ClaimResponse] = Field(default_factory=list)
    limitations: List[str] = Field(default_factory=list)
    metadata: AskMetadata


class SourceChunkItem(BaseModel):
    """Chunk record associated with a source document."""
    chunk_id: str
    chunk_index: int
    section: Optional[str] = None
    text: str
    token_count: int


class SourceDocumentResponse(BaseModel):
    """Full source document and chunk provenance for GET /sources/{document_id}."""
    document_id: str
    repository: str
    source_type: str
    source_id: str
    title: Optional[str] = None
    url: str
    author: Optional[str] = None
    created_at: Optional[str] = None
    text: str
    chunks: List[SourceChunkItem] = Field(default_factory=list)
    metadata: Dict[str, Any] = Field(default_factory=dict)


class AdminIndexRequest(BaseModel):
    """Request parameters for POST /admin/index."""
    execution_mode: Optional[Literal["mock", "cloud"]] = None
    vector_store: Optional[Literal["memory/mock", "qdrant_cloud"]] = None


class AdminIndexResponse(BaseModel):
    """Indexing summary returned by POST /admin/index."""
    status: Literal["completed", "failed"]
    execution_mode: str
    vector_store: str
    chunks_indexed: int
    peak_ram_rss_mb: float
    duration_sec: float
    cache_stats: Dict[str, int] = Field(default_factory=dict)
