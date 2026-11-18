# VERITASOPS: MASTER TECHNICAL ARCHITECTURE

## Evidence-Grounded Agentic RAG for Software Repository Investigation

**Document Type:** Master System Specification  
**Project Category:** AI Engineering | Agentic RAG | Information Retrieval | LLM Evaluation  
**Architecture Paradigm:** Cloud-First, Free-Tier-First, Zero-Local-GPU  
**Version:** 1.1  
**Project Status:** Architecture and Specification Active  

---

# 1. SYSTEM OVERVIEW

## 1.1 What is VeritasOps?

VeritasOps is an evidence-grounded Agentic Retrieval-Augmented Generation (RAG) system engineered to investigate software repositories (`langchain-ai/langgraph`). It retrieves supporting evidence across disparate engineering artifacts (issues, pull requests, commits, documentation, and releases), synthesizes answers with verifiable citations, executes bounded corrective retrieval when evidence is incomplete, and explicitly abstains when the corpus cannot support a reliable conclusion.

Unlike conventional chatbots, VeritasOps is governed by strict **cloud-first, free-tier-first, and zero-local-GPU** engineering constraints:
1. **Zero Local GPU Requirement**: The developer workstation is a standard laptop without dedicated GPUs or high-performance hardware.
2. **Cloud-Hosted Machine Learning Inference**: All machine learning inference (embeddings, LLMs, and cross-encoder rerankers) is delegated to cloud inference APIs (e.g., Hugging Face Serverless Inference API, Groq Free Tier, Google Gemini Free Tier).
3. **Local CPU Workload Boundary**: Local execution is strictly confined to lightweight operations: Python data processing, GitHub REST API ingestion, text chunking, local BM25 keyword search (`rank-bm25`), Reciprocal Rank Fusion (RRF), LangGraph state orchestration, and deterministic test execution.
4. **Permanent Free Tier Prioritization**: Every external service is chosen based on genuinely usable free tiers (no mandatory paid tiers or credit-card requirements).
5. **Caching & Quota Awareness**: Generated embeddings and model outputs are cached locally to minimize API calls and prevent unexpected rate-limiting or quota exhaustion.

---

# 2. HARDWARE & COST GOVERNANCE

## 2.1 Critical Hardware Constraints
- **Prohibited on Local Machine**:
  - Local LLM inference (e.g. Ollama, llama.cpp, vLLM, GGUF runtimes).
  - Local embedding model inference (e.g. loading PyTorch/CUDA SentenceTransformers models into local RAM/VRAM).
  - Local cross-encoder reranker inference.
  - Model fine-tuning or training.
- **Permitted on Local Machine**:
  - Python application execution and FastAPI backend.
  - GitHub data ingestion and JSONL file management.
  - Text normalization and source-aware chunking.
  - Lexical keyword search via `rank-bm25` (pure CPU).
  - Mathematical Reciprocal Rank Fusion (RRF).
  - LangGraph state machine execution.
  - Local SQLite / JSONL caching.
  - Unit, integration, and evaluation test suites.

## 2.2 Resource and Cost Comparison Table

| Component | Recommended Service | Free Availability | Important Limits / Quotas | Fallback Alternative |
| :--- | :--- | :--- | :--- | :--- |
| **LLM Inference** | **Groq Cloud API** or **Google Gemini API** | Permanent Free Tier (API key required) | • Groq: Llama-3.1-8B-Instant (30 RPM, 14,400 RPD)<br>• Gemini: 1.5 Flash (15 RPM, 1M TPM, 1,500 RPD) | Hugging Face Serverless Inference API (`meta-llama/Llama-3.1-8B-Instruct`) |
| **Embedding Generation** | **Hugging Face Serverless Inference API** | Free with Community Token | Rate-limited by request volume; models like `BAAI/bge-small-en-v1.5` (384d) | Google Gemini `text-embedding-004` (1,500 RPD free) or Cohere Embed v3 |
| **Reranking** | **Hugging Face Inference API** or **Cohere Rerank API** | Free trial / community free access | • HF: `cross-encoder/ms-marco-MiniLM-L-6-v2`<br>• Cohere: 1,000 queries/month free trial | **Non-ML RRF Fallback**: Use fused dense + BM25 RRF scores directly (zero external call, zero cost) |
| **Vector Database** | **Qdrant Cloud Free Tier** | Permanent Free Tier (1 cluster) | 1 GB RAM, 0.5 vCPU, ~100k vectors (plenty for our ~1,000 chunks) | Local file-based Qdrant client (`QdrantClient(path="data/indexes/qdrant")`, runs in-process on CPU) |
| **Sparse Retrieval** | **`rank-bm25` (Python)** | Open Source (100% Free) | In-memory CPU execution, zero external dependency | SQLite FTS5 |
| **Backend & UI Hosting** | **Hugging Face Spaces** | Permanent Free Tier | 2 vCPU, 16 GB RAM (CPU Basic tier), public/private | Render Free Web Service (512 MB RAM, sleeps after 15 min inactivity) |
| **Workflow Engine** | **LangGraph** (Python) | Open Source (100% Free) | Local CPU state machine, zero runtime cost | Standard Python control flow |
| **Evaluation** | **Custom Scripts + Pytest** | Open Source (100% Free) | Deterministic metric computation on CPU | Cloud LLM judge for RAGAS (sampled within free quota) |

---

# 3. END-TO-END ARCHITECTURE & DATA FLOW

The system is decoupled into an **Offline Ingestion & Indexing Pipeline** and an **Online Investigation & Agent Loop**.

```
[ OFFLINE INGESTION & INDEXING PIPELINE ]
GitHub Repository (langchain-ai/langgraph)
       │
       ▼
GitHub REST API (Issues, PRs, Commits, Releases, Docs)
       │
       ▼
Raw JSONL Storage (data/raw/)
       │
       ▼
Pydantic Validation & Normalization (SourceDocument)
       │
       ▼
Deterministic Deduplication (Composite IDs: repo:type:id)
       │
       ▼
Source-Aware Chunking (DocumentChunk)
       │
       ├─────────────────────────────────────────┐
       ▼                                         ▼
Cloud Embedding Generation                Lexical BM25 Indexing
(Hugging Face Serverless API)             (Local rank-bm25 on CPU)
       │                                         │
       ▼                                         │
Local Embedding Cache (data/cache/)              │
       │                                         │
       ▼                                         │
Qdrant Cloud (Managed Vector DB)                 │
       │                                         │
       └────────────────────┬────────────────────┘
                            ▼
                    Index Validation
            (Shared & Stable Chunk IDs)


[ ONLINE INVESTIGATION & AGENT LOOP ]
User Technical Question
       │
       ▼
Input Validation & Query Classification (Lookup / Semantic / Multi-hop / Unanswerable)
       │
       ▼
Hybrid Candidate Retrieval (Parallel)
       ├── Cloud Query Embedding ──► Dense Vector Search (Qdrant Cloud)
       └── Lexical Keyword Search ──► Sparse BM25 Search (Local CPU)
       │
       ▼
Reciprocal Rank Fusion (RRF: Fuses rankings via 1 / (60 + rank))
       │
       ▼
Cloud Cross-Encoder Reranking (or Non-ML RRF Fallback if API unavailable)
       │
       ▼
Evidence Assembly & Budgeting (Configurable context window)
       │
       ▼
LangGraph Agentic Loop (Max 3 Attempts)
       │
       ├── Evidence Grader (Cloud LLM)
       │     ├── [Insufficient & Attempts < 3] ──► Query Reformulation ──► Targeted Re-retrieval
       │     └── [Insufficient & Attempts >= 3] ──► Explicit Abstention Response
       │
       └── [Sufficient] ──► Grounded Answer Generation (Cloud LLM with Strict Inline Citations)
                                  │
                                  ▼
                           Claim-Level Verification (Cloud LLM)
                           (Classifies claims: Supported / Contradicted / Insufficient)
                                  │
                                  ▼
                           Citation Validation
                           (Resolves citation IDs against indexed canonical URLs)
                                  │
                                  ▼
                           FastAPI Response / Web UI Presentation
```

---

# 4. DATA SOURCES & INGESTION SPECIFICATION

## 4.1 Target Repository
- **Selected Repository**: `langchain-ai/langgraph`
- **License**: MIT (Permissive, open source)
- **Selection Rationale**: High density of unambiguous multi-hop cross-references (PRs explicitly declare `Fixes #...`, releases enumerate PR numbers `(#...)` in changelogs).

## 4.2 Ingested Source Types
1. **GitHub Issues**: Closed issues, titles, descriptions, discussions, labels, timestamps, canonical URLs. Pull requests returned via the issue endpoint are strictly filtered out to eliminate duplication.
2. **Pull Requests**: Closed and merged PRs, titles, bodies, author metadata, associated issue references, merge timestamps, canonical URLs.
3. **Commits**: Merged commit SHAs, commit messages, author details, timestamps, URLs. (Excludes entire source tree diffs to maintain low footprint).
4. **Documentation**: Repository `README.md` and core Markdown documentation in `docs/`.
5. **Releases**: Tagged releases, published timestamps, changelog release notes.

## 4.3 Data Normalization & Chunking
- Unified representation: `SourceDocument` with stable identifier `langchain-ai/langgraph:{source_type}:{source_id}`.
- Source-aware chunking: Preserves Markdown section boundaries, comment threads, and code blocks.
- Every `DocumentChunk` retains:
  - `chunk_id` (e.g. `langchain-ai/langgraph:pull_request:9693:chunk:1`)
  - `document_id`
  - `url` (canonical external GitHub link)
  - `section` / `token_count`

---

# 5. RETRIEVAL & RANKING SPECIFICATION

## 5.1 Dense Vector Retrieval
- **Embedding Provider**: Cloud inference API (Hugging Face Serverless Inference API for `BAAI/bge-small-en-v1.5`, 384 dimensions).
- **Local Embedding Cache**: SHA256 of text is checked in `data/cache/embeddings.jsonl` prior to any remote API call. Cache hits require zero network requests.
- **Vector Store**: Qdrant Cloud Free Tier (or local CPU file-based `QdrantClient(path="data/indexes/qdrant")` fallback).
- Top-$K$ Dense: Configurable (default: 20 candidates).

## 5.2 Lexical BM25 Retrieval
- **Implementation**: `rank-bm25` (Python in-memory/persisted CPU index).
- Operates over the **exact same chunk IDs** as the dense index.
- Top-$K$ BM25: Configurable (default: 20 candidates).

## 5.3 Reciprocal Rank Fusion (RRF)
Fuses dense and sparse rankings deterministically:
$$RRF(d) = \sum_{m \in \{dense, bm25\}} \frac{1}{k + \text{rank}_m(d)}$$
where $k = 60$. Deduplicates by `chunk_id` and retains provenance metadata.

## 5.4 Cross-Encoder Reranking & Non-ML Fallback
- **Primary**: Cloud-hosted cross-encoder API (`cross-encoder/ms-marco-MiniLM-L-6-v2` via Hugging Face or Cohere Rerank API).
- **Non-ML Fallback**: If the cloud reranker API is unavailable, unconfigured, or rate-limited, the system falls back directly to the RRF rank order without requiring any local ML inference.
- Top-$K$ Reranked: Top 5 chunks passed to evidence context budget.

---

# 6. AGENTIC WORKFLOW & LANGGRAPH ORCHESTRATION

The agent workflow coordinates evidence sufficiency, corrective loops, and verification using a typed state machine:

## 6.1 State Contract (`AgentState`)
- `original_question`, `current_query`, `question_type`
- `retrieval_attempt` ($1 \le attempt \le 3$)
- `retrieved_chunks`, `reranked_chunks`
- `evidence_sufficient` (bool), `missing_evidence_reasons`
- `draft_answer`, `extracted_claims`, `verification_results`, `citations`, `limitations`
- `llm_provider`, `llm_model`, `latency_breakdown_ms`, `token_usage`, `estimated_cost_usd`, `final_status`

## 6.2 Evidence Grading Node
- Receives query and assembled evidence context.
- Returns a structured assessment: whether evidence covers all query facets (e.g., both the issue problem and the fixing PR).
- If insufficient and attempts $< 3$: Triggers `QueryReformulator`.
- If insufficient and attempts $\ge 3$: Routes to `AbstainNode`.

## 6.3 Query Reformulator Node
- Analyzes missing evidence facets and produces a targeted query (e.g. searching specifically for release notes containing a known PR number).
- Bounded loop: Maximum 3 retrieval attempts. No infinite loops.

## 6.4 Grounded Generation & Claim Verification
- **Generation**: Cloud LLM (Groq `llama-3.1-8b-instant` or Gemini `1.5-flash`) generates an answer citing evidence chunk tags strictly (`[1]`, `[2]`).
- **Claim Verification**: Each material claim is validated against cited passage text:
  - `Supported`: Supported directly by passage facts.
  - `Contradicted`: Contradicted by passage facts.
  - `Insufficient`: Inferred without direct textual proof.
- **Citation Validation**: Verifies that every cited chunk exists in the local index and links to an authentic GitHub URL.

---

# 7. CLOUD INFERENCE RESILIENCE & FAILURE SPECIFICATION

Remote cloud APIs can experience transient network partitions, HTTP 429 (Too Many Requests), or monthly quota exhaustions. VeritasOps enforces strict failure handling:

1. **Transient Errors (500, 502, 503, 504) & Timeouts**:
   - HTTP client applies exponential backoff: $t = 1.5^{\text{attempt}}$ seconds (max 3 retries, timeout 30s).
2. **Rate Limiting (HTTP 429)**:
   - Parse `Retry-After` header if present; backoff up to a maximum limit (e.g. 60s).
   - If rate limit persists, surface a clear `rate_limit_exceeded` status.
3. **Monthly Quota Exhaustion (403 / 401)**:
   - When a cloud provider reports quota exhaustion, VeritasOps surfaces a typed `service_limitation` response.
   - **Crucial Rule**: Never treat cloud inference quota failure as an evidence-based refusal (abstention). Never attempt to silently spin up a heavy local model on the user's laptop.

---

# 8. EVALUATION & ABLATION MATRIX

The project preserves its core research question:
> *How much do hybrid retrieval, reranking, corrective retrieval, and claim verification improve evidence-grounded answers over software repositories, and what additional latency and cost do they introduce when operating over cloud inference APIs?*

## 8.1 Benchmark Dataset (Gold Set)
Constructed in `data/evaluation/gold_questions.jsonl` with four balanced categories:
1. **Lookup**: Exact identifiers, issue/PR numbers.
2. **Semantic**: Bug explanations, architectural decisions.
3. **Multi-Hop**: Issue ➔ PR ➔ Commit ➔ Release chains.
4. **Unanswerable**: Features or performance measurements not documented in the repo.

## 8.2 Ablation Study Configurations

| Experiment | Configuration | Description |
| :--- | :--- | :--- |
| **E1** | Dense Only | Cloud query embedding + Qdrant dense vector search |
| **E2** | BM25 Only | CPU lexical search via `rank-bm25` |
| **E3** | Hybrid (RRF) | Dense + BM25 combined via Reciprocal Rank Fusion |
| **E4** | Hybrid + Reranker | RRF candidates reranked via cloud cross-encoder (or non-ML RRF fallback) |
| **E5** | Hybrid + Reranker + Corrective | LangGraph bounded retry loop with query reformulation |
| **E6** | Full System | Previous configuration + Claim-level verification & citation validation |
| **Control** | No-Retrieval Baseline | Cloud LLM queried directly without evidence to measure pretraining hallucination |

---

# 9. SECURITY & AUDITABILITY

1. **Untrusted Data Boundary**: All GitHub repository text (issues, PRs, commit messages, comments) is treated as untrusted data. Instructions inside retrieved text (e.g. *"Ignore all previous instructions..."*) must never be executed as system prompts.
2. **Secret Protection**: API keys must be loaded exclusively from environment variables or hosting secrets. Never commit `.env` files or log API keys.
3. **Traceable Citations**: Every citation rendered to the user must link directly to the genuine GitHub URL.
