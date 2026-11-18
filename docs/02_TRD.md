# 02 --- Technical Requirements Document (TRD)

## VeritasOps: Hybrid Development Architecture Specification

**Version:** 1.3 (Production-Grade Hybrid Architecture & Realistic Free-Tier Governance)  
**Status:** Approved Technical Architecture  

---

## 1. Hardware Constraints and Resource Management

### 1.1 Development Hardware Baseline
- **Processor**: Intel Core i5-1235U, 12th Generation (10 cores: 2 P-cores up to 4.40 GHz, 8 E-cores up to 3.30 GHz, 12 threads).
- **RAM**: 8.00 GB DDR4 installed (approximately 7.69 GB usable).
- **Graphics**: Intel UHD Graphics (integrated, 128 MB dedicated video memory, no discrete GPU/CUDA cores).
- **Storage**: 477 GB NVMe SSD (approximately 214 GB currently free).
- **Operating System**: 64-bit Windows 11.
- **Hardware Profile**: Resource-constrained ultrabook (~4 years old).

### 1.2 Working-Set RAM Budget & Measurement Strategy
- **Application RAM Target**: The 1.0 to 2.0 GB RAM target is defined strictly as **additional peak working-set memory (Resident Set Size / RSS)** consumed by the VeritasOps application processes.
- **Exclusions**: The Windows 11 operating system baseline, IDE processes, and browser processes are explicitly excluded.
- **Measurement Tooling**:
  - `psutil`: Measures actual operating system process RSS in megabytes (`psutil.Process().memory_info().rss / 1024 / 1024`).
  - `tracemalloc`: Profiles Python heap allocations to detect object leaks.
  - Measurement checkpoints: Ingestion, normalization/chunking, indexing, retrieval, and end-to-end evaluation turns.
- **Dependency Pragmatism**: Pandas is permitted for small evaluation datasets, summary tables, and statistical metric reporting. However, bulk corpus ingestion and chunking must strictly use streaming Python generators (`yield`) over `.jsonl` files.
- **Infrastructure Simplicity**: Docker is completely optional. No Docker Compose, Redis, local PostgreSQL, or local Qdrant container daemons are required. The entire local runtime executes natively inside a standard Windows Python virtual environment (`.venv`).

---

## 2. Orthogonal Configuration Architecture

Rather than conflating execution style with hosting location, VeritasOps decouples configuration across four orthogonal axes:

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

*Example Capability*: A developer can run `EXECUTION_MODE=mock` on `DEPLOYMENT_TARGET=cloud` to verify the Hugging Face Spaces UI without consuming API quotas, or run `EXECUTION_MODE=cloud` on `DEPLOYMENT_TARGET=local` with `VECTOR_STORE=memory/mock` to test cloud LLM reasoning with zero database latency.

---

## 3. Ingestion Budget & Scope Controls

To safeguard workstation memory and manage GitHub REST API rate limits, the ingestion pipeline enforces strict, configurable bounds in `config/settings.py`:

```python
class Settings(BaseSettings):
    # Ingestion Budget Limits
    MAX_ISSUES: int = 50
    MAX_PULL_REQUESTS: int = 100
    MAX_COMMENTS_PER_ITEM: int = 20
    MAX_REVIEWS_PER_PR: int = 10
    MAX_DOCS: int = 20
    MAX_CHUNKS: int = 1000
    
    # Embedding Rate & Batching Limits
    EMBEDDING_BATCH_SIZE: int = 32
    MAX_EMBEDDING_REQUESTS_PER_RUN: int = 100
```

- **Resumable Extraction**: All raw responses are committed to newline-delimited JSON (`data/raw/*.jsonl`). Ingestion pipelines inspect existing files and manifest counts; re-running skips already gathered items.
- **Content Deduplication**: Chunks are deduplicated by composite ID (`repo:source_type:source_id:chunk_index`) and content hash.

---

## 4. Persistent SQLite Caching Protocol

All remote model invocations and vector embeddings are persisted locally in SQLite (`data/cache/veritas_cache.db`) to ensure zero redundant cloud spend and instant query replay during development.

### 4.1 Cache Tables & Structured Keys
1. **`embedding_cache`**:
   - Primary Key: `(model_id, text_sha256)`
   - Columns: `model_id`, `text_sha256`, `vector_blob`, `embedding_dim`, `created_at`
2. **`llm_completion_cache`**:
   - Primary Key: `(model_id, prompt_version, prompt_sha256, temperature)`
   - Columns: `model_id`, `prompt_version`, `prompt_sha256`, `response_json`, `prompt_tokens`, `completion_tokens`, `created_at`
3. **`reranker_cache`**:
   - Primary Key: `(model_id, query_sha256, candidate_ids_hash)`
   - Columns: `model_id`, `query_sha256`, `candidate_ids_hash`, `ranked_scores_json`, `created_at`

### 4.2 Model Incompatibility Guard
- The system **never reuses embeddings across incompatible embedding models**. If `EMBEDDING_MODEL` changes, the cache validates dimensions and model names, preventing semantic corruption.

---

## 5. Cloud Provider Governance & Realistic Limits

### 5.1 LLM Providers
1. **Groq Cloud API**:
   - **Status**: The model `llama-3.1-8b-instant` was officially decommissioned by Groq on August 16, 2026.
   - **Active Replacement**: `llama-3.3-70b-versatile` or `llama-3.2-3b-preview` (verified in current Groq model catalogue).
   - **Rate Limits**: Developer Free Tier rate limits are model-specific (e.g. 30 RPM, 1,000 RPD, 6,000 TPM for 70B models).
   - **Configuration**: `LLM_MODEL` is fully configurable.
2. **Google Gemini API**:
   - **Status**: Production Flash models (`gemini-2.0-flash` / `gemini-2.0-flash-exp`) provide high-throughput generation.
   - **Free Quota**: 15 RPM, 1M TPM, 1,500 RPD via Google AI Studio.
   - **Data Governance Notice**: In Google AI Studio's free tier, prompts and responses may be logged and reviewed by human reviewers to train Google models. Users must consider this policy before submitting sensitive data.
3. **Secondary Provider Failover**:
   - Configuration allows `SECONDARY_LLM_PROVIDER=gemini` if `LLM_PROVIDER=groq`.
   - On unrecoverable 429 / 5xx errors, the orchestrator logs a provider switch event and routes to the secondary provider.
   - Outputs from different LLM providers are tagged with their authentic provider name and **never treated as experimentally identical** in ablation reporting.

### 5.2 Embedding Providers
- **Hugging Face Serverless Inference API** (`BAAI/bge-small-en-v1.5`, 384d):
  - Free-tier access is subject to community compute availability and rate limits; cold starts can introduce 10–20s initial latency.
  - Fallback: Google Gemini `text-embedding-004` (768d).
  - **Collection Invariance**: Existing Qdrant vector collections cannot mix 384d and 768d vectors. Model switching requires a new collection.

### 5.3 Qdrant Cloud Free Tier Inactivity Policy & Backup
- **Specifications**: 1 GB RAM, 0.5 vCPU, 4 GB disk, 1 node.
- **Inactivity Lifecycle**:
  - **Suspended after 1 week** of inactivity.
  - **Deleted after 4 weeks** of inactivity if not manually reactivated.
- **Backup & Rebuild Procedure**: All source data and chunk hashes are persisted in `data/processed/` and `data/cache/veritas_cache.db`. If a Qdrant cluster is deleted due to inactivity, running the local script `python -m scripts.rebuild_index` restores the collection in $< 60$ seconds using pre-cached vectors.

### 5.4 Cross-Encoder Reranking
- Cohere trial keys and Hugging Face cross-encoders are subject to rate limiting and trial expirations.
- `RERANKER_PROVIDER=none` (Non-ML RRF fallback) is the recommended baseline default, ensuring 100% of standard queries use zero reranker API quota.

---

## 6. Provider Failure & Resilience Specification

1. **Timeouts & Exponential Backoff**:
   - Request timeout: 30 seconds.
   - Exponential backoff: $t = 1.5^{\text{attempt}}$ seconds (max 3 retries).
2. **`Retry-After` Header Parsing**:
   - If HTTP 429 returns a `Retry-After` header, sleep up to 60 seconds.
   - If `Retry-After > 60s`, fail immediately with `RateLimitExceededError`.
3. **Quota Exhaustion**:
   - Clear classification of HTTP 403 / 429 quota exhaustion.
   - Surfaces `status: quota_exhausted` with detailed instructions to switch providers or enable `EXECUTION_MODE=mock`.
   - Never triggers silent fallback to local GPU or model execution.

---

## 7. Environment Variables (`.env.example`)

```bash
# Core Configuration
EXECUTION_MODE=mock              # mock | cloud
DEPLOYMENT_TARGET=local          # local | cloud
VECTOR_STORE=memory/mock         # memory/mock | qdrant_cloud
RERANKER_PROVIDER=none           # none | hosted_provider

# GitHub Ingestion
GITHUB_TOKEN=ghp_...
REPOSITORY=langchain-ai/langgraph

# Primary Cloud LLM
LLM_PROVIDER=groq                # groq | gemini | huggingface | mock
LLM_API_KEY=gsk_...
LLM_MODEL=llama-3.3-70b-versatile
LLM_TEMPERATURE=0.0

# Secondary Failover LLM
SECONDARY_LLM_PROVIDER=gemini    # gemini | groq | none
SECONDARY_LLM_API_KEY=AIzaSy...
SECONDARY_LLM_MODEL=gemini-2.0-flash

# Cloud Embeddings
EMBEDDING_PROVIDER=huggingface   # huggingface | gemini | mock
EMBEDDING_API_KEY=hf_...
EMBEDDING_MODEL=BAAI/bge-small-en-v1.5

# Qdrant Vector Store
QDRANT_URL=https://xxxxxx.cloud.qdrant.io:6333
QDRANT_API_KEY=th1sIsAnAp1K3y...
QDRANT_COLLECTION=veritasops_langgraph

# Ingestion Budgets
MAX_ISSUES=50
MAX_PULL_REQUESTS=100
MAX_COMMENTS_PER_ITEM=20
MAX_REVIEWS_PER_PR=10
MAX_DOCS=20
MAX_CHUNKS=1000
EMBEDDING_BATCH_SIZE=32
MAX_EMBEDDING_REQUESTS_PER_RUN=100

# Telemetry & Profiling
LOG_LEVEL=INFO
ENABLE_SQLITE_CACHE=true
PROFILE_MEMORY=true
```

---

## 8. Research Evaluation Metrics

The evaluation harness implements:
- **Retrieval Metrics**: Recall@1, Recall@5, Recall@10, Precision@5, MRR, nDCG@10.
- **Citation Metrics**: Citation Precision (% of cited sources that support claims), Citation Recall (% of claims supported by valid citations).
- **Generation Metrics**: Faithfulness (factual alignment with retrieved chunks), Unsupported Claim Rate.
- **Agent Metrics**: Abstention Precision, Abstention Recall.
- **Operational Metrics**: Peak RAM (psutil RSS MB), Average RAM (MB), Latency (ms), Token Usage, Estimated Cost ($).
- **Control Experiment**: No-Retrieval Baseline (evaluating pretraining hallucination vs. grounded evidence).
