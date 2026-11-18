# 02 --- Technical Requirements Document (TRD)

## VeritasOps: Evidence-Grounded Agentic RAG

**Version:** 1.1 (Cloud-First & Free-Tier Architecture)  
**Status:** Approved Technical Architecture  

---

## 1. System Architecture Overview

VeritasOps strictly separates data preparation from online investigation, enforcing a **zero-local-GPU** constraint by offloading all machine learning inference to cloud providers while executing orchestration and deterministic retrieval locally on CPU.

```
[ OFFLINE PIPELINE A: INGESTION & INDEXING ]
GitHub REST API ──► Raw JSONL Storage ──► Pydantic Validation ──► Normalization & Deduplication
                                                                          │
                                                                          ▼
                                                                Source-Aware Chunking
                                                                ┌─────────┴─────────┐
                                                                ▼                   ▼
                                                     Cloud Embedding API      Local rank-bm25
                                                    (HF / Gemini / Cohere)     Keyword Index
                                                                │                   │
                                                                ▼                   │
                                                     Local Embedding Cache          │
                                                                │                   │
                                                                ▼                   │
                                                        Qdrant Cloud /              │
                                                        Local Vector Store          │
                                                                └─────────┬─────────┘
                                                                          ▼
                                                                Index Verification
                                                            (Shared Stable Chunk IDs)

[ ONLINE PIPELINE B: INVESTIGATION & AGENT LOOP ]
User Query ──► Input Validation ──► Query Analyzer (Cloud LLM / Rule Classifier)
                                            │
                                            ▼
                           Hybrid Retrieval (Parallel)
                           ├── Cloud Query Embedding ──► Dense Vector Search (Qdrant)
                           └── Lexical Search (BM25)
                                            │
                                            ▼
                           Reciprocal Rank Fusion (RRF)
                                            │
                                            ▼
                           Cloud Reranking (Cross-Encoder API)
                           [Fallback: Pure RRF Ranking if API unavailable]
                                            │
                                            ▼
                        LangGraph Stateful Orchestration
                        ├── Evidence Grader (Cloud LLM): Sufficient?
                        │     ├── NO & retries < 3 ──► Query Reformulation ──► Re-retrieval
                        │     └── NO & retries >= 3 ──► Explicit Abstention Response
                        │
                        └── YES ──► Grounded Generation (Cloud LLM with Strict Inline Citations)
                                          │
                                          ▼
                                   Claim-Level Verification (Cloud LLM)
                                   (Supported / Contradicted / Insufficient)
                                          │
                                          ▼
                                   Citation Validator (Resolves URLs against Index)
                                          │
                                          ▼
                                   FastAPI Response / Minimal UI
```

---

## 2. Resource and Cost Comparison Table

All selected components prioritize genuinely free tiers and zero hardware overhead.

| Component | Recommended Service | Free Tier Availability | Important Limits / Quotas | Fallback Alternative |
| :--- | :--- | :--- | :--- | :--- |
| **LLM Inference** | **Groq Cloud API** or **Google Gemini API** | Permanent Free Tier (API key required) | • Groq: Llama-3.1-8B-Instant (30 RPM, 14,400 RPD)<br>• Gemini: 1.5 Flash (15 RPM, 1M TPM, 1,500 RPD) | Hugging Face Serverless Inference API (`meta-llama/Llama-3.1-8B-Instruct`) |
| **Embedding Generation** | **Hugging Face Serverless Inference API** | Free with HF Community Token | Rate-limited by request volume; models like `BAAI/bge-small-en-v1.5` (384d) | Google Gemini `text-embedding-004` (1,500 RPD free) or Cohere Embed v3 |
| **Reranking** | **Hugging Face Inference API** or **Cohere Rerank API** | Free trial / community free access | • HF: `cross-encoder/ms-marco-MiniLM-L-6-v2`<br>• Cohere: 1,000 queries/month free trial | **Non-ML RRF Fallback**: Use fused dense + BM25 RRF scores directly (zero external call, zero cost) |
| **Vector Database** | **Qdrant Cloud Free Tier** | Permanent Free Tier (1 cluster) | 1 GB RAM, 0.5 vCPU, ~100k vectors (plenty for our ~1,000 chunks) | Local file-based Qdrant client (`QdrantClient(path="data/indexes/qdrant")`, runs in-process on CPU) |
| **Sparse Retrieval** | **`rank-bm25` (Python)** | Open Source (100% Free) | In-memory CPU execution, zero external dependency | SQLite FTS5 |
| **Backend & UI Hosting** | **Hugging Face Spaces** | Permanent Free Tier | 2 vCPU, 16 GB RAM (CPU Basic tier), public/private | Render Free Web Service (512 MB RAM, sleeps after 15 min inactivity) |
| **Workflow Engine** | **LangGraph** (Python) | Open Source (100% Free) | Local CPU state machine, zero runtime cost | Standard Python control flow |
| **Evaluation** | **Custom Scripts + Pytest** | Open Source (100% Free) | Deterministic metric computation on CPU | Cloud LLM judge for RAGAS (sampled within free quota) |

---

## 3. Hardware Constraints & Division of Labor

### Disallowed on Local Machine:
- No local LLMs (no Ollama, vLLM, llama.cpp, GGUF runtimes).
- No local PyTorch/CUDA embedding models (SentenceTransformers locally loading `.bin`/`.safetensors` into RAM/GPU is disallowed).
- No local cross-encoder rerankers in memory.
- No model fine-tuning or training.

### Permitted on Local Machine (Lightweight CPU Only):
- Python runtime (FastAPI, LangGraph state machine, HTTPX client).
- GitHub API data extraction, JSONL parsing, data normalization, and chunking.
- Lexical BM25 indexing and query execution (`rank-bm25`).
- Reciprocal Rank Fusion (RRF) math.
- Unit, integration, and evaluation test suites.
- Local disk caching (JSONL/SQLite) for remote embeddings and payloads.

---

## 4. Provider Abstraction Architecture

To ensure vendor flexibility and protect against individual cloud outages or quota exhaustions, all external inference services are accessed through standardized Python protocols.

### 4.1 LLM Provider Interface
```python
class LLMProvider(Protocol):
    def generate(self, prompt: str, system_prompt: Optional[str] = None, **kwargs) -> LLMResponse:
        ...
```
Supported implementations:
- `GroqProvider`: Uses `groq` or standard HTTP client (`https://api.groq.com/openai/v1`).
- `GeminiProvider`: Uses Google GenAI HTTP endpoints.
- `HuggingFaceLLMProvider`: Uses Hugging Face Serverless Inference API router.

### 4.2 Embedding Provider Interface
```python
class EmbeddingProvider(Protocol):
    def embed_texts(self, texts: List[str]) -> List[List[float]]:
        ...
    def embed_query(self, query: str) -> List[float]:
        ...
```
Supported implementations:
- `HuggingFaceEmbeddingProvider`: Feature extraction endpoint for `BAAI/bge-small-en-v1.5`.
- `GeminiEmbeddingProvider`: Endpoint for `text-embedding-004`.
- **Local Disk Cache Wrapper**: Wraps any embedding provider. Checks `data/cache/embeddings.json` (SHA256 text hash -> vector) before making cloud requests.

### 4.3 Reranker Provider Interface & Non-ML Fallback
```python
class RerankerProvider(Protocol):
    def rerank(self, query: str, documents: List[str]) -> List[Tuple[int, float]]:
        ...
```
- `CloudCrossEncoderProvider`: Invokes remote cross-encoder inference endpoint.
- `RRFFallbackReranker`: When remote reranker is disabled, unavailable, or quota-exhausted, candidates are ordered directly by their Reciprocal Rank Fusion score from dense + BM25 retrieval without ML inference.

---

## 5. Cloud Inference Failure & Rate-Limit Handling

Remote cloud APIs can experience transient network partitions, HTTP 429 (Too Many Requests), or monthly quota exhaustions. The architecture implements strict resilience rules:

1. **Transient Errors (500, 502, 503, 504) & Timeouts**:
   - HTTP client applies exponential backoff: $t = 1.5^{\text{attempt}}$ seconds (maximum 3 retries).
   - Timeouts bounded to 30 seconds per request.
2. **Rate Limiting (HTTP 429)**:
   - Parse `Retry-After` header if present; sleep up to a maximum configurable limit (e.g., 60 seconds).
   - If rate limit persists, terminate the step and surface a clear `rate_limit_exceeded` status.
3. **Monthly Quota Exhaustion (403 / 401)**:
   - When a cloud provider reports quota exhaustion, VeritasOps immediately raises a `QuotaExhaustedError`.
   - The online investigation pipeline returns a typed response:
     ```json
     {
       "status": "service_limitation",
       "error": "Cloud inference quota exhausted on provider 'groq'. Please check API limits or switch LLM_PROVIDER.",
       "limitations": ["Cloud LLM inference temporarily unavailable."]
     }
     ```
   - **Crucial Rule**: Never treat cloud inference quota failure as an evidence-based refusal (abstention). Never attempt to silently spin up a heavy local model on the user's laptop.

---

## 6. Environment Variables & Secret Management

All secrets must be injected via environment variables or cloud hosting secrets. **Never commit secrets to Git.**

```bash
# Core Ingestion
GITHUB_TOKEN=ghp_...
REPOSITORY=langchain-ai/langgraph

# LLM Cloud Provider (groq | gemini | huggingface)
LLM_PROVIDER=groq
LLM_API_KEY=gsk_...
LLM_MODEL=llama-3.1-8b-instant

# Cloud Embedding Provider (huggingface | gemini)
EMBEDDING_PROVIDER=huggingface
EMBEDDING_API_KEY=hf_...
EMBEDDING_MODEL=BAAI/bge-small-en-v1.5

# Cloud Reranker Provider (huggingface | cohere | none)
RERANKER_PROVIDER=none
RERANKER_API_KEY=
RERANKER_MODEL=cross-encoder/ms-marco-MiniLM-L-6-v2

# Vector Database (Qdrant Cloud or Local In-Memory/Path)
QDRANT_URL=https://xxxxxx.cloud.qdrant.io:6333
QDRANT_API_KEY=th1sIsAnAp1K3y...
QDRANT_COLLECTION=veritasops_langgraph
USE_LOCAL_QDRANT=false

# Agent & Retrieval Limits
MAX_RETRIEVAL_ATTEMPTS=3
TOP_K_DENSE=20
TOP_K_BM25=20
TOP_K_RERANKED=5

# Logging & Cache
LOG_LEVEL=INFO
ENABLE_EMBEDDING_CACHE=true
```

---

## 7. Storage Architecture

```
data/
├── raw/                      # Raw JSONL API payloads (GitHub releases, PRs, issues, commits, docs)
├── processed/                # Normalized SourceDocument records (JSONL)
├── chunks/                   # Segmented DocumentChunk records (JSONL)
├── cache/                    # Persistent embedding cache (SHA256 -> vector mapping)
├── indexes/
│   ├── bm25/                 # Persisted rank-bm25 index & tokenized dictionary
│   └── qdrant/               # Local Qdrant storage (only used if Qdrant Cloud is not active)
└── evaluation/               # Manually reviewed gold questions and experiment runs
```

---

## 8. API Specification

- `GET /health`: Health and status of configured cloud providers and index connectivity.
- `POST /ask`: Execute investigation workflow with question, repository, and optional filters.
- `GET /sources/{document_id}`: Retrieve full metadata and passage text for an indexed source.
- `POST /admin/index`: Protected endpoint to trigger controlled offline ingestion, chunking, and cloud indexing.
- `GET /evaluation/summary`: Return recorded benchmark and ablation results.
