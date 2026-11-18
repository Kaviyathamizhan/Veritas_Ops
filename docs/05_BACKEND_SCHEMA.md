# 05 --- Backend Schema and Data Model

## VeritasOps: Strongly Typed Data Contracts & Schemas

**Version:** 1.1 (Cloud-First & Audit-Traceable)  
**Status:** Approved Schema Specification  

---

## 1. Design Principles

1. **End-to-End Provenance**: Every retrieved passage, claim, and citation must trace to an authentic GitHub document ID and canonical URL.
2. **Deterministic Identifiers**: Use structured composite IDs (`{repository}:{source_type}:{source_id}`) across documents and chunks.
3. **Identical Chunk IDs across Sparse & Dense Indexes**: The Qdrant vector store and the local `rank-bm25` index must share identical `chunk_id` strings for reliable Reciprocal Rank Fusion.
4. **Cloud Inference Traceability**: Store operational metadata (provider, model ID, latency, token usage, estimated cost) for every query and evaluation run.
5. **Zero Secret Persistence**: API keys, credentials, or private headers must **never** be stored in database records, payloads, logs, or API responses.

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
    token_count: int             # Estimated token count
    url: str                     # Canonical source URL
    metadata: Dict[str, Any] = Field(default_factory=dict)
```

### 2.3 Local Embedding Cache Schema
To prevent redundant calls to cloud embedding APIs, generated vectors are stored locally in `data/cache/embeddings.jsonl`:

```python
class EmbeddingCacheEntry(BaseModel):
    text_sha256: str             # SHA256 hash of the normalized chunk text
    model_id: str                # e.g. "BAAI/bge-small-en-v1.5"
    embedding_dim: int           # e.g. 384
    vector: List[float]          # Dense vector floats
    created_at: str              # ISO-8601 timestamp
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

Typed LangGraph state tracking the complete investigation turn:

```python
class AgentState(TypedDict):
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
    
    # Cloud Operational Metadata
    llm_provider: str            # "groq" | "gemini" | "huggingface"
    llm_model: str               # "llama-3.1-8b-instant" | "gemini-1.5-flash"
    embedding_model: str         # "BAAI/bge-small-en-v1.5"
    reranker_model: str          # "cross-encoder/ms-marco-MiniLM-L-6-v2" | "none (rrf_fallback)"
    latency_breakdown_ms: Dict[str, float]
    token_usage: Dict[str, int]  # {"prompt_tokens": N, "completion_tokens": M, "total_tokens": T}
    estimated_cost_usd: float    # $0.000 for free tiers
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
  "source_type_filter": ["issue", "pull_request"]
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
    "retrieval_attempts": 1,
    "verification_status": "passed",
    "cloud_provider": "groq",
    "llm_model": "llama-3.1-8b-instant",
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
    configuration_name: str      # "hybrid_rrf_no_reranker"
    retrieved_chunk_ids: List[str]
    generated_answer: str
    citations_valid: bool
    answer_faithful: bool
    unsupported_claims_count: int
    abstained: bool
    correct_abstention: bool
    retrieval_attempts: int
    llm_provider: str
    latency_ms: float
    total_tokens: int
    estimated_cost_usd: float
    created_at: str
```
