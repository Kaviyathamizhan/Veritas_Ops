# 01 --- Product Requirements Document (PRD)

## VeritasOps: Evidence-Grounded Agentic RAG for Software Repository Investigation

**Version:** 1.3 (Production-Grade Hybrid Architecture & Realistic Free-Tier Governance)  
**Status:** Approved Specification  

---

## 1. Product Summary

VeritasOps is an evidence-grounded repository-investigation system that answers technical questions about an open-source GitHub repository (`langchain-ai/langgraph`). It indexes engineering artifacts across issues, pull requests, commits, documentation, and releases; retrieves supporting evidence; synthesizes answers with verifiable citations; performs bounded corrective retrieval when evidence is incomplete; and explicitly abstains when the corpus cannot support a reliable conclusion.

The system implements a **Hybrid Development Architecture** explicitly designed for a resource-constrained developer workstation (Intel Core i5-1235U, 8 GB RAM, integrated graphics, zero local GPU). Heavy machine learning inference is offloaded to managed cloud inference APIs or simulated via a local zero-cost Mock Mode. Local execution handles lightweight streaming ingestion, text normalization, chunking, BM25 lexical search, rank fusion, and LangGraph orchestration.

---

## 2. Hardware Constraints and Resource Management

### 2.1 Developer Hardware Baseline
- **Processor**: Intel Core i5-1235U, 12th Generation (10 cores: 2 P-cores, 8 E-cores, 12 threads).
- **RAM**: 8.00 GB DDR4 installed (approximately 7.69 GB usable).
- **Graphics**: Intel UHD Graphics (integrated, 128 MB dedicated video memory, no discrete GPU/CUDA).
- **Storage**: 477 GB NVMe SSD (approximately 214 GB currently free).
- **Operating System**: 64-bit Windows 11.
- **Hardware Profile**: Resource-constrained ultrabook (~4 years old).

### 2.2 Strict Working-Set RAM Budget (1–2 GB Target)
- **Definition**: The 1.0 to 2.0 GB RAM target is defined strictly as **additional peak working-set memory (Resident Set Size / RSS)** consumed by VeritasOps application processes.
- **Baseline Exclusion**: The operating system, IDE (e.g. VS Code), and browser baseline memory are explicitly excluded from this quota.
- **Measurement Strategy**:
  - `psutil`: Measures actual operating system process RSS in megabytes.
  - `tracemalloc`: Measures internal Python heap allocation and memory leak profiling.
  - Memory profiling is actively integrated into ingestion, indexing, retrieval, and end-to-end evaluation scripts.
- **Memory-Conscious Data Practices**:
  - Ingestion and chunking stream records line-by-line using Python generators (`yield`).
  - Loading complete repository datasets into RAM simultaneously is strictly prohibited.
  - Pandas is permitted for small evaluation tables and reporting, but prohibited for bulk corpus ingestion.

---

## 3. Orthogonal Configuration Dimensions

VeritasOps separates execution logic, deployment target, storage backend, and reranking strategy into distinct, orthogonal dimensions:

| Dimension | Configuration Options | Description |
| :--- | :--- | :--- |
| **Execution Mode** (`EXECUTION_MODE`) | `mock` \| `cloud` | `mock`: Deterministic offline testing, 0 API consumption.<br>`cloud`: Live inference via remote cloud APIs. |
| **Deployment Target** (`DEPLOYMENT_TARGET`) | `local` \| `cloud` | `local`: Runs locally on Windows (.venv).<br>`cloud`: Packaged for cloud hosting (e.g., Hugging Face Spaces). |
| **Vector Store** (`VECTOR_STORE`) | `memory/mock` \| `qdrant_cloud` | `memory/mock`: In-memory / local CPU file store.<br>`qdrant_cloud`: Remote managed Qdrant Cloud cluster. |
| **Reranker** (`RERANKER_PROVIDER`) | `none` \| `hosted_provider` | `none`: Deterministic Non-ML RRF fallback.<br>`hosted_provider`: Cloud cross-encoder API. |

*Note: This orthogonal design allows a cloud-hosted deployment to execute mock inference for safe testing, or a local developer workstation to connect to Qdrant Cloud or local file storage seamlessly.*

---

## 4. Ingestion Budget & Scope Limits

To prevent runaway API calls and respect the workstation's memory boundaries, VeritasOps enforces strict, configurable ingestion budgets:

```ini
MAX_ISSUES=50
MAX_PULL_REQUESTS=100
MAX_COMMENTS_PER_ITEM=20
MAX_REVIEWS_PER_PR=10
MAX_DOCS=20
MAX_CHUNKS=1000
EMBEDDING_BATCH_SIZE=32
MAX_EMBEDDING_REQUESTS_PER_RUN=100
```

- **Resumable Indexing**: Ingestion and indexing pipelines check existing artifacts; previously ingested items are skipped.
- **Content-Hash Deduplication**: SHA256 hashes of chunk texts prevent duplicate vector generation.

---

## 5. Cloud Provider Governance & Realistic Free-Tier Limits

### 5.1 LLM Providers
1. **Groq Cloud API**:
   - `llama-3.1-8b-instant` was officially decommissioned on August 16, 2026.
   - Supported active model: `llama-3.3-70b-versatile` or `llama-3.2-3b-preview` (verified in current Groq catalogue).
   - Rate limits vary dynamically by model tier on the Groq Developer Free Tier.
   - Model identifier is strictly configurable via `LLM_MODEL`.
2. **Google Gemini API**:
   - `gemini-1.5-flash` is superseded by current production Flash models (`gemini-2.0-flash` / `gemini-2.0-flash-exp`).
   - Free tier: 15 RPM, 1M TPM, 1,500 RPD (Google AI Studio).
   - **Data Governance Notice**: Prompts and responses on the Google AI Studio free tier may be logged and reviewed by human reviewers to train Google models. Enterprise/private data should not be submitted without considering these terms.
3. **Provider Failover & Telemetry**:
   - Configurable secondary LLM fallback (`SECONDARY_LLM_PROVIDER`).
   - Switch events are logged.
   - Provider outputs are tracked with provider/model identity; outputs from different providers are never treated as experimentally identical.

### 5.2 Embedding Providers
- **Hugging Face Serverless Inference API** (`BAAI/bge-small-en-v1.5`, 384d):
  - Free tier access is subject to community rate limits and monthly free compute limits; not permanently guaranteed.
  - Fallback option: Google Gemini `text-embedding-004` (768d).
  - **Incompatibility Rule**: Vector collections are bound to a specific embedding model dimension and space. The system **never silently switches embedding models** within an existing collection.

### 5.3 Qdrant Cloud Inactivity Policy & Backup
- **Free Tier Cluster**: 1 GB RAM, 0.5 vCPU, 4 GB disk, 1 node.
- **Inactivity Lifecycle**:
  - **Suspended after 1 week** of inactivity.
  - **Deleted after 4 weeks** of inactivity if not manually reactivated.
- **Backup & Rebuild Procedure**: All source documents, chunks, and cached vectors are saved locally in `data/processed/` and `data/cache/veritas_cache.db`. A complete vector collection can be restored to a new Qdrant cluster in $< 60$ seconds with zero embedding API cost.

### 5.4 Cross-Encoder Reranking
- Cohere trial keys (1,000 calls/month) and Hugging Face cross-encoders are subject to rate limiting.
- Reranking defaults to `none` (Non-ML RRF fallback) to eliminate mandatory external API dependencies.

---

## 6. Persistent Caching Protocol

All external API responses are cached in a local disk-based **SQLite store** (`data/cache/veritas_cache.db`):
- **Document & Query Embeddings**: Keyed by `(model_id, text_sha256)`.
- **LLM Completions**: Keyed by `(model_id, prompt_version, prompt_sha256, temperature)`.
- **Reranker Scores**: Keyed by `(model_id, query_sha256, candidate_ids_hash)`.

---

## 7. Research Evaluation & Metrics

The benchmark measures:
- **Retrieval**: Recall@1, Recall@5, Recall@10, Precision@5, MRR, nDCG@10.
- **Citations**: Citation Precision (% of citations that support claims), Citation Recall (% of claims with valid citations).
- **Generation**: Answer correctness, Faithfulness, Unsupported claim rate.
- **Agent Loop**: Abstention Precision (% of abstentions that were truly unanswerable), Abstention Recall (% of unanswerable questions correctly refused).
- **Operations**: Peak RAM (psutil RSS MB), Average RAM, End-to-end latency, Token usage, Estimated API cost ($).
- **No-Retrieval Control**: Evaluates model performance without retrieved context to separate parametric memory from grounded retrieval.
