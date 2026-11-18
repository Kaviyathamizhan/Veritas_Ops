# VERITASOPS: MASTER TECHNICAL ARCHITECTURE

## Evidence-Grounded Agentic RAG for Software Repository Investigation

**Document Type:** Master System Specification  
**Project Category:** AI Engineering | Agentic RAG | Information Retrieval | LLM Evaluation  
**Architecture Paradigm:** Hybrid Development Architecture (Cloud ML Inference + Lightweight Local CPU Runtime)  
**Version:** 1.2  
**Project Status:** Architecture and Specification Active  

---

# 1. HARDWARE CONSTRAINTS AND RESOURCE MANAGEMENT

## 1.1 Developer Hardware Profile
The physical machine executing local development and experimental benchmarking has the following verified hardware specifications:
- **Processor**: Intel Core i5-1235U, 12th Generation (10 cores: 2 Performance cores, 8 Efficient cores, 12 threads).
- **Installed RAM**: 8.00 GB DDR4 (approximately 7.69 GB usable).
- **Graphics**: Intel UHD Graphics (integrated, 128 MB dedicated video memory, no discrete GPU/CUDA).
- **Storage**: 477 GB NVMe SSD (approximately 214 GB currently free).
- **Operating System**: 64-bit Windows 11.
- **Hardware Profile**: Resource-constrained ultrabook laptop (~4 years old).

## 1.2 Architectural Implications & RAM Ceiling
1. **Zero Local GPU/CUDA Dependency**: Under no circumstances will PyTorch, CUDA, local LLMs (Ollama, llama.cpp, vLLM), or local cross-encoder models be loaded into workstation memory.
2. **Local Application RAM Budget**: With Windows 11 and essential background tasks consuming ~4.5–5.0 GB, the VeritasOps local runtime must operate with a maximum memory footprint of **1.0 to 2.0 GB of additional RAM**.
3. **No Heavy Background Daemons**: Docker, Docker Compose, local Qdrant server daemons, Redis, and local PostgreSQL are strictly optional. The system runs natively inside a standard Python 3.13 virtual environment (`.venv`) on Windows.

## 1.3 Memory-Conscious Software Practices
- **Streaming JSONL Processing**: Records are read and written line-by-line using Python generators (`yield`) rather than loading full datasets into memory.
- **Batching with Explicit Cleanups**: Chunking and embedding routines process records in configurable batches (32–64 items) and invoke `gc.collect()` after intensive phases.
- **Lightweight Data Structures**: Avoid large dataframes (no pandas/polars) in favor of lightweight Python dataclasses, standard dictionaries, and Pydantic v2 schemas.
- **Persistent Embedding Caching**: Local file-based cache (`data/cache/embeddings.jsonl`) stores text SHA256 hashes mapped to vectors, preventing redundant cloud API calls and duplicate processing.
- **Memory Profiling**: Integration of `tracemalloc` and `psutil` in evaluation scripts to measure peak and average resident set size (RSS).

---

# 2. HYBRID ARCHITECTURE & EXECUTION MODES

VeritasOps does not force a binary choice between pure local or pure cloud execution. Instead, it implements a **Hybrid Development Architecture** supporting three runtime modes configured via `EXECUTION_MODE`:

```
┌────────────────────────────────────────────────────────────────────────┐
│                      VERITASOPS HYBRID ARCHITECTURE                    │
├────────────────────────────────────┬───────────────────────────────────┤
│    LOCAL EXECUTION (8 GB LAPTOP)   │   CLOUD EXECUTION (MANAGED APIS)  │
│    Lightweight CPU Workloads       │   Heavy ML / Storage Workloads    │
├────────────────────────────────────┼───────────────────────────────────┤
│ • GitHub Ingestion & Pagination    │ • Cloud LLM Generation (Groq/Gem) │
│ • Streaming Normalization & Chunks │ • Remote Embedding (HF Serverless)│
│ • Sparse BM25 Search (rank-bm25)   │ • Cloud Cross-Encoder Reranking   │
│ • Reciprocal Rank Fusion (Math)    │ • Qdrant Cloud Free Tier          │
│ • LangGraph State Machine Loop     │ • Public Hosting (HF Spaces /     │
│ • Local Embedding Cache (JSONL)    │   Render Free Tier)               │
│ • Unit Tests & Mock Mode Execution │                                   │
└────────────────────────────────────┴───────────────────────────────────┘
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
  - Cloud LLM (Groq `llama-3.1-8b-instant` or Google Gemini `1.5-flash`).
  - Remote Embeddings (Hugging Face Serverless API `BAAI/bge-small-en-v1.5`).
  - Cloud Reranker (Hugging Face cross-encoder or Non-ML RRF fallback).
  - Qdrant Cloud Free Tier (or local CPU file fallback: `QdrantClient(path="data/indexes/qdrant")`).
- **Telemetry**: Measures real-world latency, token consumption, and retrieval accuracy.

## 2.3 Mode 3: Cloud Deployment Mode (`EXECUTION_MODE=deployment`)
- **Purpose**: Public showcase on free cloud hosting.
- **Execution**:
  - Hosted on **Hugging Face Spaces (CPU Basic: 2 vCPU, 16 GB RAM)** or Render Free Tier.
  - Secure injection of cloud API keys.
  - Graceful reporting of service limitations and quota exhaustions.

---

# 3. COMPONENT EXECUTION MATRIX

| Architecture Component | Runtime Location | Primary Technology | Hardware / Memory Footprint |
| :--- | :--- | :--- | :--- |
| **Ingestion Client** | Local CPU | Python, `httpx` | < 100 MB RAM (streaming) |
| **Data Normalization** | Local CPU | Pydantic v2 | < 150 MB RAM (line-by-line) |
| **Document Chunking** | Local CPU | Custom Python | < 150 MB RAM (batching) |
| **Sparse Indexing & Search** | Local CPU | `rank-bm25` | ~150–250 MB RAM for 1,000 chunks |
| **Rank Fusion** | Local CPU | Custom Python (RRF) | < 50 MB RAM |
| **Orchestration** | Local CPU | `langgraph` | < 100 MB RAM |
| **Embedding Generation** | **Cloud API / Mock** | HF Serverless / Mock | 0 MB Local GPU, < 50 MB HTTP buffer |
| **Dense Vector Database** | **Cloud Hosted / Mock**| Qdrant Cloud Free Tier | 0 MB Local RAM (Cloud managed) |
| **Cross-Encoder Reranker** | **Cloud API / Local Fallback** | HF Inference API / Pure RRF | 0 MB Local GPU (Remote call or math) |
| **LLM Reasoning & Generation**| **Cloud API / Mock** | Groq / Gemini / Mock | 0 MB Local GPU, < 50 MB HTTP buffer |
| **API Backend** | Local / Cloud Host | FastAPI, Uvicorn | < 150 MB RAM |
| **Web Interface** | Local / Cloud Host | Streamlit | < 250 MB RAM |

---

# 4. RESOURCE AND COST COMPARISON TABLE

| Component | Recommended Service | Free Availability | Important Limits / Quotas | Fallback Alternative |
| :--- | :--- | :--- | :--- | :--- |
| **LLM Inference** | **Groq Cloud API** or **Google Gemini API** | Permanent Free Tier (API key required) | • Groq: Llama-3.1-8B-Instant (30 RPM, 14,400 RPD)<br>• Gemini: 1.5 Flash (15 RPM, 1M TPM, 1,500 RPD) | Hugging Face Serverless Inference API (`meta-llama/Llama-3.1-8B-Instruct`) |
| **Embedding Generation** | **Hugging Face Serverless Inference API** | Free with Community Token | Rate-limited by request volume; models like `BAAI/bge-small-en-v1.5` (384d) | Google Gemini `text-embedding-004` (1,500 RPD free) or Cohere Embed v3 |
| **Reranking** | **Hugging Face Inference API** or **Cohere Rerank API** | Free trial / community free access | • HF: `cross-encoder/ms-marco-MiniLM-L-6-v2`<br>• Cohere: 1,000 queries/month free trial | **Non-ML RRF Fallback**: Use fused dense + BM25 RRF scores directly (zero external call, zero cost) |
| **Vector Database** | **Qdrant Cloud Free Tier** | Permanent Free Tier (1 cluster) | 1 GB RAM, 0.5 vCPU, ~100k vectors (sufficient for our ~1,000 chunks) | Local file-based Qdrant client (`QdrantClient(path="data/indexes/qdrant")`, runs in-process on CPU) |
| **Sparse Retrieval** | **`rank-bm25` (Python)** | Open Source (100% Free) | In-memory CPU execution, zero external dependency | SQLite FTS5 |
| **Backend & UI Hosting** | **Hugging Face Spaces** | Permanent Free Tier | 2 vCPU, 16 GB RAM (CPU Basic tier), public/private | Render Free Web Service (512 MB RAM, sleeps after 15 min inactivity) |
| **Workflow Engine** | **LangGraph** (Python) | Open Source (100% Free) | Local CPU state machine, zero runtime cost | Standard Python control flow |
| **Evaluation** | **Custom Scripts + Pytest** | Open Source (100% Free) | Deterministic metric computation on CPU | Cloud LLM judge for RAGAS (sampled within free quota) |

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

# 6. PROVIDER ABSTRACTION & RESILIENCE

All external machine learning services implement swappable Python protocols:
- `LLMProvider`: Implementations for `GroqProvider`, `GeminiProvider`, `HuggingFaceLLMProvider`, and `MockLLMProvider`.
- `EmbeddingProvider`: Implementations for `HuggingFaceEmbeddingProvider`, `GeminiEmbeddingProvider`, and `MockEmbeddingProvider`.
- `RerankerProvider`: Implementations for `CloudCrossEncoderProvider`, `RRFFallbackReranker`, and `MockRerankerProvider`.

Failure resilience:
- HTTP client applies exponential backoff for transient errors ($1.5^{\text{attempt}}$ seconds, max 3 retries).
- Rate limits (429) respect `Retry-After` headers up to 60s.
- Quota exhaustion returns a typed `service_limitation` response without crashing or triggering local model downloads.

---

# 7. PERFORMANCE AND RESOURCE PROFILING

Evaluation scripts record:
1. **Peak RAM (MB)**: Measured via `psutil` and `tracemalloc`.
2. **Average RAM (MB)**: Steady-state memory footprint during active queries.
3. **Ingestion & Indexing Durations (s)**: Wall-clock processing times.
4. **Latencies (ms)**: Embedding, Dense retrieval, BM25 retrieval, Reranking, Generation, and Total turn.
5. **Token Usage & API Cost**: Exact prompt/completion tokens and estimated USD cost.

---

# 8. SECURITY & CITATION INTEGRITY

1. **Untrusted Data Boundary**: All GitHub repository text is treated as data, never as system instructions.
2. **Zero Secret Persistence**: API keys are injected via environment variables or hosting secrets; never committed or logged.
3. **Traceable Citations**: Every citation rendered to the user links to an authentic GitHub URL.
