# 02 --- Technical Requirements Document (TRD)

## VeritasOps: Hybrid Development Architecture Specification

**Version:** 1.2 (Hybrid Architecture & 8 GB RAM Optimization)  
**Status:** Approved Technical Architecture  

---

## 1. Hardware Constraints and Resource Management

### 1.1 Target Hardware Specification
The development and evaluation machine has the following verified hardware specifications:
- **CPU**: Intel Core i5-1235U, 12th Gen (10 cores: 2 P-cores up to 4.40 GHz, 8 E-cores up to 3.30 GHz, 12 threads).
- **Installed RAM**: 8.00 GB DDR4 (7.69 GB usable).
- **GPU**: Intel UHD Graphics (integrated, 128 MB dedicated video RAM, shared system memory, no CUDA cores).
- **Storage**: 477 GB NVMe SSD (214 GB currently free).
- **Operating System**: Windows 11 64-bit.
- **Form Factor / Age**: Standard ultrabook laptop (~4 years old).

### 1.2 Architectural Implications & RAM Budget
- **Zero Local GPU/CUDA**: Under no circumstances will PyTorch, CUDA, local LLMs (Ollama, llama.cpp, vLLM), or local cross-encoder models be loaded into workstation memory.
- **Local Application RAM Budget**: With Windows 11 and background processes consuming ~4.5–5.0 GB, the VeritasOps local runtime must operate with a maximum memory footprint of **1.0 to 2.0 GB of additional RAM**.
- **No Mandatory Container Daemon**: Docker is completely optional. The system must run natively inside a standard Python 3.13 virtual environment (`.venv`) on Windows without requiring Docker Desktop, WSL2 background daemons, or local server containers (no local Postgres, no local Redis, no local Qdrant container).

### 1.3 Memory-Conscious Software Practices
To guarantee adherence to the 1–2 GB RAM target:
1. **Streaming JSONL Processing**: Records are read and written line-by-line using Python generator functions (`yield`) rather than loading full arrays into memory (`json.load()` on multi-megabyte files is prohibited).
2. **Batching with Explicit Cleanups**: Chunking and embedding routines process records in configurable batches (e.g., 32–64 items) and invoke `gc.collect()` after intensive processing phases.
3. **No Heavy Dataframe Libraries**: Pandas and Polars are excluded from the core pipeline in favor of lightweight Python dataclasses, standard dictionaries, and Pydantic schemas.
4. **Persistent Embedding Caching**: Local file-based cache (`data/cache/embeddings.jsonl`) stores text SHA256 hashes mapped to vectors, preventing redundant memory-heavy encoding steps.
5. **Memory Profiling**: Integration of `tracemalloc` and `psutil` in evaluation scripts to measure peak and average resident set size (RSS) during ingestion, indexing, and retrieval.

---

## 2. Hybrid Development Architecture

VeritasOps combines lightweight local execution with managed cloud services across three distinct modes:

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

---

## 3. Development Execution Modes

The application supports three runtime modes configured via the `EXECUTION_MODE` environment variable:

```bash
# Valid options: mock | cloud | deployment
EXECUTION_MODE=mock
```

### Mode 1: Local Mock Mode (`EXECUTION_MODE=mock`)
- **Primary Goal**: Rapid local feature development, state machine debugging, and continuous integration with **zero API consumption and zero cost**.
- **Components**:
  - `MockLLMProvider`: Generates deterministic, structured JSON responses simulating query analysis, evidence grading, generation, and verification.
  - `MockEmbeddingProvider`: Generates deterministic pseudo-vectors (or retrieves precomputed fixture vectors) based on string hashes.
  - `MockRerankerProvider`: Uses deterministic BM25 / RRF score sorting.
  - `MockVectorStore`: In-memory dictionary vector search.
- **Safety**: Unit tests verify citation parsing, multi-hop state routing, and abstention logic offline.

### Mode 2: Cloud Inference Mode (`EXECUTION_MODE=cloud`)
- **Primary Goal**: Research execution, actual evidence retrieval, and quantitative ablation benchmarking.
- **Components**:
  - Cloud LLM (Groq `llama-3.1-8b-instant` or Google Gemini `1.5-flash`).
  - Remote Embeddings (Hugging Face Serverless API `BAAI/bge-small-en-v1.5`).
  - Cloud Reranker (Hugging Face cross-encoder or Non-ML RRF fallback).
  - Qdrant Cloud Free Tier (or local CPU file fallback: `QdrantClient(path="data/indexes/qdrant")`).
- **Telemetry**: Measures real-world latency, token consumption, and retrieval accuracy.

### Mode 3: Cloud Deployment Mode (`EXECUTION_MODE=deployment`)
- **Primary Goal**: Public showcase on free cloud hosting.
- **Components**:
  - Hosted on **Hugging Face Spaces (CPU Basic: 2 vCPU, 16 GB RAM)** or Render Free Tier.
  - Secure injection of cloud API keys.
  - Graceful reporting of service limitations and quota exhaustions.

---

## 4. Component Execution Matrix

| Architecture Component | Runtime Location | Primary Technology | Hardware / Memory Footprint |
| :--- | :--- | :--- | :--- |
| **Ingestion Client** | Local CPU | Python, `httpx` | < 100 MB RAM (streaming) |
| **Data Normalization** | Local CPU | Pydantic v2 | < 150 MB RAM (line-by-line) |
| **Document Chunking** | Local CPU | Custom Python | < 150 MB RAM (batching) |
| **Sparse Indexing & Search** | Local CPU | `rank-bm25` | ~150–250 MB RAM for 1,000 chunks |
| **Rank Fusion** | Local CPU | Custom Python (RRF) | < 50 MB RAM |
| **Orchestration** | Local CPU | `langgraph` | < 100 MB RAM |
| **Embedding Generation** | **Cloud API** | HF Serverless / Gemini | 0 MB Local GPU, < 50 MB HTTP buffer |
| **Dense Vector Database** | **Cloud Hosted** | Qdrant Cloud Free Tier | 0 MB Local RAM (Cloud managed) |
| **Cross-Encoder Reranker** | **Cloud API / Local Fallback** | HF Inference API / Pure RRF | 0 MB Local GPU (Remote call or math) |
| **LLM Reasoning & Generation**| **Cloud API** | Groq / Gemini / HF | 0 MB Local GPU, < 50 MB HTTP buffer |
| **API Backend** | Local / Cloud Host | FastAPI, Uvicorn | < 150 MB RAM |
| **Web Interface** | Local / Cloud Host | Streamlit | < 250 MB RAM |

---

## 5. Resource and Cost Comparison Table

| Component | Recommended Service | Free Tier Availability | Important Limits / Quotas | Fallback Alternative |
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

## 6. Provider Abstraction Architecture

All external ML dependencies implement swappable Python protocols:

```python
# LLM Protocol
class LLMProvider(Protocol):
    def generate(self, prompt: str, system_prompt: Optional[str] = None, **kwargs) -> LLMResponse: ...

# Embedding Protocol
class EmbeddingProvider(Protocol):
    def embed_texts(self, texts: List[str]) -> List[List[float]]: ...
    def embed_query(self, query: str) -> List[float]: ...

# Reranker Protocol
class RerankerProvider(Protocol):
    def rerank(self, query: str, documents: List[str]) -> List[Tuple[int, float]]: ...
```

---

## 7. Cloud Inference Failure & Rate-Limit Handling

Remote cloud APIs can experience transient network partitions, HTTP 429 (Too Many Requests), or monthly quota exhaustions. VeritasOps enforces strict failure handling:

1. **Transient Errors (500, 502, 503, 504) & Timeouts**:
   - HTTP client applies exponential backoff: $t = 1.5^{\text{attempt}}$ seconds (maximum 3 retries).
   - Timeouts bounded to 30 seconds per request.
2. **Rate Limiting (HTTP 429)**:
   - Parse `Retry-After` header if present; sleep up to a maximum configurable limit (e.g., 60 seconds).
   - If rate limit persists, terminate the step and surface a clear `rate_limit_exceeded` status.
3. **Monthly Quota Exhaustion (403 / 401)**:
   - When a cloud provider reports quota exhaustion, VeritasOps surfaces a typed `service_limitation` response.
   - **Crucial Rule**: Never treat cloud inference quota failure as an evidence-based refusal (abstention). Never attempt to silently spin up a heavy local model on the user's laptop.

---

## 8. Environment Variables & Secret Management

All secrets must be injected via environment variables or cloud hosting secrets. **Never commit secrets to Git.**

```bash
# Core Mode (mock | cloud | deployment)
EXECUTION_MODE=mock

# GitHub Ingestion
GITHUB_TOKEN=ghp_...
REPOSITORY=langchain-ai/langgraph

# Cloud LLM Provider (groq | gemini | huggingface | mock)
LLM_PROVIDER=groq
LLM_API_KEY=gsk_...
LLM_MODEL=llama-3.1-8b-instant

# Cloud Embedding Provider (huggingface | gemini | mock)
EMBEDDING_PROVIDER=huggingface
EMBEDDING_API_KEY=hf_...
EMBEDDING_MODEL=BAAI/bge-small-en-v1.5

# Cloud Reranker Provider (huggingface | cohere | none | mock)
RERANKER_PROVIDER=none
RERANKER_API_KEY=
RERANKER_MODEL=cross-encoder/ms-marco-MiniLM-L-6-v2

# Vector Database (Qdrant Cloud or Local CPU path)
QDRANT_URL=https://xxxxxx.cloud.qdrant.io:6333
QDRANT_API_KEY=th1sIsAnAp1K3y...
QDRANT_COLLECTION=veritasops_langgraph
USE_LOCAL_QDRANT=false

# Retrieval Limits
MAX_RETRIEVAL_ATTEMPTS=3
TOP_K_DENSE=20
TOP_K_BM25=20
TOP_K_RERANKED=5

# Memory & Telemetry
LOG_LEVEL=INFO
ENABLE_EMBEDDING_CACHE=true
PROFILE_MEMORY=true
```

---

## 9. Performance & Resource Profiling Metrics

The testing and evaluation framework tracks the following hardware and operational metrics:
- **Peak RAM Usage (MB)**: Measured via `tracemalloc` and `psutil.Process().memory_info().rss`.
- **Average RAM Usage (MB)**: Steady-state memory footprint during active queries.
- **Ingestion & Indexing Durations (s)**: Wall-clock time for batch processing.
- **Latencies (ms)**: Granular breakdown for query embedding, dense search, BM25 search, reranking, generation, and end-to-end response.
- **Token Usage & API Cost**: Exact prompt/completion tokens and estimated USD cost.
