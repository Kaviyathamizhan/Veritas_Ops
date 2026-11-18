# 05 --- Backend Schema and Data Model

## VeritasOps: Strongly Typed Data Contracts & Schemas

**Version:** 1.3 (Production-Grade Hybrid Architecture & Realistic Free-Tier Governance)  
**Status:** Approved Schema Specification  

---

## 1. Hardware Constraints and Resource Management

### 1.1 Development Hardware Specifications
- **Hardware Profile**: Intel Core i5-1235U, 8.00 GB RAM (~7.69 GB usable), Intel UHD Graphics (128 MB VRAM), Windows 11 64-bit.
- **Working-Set Memory Budget**: Additional peak process RSS must remain strictly within **1.0 to 2.0 GB**.
- **Data Model Memory Constraints**:
  - All schemas serialize and deserialize efficiently using Pydantic v2.
  - Streaming readers process `.jsonl` files line-by-line using Python generators (`yield`) without buffering large lists of model instances in workstation RAM.
  - Telemetry schemas explicitly capture process memory consumption (`peak_ram_rss_mb`) alongside token, latency, and provider attribution.

---

## 2. Core Entity Schemas

### 2.1 SourceDocument (Normalized Document)
Represents a complete GitHub artifact prior to chunking.

```python
class SourceDocument(BaseModel):
    document_id: str             # e.g. "langchain-ai/langgraph:issue:9689"
    repository: str              # "langchain-ai/langgraph"
    source_type: str             # "issue" | "pull_request" | "commit" | "release" | "documentation"
    source_id: str               # "9689" | "9693" | "c0ffee1" | "1.2.21" | "docs/concepts.md"
    title: Optional[str] = None  # Artifact title or commit headline
    text: str                    # Normalized Markdown / text content
    url: str                     # Canonical external GitHub URL
    author: Optional[str] = None # Author username where relevant
    created_at: Optional[str] = None # ISO-8601 timestamp
    updated_at: Optional[str] = None
    metadata: Dict[str, Any] = Field(default_factory=dict) # Source-specific attributes (labels, state, merge status)
```

### 2.2 DocumentChunk (Retrieval Unit)
Represents a source-aware segment of a `SourceDocument`.

```python
class DocumentChunk(BaseModel):
    chunk_id: str                # e.g. "langchain-ai/langgraph:pull_request:9693:chunk:1"
    document_id: str             # Parent SourceDocument ID
    repository: str              # "langchain-ai/langgraph"
    source_type: str             # Inherited source type
    source_id: str               # Inherited source ID
    chunk_index: int             # 0-indexed position within parent document
    section: Optional[str] = None # Section heading or comment boundary
    text: str                    # Chunk text content
    content_sha256: str          # SHA256 hash of text for caching and deduplication
    token_count: int             # Estimated token count
    url: str                     # Canonical source URL
    metadata: Dict[str, Any] = Field(default_factory=dict)
```

### 2.3 Persistent SQLite Cache Schemas
All remote inference outputs and embeddings are persisted in `data/cache/veritas_cache.db`:

```python
class EmbeddingCacheEntry(BaseModel):
    model_id: str                # e.g. "BAAI/bge-small-en-v1.5" or "mock-embed"
    text_sha256: str             # SHA256 of normalized text
    embedding_dim: int           # e.g. 384
    vector: List[float]          # Dense float vector
    created_at: str              # ISO-8601 timestamp

class LLMCompletionCacheEntry(BaseModel):
    model_id: str                # e.g. "llama-3.3-70b-versatile"
    prompt_version: str          # e.g. "v1.2"
    prompt_sha256: str           # SHA256 of system + user prompt
    temperature: float           # e.g. 0.0
    response_json: str           # Serialized structured response
    prompt_tokens: int
    completion_tokens: int
    created_at: str

class RerankerCacheEntry(BaseModel):
    model_id: str                # e.g. "cross-encoder/ms-marco-MiniLM-L-6-v2"
    query_sha256: str            # SHA256 of search query
    candidate_ids_hash: str      # Hash of sorted candidate chunk IDs
    ranked_scores_json: str      # Serialized list of (chunk_id, score)
    created_at: str
```

### 2.4 DocumentRelationship
Explicit cross-references extracted from authentic repository metadata (e.g. PR `Fixes #9689`, Release `(#9683)`).

```python
class DocumentRelationship(BaseModel):
    source_document_id: str      # e.g. PR ID
    target_document_id: str      # e.g. Issue ID
    relationship_type: str       # "fixes" | "references" | "included_in_release" | "implements"
    provenance_text: str         # The snippet asserting the relationship (e.g. "Fixes #9689")
    metadata: Dict[str, Any] = Field(default_factory=dict)
```

---

## 3. Investigation & Agent Runtime State

Typed LangGraph state tracking the complete investigation turn, including execution mode, provider failover, and RAM telemetry:

```python
class AgentState(TypedDict):
    # Configuration Dimensions
    execution_mode: str          # "mock" | "cloud"
    vector_store: str            # "memory/mock" | "qdrant_cloud"
    reranker_provider: str       # "none" | "hosted_provider"
    
    # Input & Classification
    original_question: str
    current_query: str
    question_type: str           # "lookup" | "semantic" | "multi_hop" | "unanswerable"
    required_evidence: List[str] # List of required evidence facets
    
    # Retrieval Loop
    retrieval_attempt: int       # Current attempt (1 <= attempt <= 3)
    max_retrieval_attempts: int  # 3
    retrieved_chunk_ids: List[str]
    retrieved_chunks: List[DocumentChunk]
    reranked_chunks: List[DocumentChunk]
    
    # Grading & Reformulation
    evidence_sufficient: bool
    missing_evidence_reasons: List[str]
    reformulated_queries: List[str]
    
    # Generation & Verification
    draft_answer: Optional[str]
    extracted_claims: List[ClaimItem]
    verification_results: List[ClaimVerificationResult]
    citations: List[CitationItem]
    limitations: List[str]
    
    # Hardware & Cloud Telemetry
    llm_provider: str            # "groq" | "gemini" | "huggingface" | "mock"
    llm_model: str               # "llama-3.3-70b-versatile" | "gemini-2.0-flash" | "mock"
    failover_occurred: bool      # True if secondary LLM was invoked
    embedding_model: str         # "BAAI/bge-small-en-v1.5" | "mock-embed"
    reranker_model: str          # "cross-encoder" | "none (rrf_fallback)" | "mock"
    peak_ram_rss_mb: float       # Peak working-set memory during request (psutil RSS)
    latency_breakdown_ms: Dict[str, float]
    token_usage: Dict[str, int]  # {"prompt_tokens": N, "completion_tokens": M, "total_tokens": T}
    estimated_cost_usd: float    # $0.000 for free tiers and mock mode
    final_status: str            # "answered" | "abstained" | "quota_exhausted" | "error"
```

### Claim & Citation Schemas
```python
class ClaimItem(BaseModel):
    claim_id: str                # e.g. "claim-1"
    text: str                    # Statement asserted in generated text
    cited_chunk_ids: List[str]   # Chunk IDs cited in support

class ClaimVerificationResult(BaseModel):
    claim_id: str
    status: str                  # "supported" | "contradicted" | "insufficient_evidence"
    verdict_reason: str
    supporting_chunk_ids: List[str]

class CitationItem(BaseModel):
    citation_id: int             # e.g. 1
    chunk_id: str                # "langchain-ai/langgraph:pull_request:9693:chunk:1"
    document_id: str             # "langchain-ai/langgraph:pull_request:9693"
    source_type: str             # "pull_request"
    title: str
    url: str                     # Canonical GitHub URL
```

---

## 4. API Request & Response Contracts

### Request: `POST /ask`
```json
{
  "repository": "langchain-ai/langgraph",
  "question": "Which issue reported the tool injection bug, and which PR resolved it?",
  "source_type_filter": ["issue", "pull_request"],
  "execution_mode": "cloud"
}
```

### Response: `POST /ask`
```json
{
  "status": "answered",
  "answer": "The tool injection bug was reported in issue #9689 [1] and resolved by pull request #9693 [2].",
  "citations": [
    {
      "citation_id": 1,
      "source_type": "issue",
      "title": "Bug: Injection argument resolution failure in ToolNode",
      "url": "https://github.com/langchain-ai/langgraph/issues/9689"
    },
    {
      "citation_id": 2,
      "source_type": "pull_request",
      "title": "fix(prebuilt): use the selected tool's injection metadata",
      "url": "https://github.com/langchain-ai/langgraph/pull/9693"
    }
  ],
  "limitations": [],
  "metadata": {
    "execution_mode": "cloud",
    "retrieval_attempts": 1,
    "verification_status": "passed",
    "cloud_provider": "groq",
    "llm_model": "llama-3.3-70b-versatile",
    "failover_occurred": false,
    "peak_ram_rss_mb": 184.2,
    "latency_ms": 782.4,
    "tokens": {
      "prompt_tokens": 820,
      "completion_tokens": 94,
      "total_tokens": 914
    },
    "estimated_cost_usd": 0.0
  }
}
```

---

## 5. Evaluation Benchmark Schemas

### EvaluationQuestion (Gold Set)
```python
class EvaluationQuestion(BaseModel):
    question_id: str             # "Q001"
    question: str
    question_type: str           # "lookup" | "semantic" | "multi_hop" | "unanswerable"
    answerable: bool
    gold_document_ids: List[str] # Valid source document IDs containing true answer
    reference_answer: str        # Manually annotated and verified reference text
    notes: Optional[str] = None
```

### ExperimentResult (Ablation Run Record)
```python
class ExperimentResult(BaseModel):
    experiment_id: str           # "EXP_E3_HYBRID_RRF"
    question_id: str             # "Q001"
    execution_mode: str          # "cloud" | "mock"
    configuration_name: str      # "hybrid_rrf_no_reranker"
    retrieved_chunk_ids: List[str]
    generated_answer: str
    
    # Rigorous Evaluation Metrics
    recall_at_1: float
    recall_at_5: float
    recall_at_10: float
    precision_at_5: float
    mrr: float
    ndcg_at_10: float
    
    citation_precision: float    # % of citations supporting claims
    citation_recall: float       # % of claims with valid citations
    answer_faithful: bool
    unsupported_claims_count: int
    abstained: bool
    correct_abstention: bool
    
    # Operational Telemetry
    retrieval_attempts: int
    llm_provider: str
    failover_occurred: bool
    latency_ms: float
    peak_ram_rss_mb: float       # Measured via psutil RSS
    total_tokens: int
    estimated_cost_usd: float
    created_at: str
```
