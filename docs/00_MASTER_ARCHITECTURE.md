# VERITASOPS: MASTER TECHNICAL ARCHITECTURE

## Evidence-Grounded Agentic RAG for Software Repository Investigation

**Document Type:** Master System Specification  
**Project Category:** AI Engineering | Agentic RAG | Information Retrieval | LLM Evaluation  
**Architecture Paradigm:** Hybrid Development Architecture (Cloud Inference + Lightweight Local CPU Runtime)  
**Version:** 1.3 (Production-Grade Hybrid Architecture & Realistic Free-Tier Governance)  
**Project Status:** Architecture and Specification Active  

---

# 1. HARDWARE CONSTRAINTS AND RESOURCE MANAGEMENT

## 1.1 Developer Hardware Profile
The physical workstation running local development, ingestion, and experimental evaluation has the following verified hardware specifications:
- **Processor**: Intel Core i5-1235U, 12th Generation (10 cores: 2 Performance cores, 8 Efficient cores, 12 threads).
- **Installed RAM**: 8.00 GB DDR4 (approximately 7.69 GB usable).
- **Graphics**: Intel UHD Graphics (integrated, 128 MB dedicated video memory, no discrete GPU/CUDA).
- **Storage**: 477 GB NVMe SSD (approximately 214 GB currently free).
- **Operating System**: 64-bit Windows 11.
- **Hardware Profile**: Resource-constrained ultrabook laptop (~4 years old).

## 1.2 Working-Set RAM Budget (1–2 GB Target)
- **Application RAM Target**: The 1.0 to 2.0 GB RAM target is defined strictly as **additional peak working-set memory (Resident Set Size / RSS)** consumed by VeritasOps application processes.
- **Baseline Exclusions**: Operating system processes, background services, IDE instances (e.g. VS Code), and browser tabs are explicitly excluded from this quota.
- **Measurement Strategy**:
  - `psutil`: Measures actual operating system process RSS in megabytes (`psutil.Process().memory_info().rss / 1024 / 1024`).
  - `tracemalloc`: Profiles Python heap allocation and detects memory leaks.
  - Measurement is integrated into ingestion, indexing, retrieval, and evaluation benchmark scripts.
- **Streaming & Data Structures**:
  - Ingestion, normalization, and chunking stream records line-by-line using Python generators (`yield`).
  - Loading complete repository datasets into RAM at once is strictly prohibited.
  - Pandas is permitted for small evaluation tables and reporting, but prohibited for bulk corpus ingestion.
- **No Heavy Background Daemons**: Docker, Docker Compose, Redis, local PostgreSQL, and local Qdrant server daemons are completely optional. The system executes natively in a standard Windows Python virtual environment (`.venv`).

---

# 2. ORTHOGONAL CONFIGURATION ARCHITECTURE

VeritasOps separates execution logic, hosting target, storage backend, and reranking strategy into distinct, orthogonal dimensions:

```
┌────────────────────────────────────────────────────────────────────────┐
│                   ORTHOGONAL CONFIGURATION MATRIX                      │
├────────────────────┬───────────────────────────────────────────────────┤
│ Dimension          │ Values & Operational Behavior                     │
├────────────────────┼───────────────────────────────────────────────────┤
│ EXECUTION_MODE     │ • mock: 0 API calls, deterministic local fixtures.│
│                    │ • cloud: Live remote API inference.               │
├────────────────────┼───────────────────────────────────────────────────┤
│ DEPLOYMENT_TARGET  │ • local: Native Windows .venv execution.          │
│                    │ • cloud: Hosted deployment (Hugging Face Spaces). │
├────────────────────┼───────────────────────────────────────────────────┤
│ VECTOR_STORE       │ • memory/mock: In-memory or local CPU file store. │
│                    │ • qdrant_cloud: Managed Qdrant Cloud cluster.     │
├────────────────────┼───────────────────────────────────────────────────┤
│ RERANKER_PROVIDER  │ • none: Pure Non-ML RRF fallback (Default).       │
│                    │ • hosted_provider: Cloud cross-encoder API.       │
└────────────────────┴───────────────────────────────────────────────────┘
```

## 2.1 Mode 1: Local Mock Mode (`EXECUTION_MODE=mock`)
- **Purpose**: Zero-cost, zero-API development and continuous integration on the 8 GB laptop.
- **Execution**:
  - `MockLLMProvider`: Generates deterministic structured answers, claims, and verification judgments.
  - `MockEmbeddingProvider`: Produces deterministic pseudo-vectors (or uses precomputed fixtures).
  - `MockRerankerProvider`: Ranks candidates by BM25/RRF scores.
  - `MockVectorStore`: In-memory dictionary vector search.
- **Safety**: Validates the complete LangGraph loop, prompt formatting, citation resolution, and abstention logic offline with zero external network access.

## 2.2 Mode 2: Cloud Inference Mode (`EXECUTION_MODE=cloud`)
- **Purpose**: Live research execution, actual evidence retrieval, and quantitative ablation benchmarking.
- **Execution**:
  - Cloud LLM (Groq `llama-3.3-70b-versatile` or Google Gemini `gemini-2.0-flash`).
  - Remote Embeddings (Hugging Face Serverless API `BAAI/bge-small-en-v1.5`).
  - Cloud Reranker (Hugging Face cross-encoder or Non-ML RRF fallback).
  - Qdrant Cloud Free Tier (or local CPU file fallback: `QdrantClient(path="data/indexes/qdrant")`).
- **Telemetry**: Measures real-world latency, token consumption, and retrieval accuracy.

---

# 3. INGESTION BUDGET & PERSISTENT CACHING

## 3.1 Ingestion Budget
The pipeline enforces strict configurable bounds in `config/settings.py` to prevent runaway API spend and memory spikes:
- `MAX_ISSUES`: 50
- `MAX_PULL_REQUESTS`: 100
- `MAX_COMMENTS_PER_ITEM`: 20
- `MAX_REVIEWS_PER_PR`: 10
- `MAX_DOCS`: 20
- `MAX_CHUNKS`: 1000
- `EMBEDDING_BATCH_SIZE`: 32
- `MAX_EMBEDDING_REQUESTS_PER_RUN`: 100

All ingestion is resumable; previously ingested items stored in `data/raw/*.jsonl` are skipped on subsequent runs.

## 3.2 Persistent SQLite Caching (`data/cache/veritas_cache.db`)
- **`embedding_cache`**: Keyed by `(model_id, text_sha256)`. Prevents duplicate embedding generation.
- **`llm_completion_cache`**: Keyed by `(model_id, prompt_version, prompt_sha256, temperature)`.
- **`reranker_cache`**: Keyed by `(model_id, query_sha256, candidate_ids_hash)`.
- **Model Incompatibility Rule**: The system **never reuses embeddings across incompatible embedding models**. If `EMBEDDING_MODEL` changes, a new vector collection and cache segment are created.

---

# 4. CLOUD PROVIDER GOVERNANCE & REALISTIC LIMITS

## 4.1 LLM Providers
1. **Groq Cloud API**:
   - `llama-3.1-8b-instant` was officially decommissioned on August 16, 2026.
   - Active default model: `llama-3.3-70b-versatile` or `llama-3.2-3b-preview` (verified in current Groq catalogue).
   - Rate limits are model-specific on Groq's free developer tier.
2. **Google Gemini API**:
   - Production Flash model: `gemini-2.0-flash` (or `gemini-2.0-flash-exp`).
   - Free tier: 15 RPM, 1M TPM, 1,500 RPD via Google AI Studio.
   - **Data Governance Notice**: In Google AI Studio's free tier, prompts and responses may be logged and reviewed by human reviewers to train Google models. Sensitive/proprietary data should not be submitted without considering these terms.
3. **Secondary Provider Failover**:
   - Configurable secondary fallback (`SECONDARY_LLM_PROVIDER=gemini`).
   - The orchestrator logs provider switch events and attaches provider attribution to all responses.
   - Outputs from different LLM providers are **never treated as experimentally identical** in ablation benchmarking.

## 4.2 Embedding Providers
- **Hugging Face Serverless Inference API** (`BAAI/bge-small-en-v1.5`, 384d):
  - Subject to community rate limits and free compute availability; cold starts can introduce initial latency.
  - Fallback: Google Gemini `text-embedding-004` (768d).
  - Collections cannot mix dimensions; model switches require re-indexing.

## 4.3 Qdrant Cloud Free Tier Inactivity Policy & Backup
- **Specifications**: 1 GB RAM, 0.5 vCPU, 4 GB disk, 1 node.
- **Inactivity Lifecycle**:
  - **Suspended after 1 week** of inactivity.
  - **Deleted after 4 weeks** of inactivity if not manually reactivated.
- **Backup & Re-indexing Procedure**: All normalized documents and chunk hashes are persisted locally in `data/processed/` and `data/cache/veritas_cache.db`. A complete collection can be rebuilt in $< 60$ seconds using pre-cached vectors via `python -m scripts.rebuild_index`.

## 4.4 Cross-Encoder Reranking
- Cohere trial keys and Hugging Face cross-encoders are subject to rate limiting and trial expirations.
- `RERANKER_PROVIDER=none` (Non-ML RRF fallback) is the recommended baseline default, ensuring 100% of standard queries use zero reranker API quota.

---

# 5. END-TO-END PIPELINES

```
[ OFFLINE INGESTION & INDEXING PIPELINE ]
GitHub Repository (langchain-ai/langgraph)
       │
       ▼
GitHub REST API (Issues, PRs, Commits, Releases, Docs)
       │
       ▼
Raw JSONL Storage (data/raw/) ──► Streaming Ingestion (<100 MB RAM)
       │
       ▼
Pydantic Validation & Normalization (SourceDocument) ──► Line-by-Line Generator
       │
       ▼
Deterministic Deduplication (Composite IDs: repo:type:id)
       │
       ▼
Source-Aware Chunking (DocumentChunk) ──► Batching (32-64 chunks)
       │
       ├─────────────────────────────────────────┐
       ▼                                         ▼
Cloud Embedding Generation                Lexical BM25 Indexing
(Hugging Face Serverless / Mock)          (Local rank-bm25 on CPU)
       │                                         │
       ▼                                         │
Persistent SQLite Cache (data/cache/)            │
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
Persistent Cache Check (SQLite: Instant match if exact prompt exists)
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
Cloud Cross-Encoder Reranking (or Non-ML RRF Fallback if disabled)
       │
       ▼
Evidence Assembly & Budgeting (Configurable context window)
       │
       ▼
LangGraph Agentic Loop (Max 3 Attempts)
       │
       ├── Evidence Grader (Cloud LLM / Mock)
       │     ├── [Insufficient & Attempts < 3] ──► Query Reformulation ──► Targeted Re-retrieval
       │     └── [Insufficient & Attempts >= 3] ──► Explicit Abstention Response
       │
       └── [Sufficient] ──► Grounded Answer Generation (Cloud LLM / Mock with Strict Inline Citations)
                                  │
                                  ▼
                           Claim-Level Verification (Cloud LLM / Mock)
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

# 6. RESEARCH EVALUATION & ABLATION MATRIX

## 6.1 Evaluation Benchmark Metrics
- **Retrieval**: Recall@1, Recall@5, Recall@10, Precision@5, MRR, nDCG@10.
- **Citations**: Citation Precision (% of citations supporting claims), Citation Recall (% of claims supported by valid citations).
- **Generation**: Faithfulness, Unsupported Claim Rate.
- **Agent**: Abstention Precision, Abstention Recall.
- **Operations**: Peak RAM (psutil RSS MB), Average RAM (MB), Latency (ms), Token Usage, Estimated Cost ($).
- **Control Experiment**: **No-Retrieval Baseline** (LLM queried directly without evidence to quantify pretraining hallucination vs. grounded retrieval).

## 6.2 Ablation Study Configurations

| Experiment | Configuration | Description |
| :--- | :--- | :--- |
| **E1** | Dense Only | Cloud query embedding + Qdrant dense vector search |
| **E2** | BM25 Only | CPU lexical search via `rank-bm25` |
| **E3** | Hybrid (RRF) | Dense + BM25 combined via Reciprocal Rank Fusion |
| **E4** | Hybrid + Reranker | RRF candidates reranked via cloud cross-encoder (or non-ML RRF fallback) |
| **E5** | Hybrid + Reranker + Corrective | LangGraph bounded retry loop with query reformulation |
| **E6** | Full System | Previous configuration + Claim-level verification & citation validation |
| **Control** | No-Retrieval Baseline | Cloud LLM queried directly without evidence |
