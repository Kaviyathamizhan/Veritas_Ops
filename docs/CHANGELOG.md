# VeritasOps Documentation CHANGELOG

## Version 1.3 --- Production-Grade Hybrid Architecture & Realistic Free-Tier Governance

**Date:** 2026-11-18  
**Author:** Senior AI Systems Architect & ML Engineer  
**Scope:** Revisions across all core documentation (`00_MASTER_ARCHITECTURE.md`, `01_PRD.md`, `02_TRD.md`, `03_APP_FLOW.md`, `04_UI_UX_BRIEF.md`, `05_BACKEND_SCHEMA.md`, `06_IMPLEMENTATION_PLAN.md`, `UNRESOLVED_DECISIONS.md`).

---

### 1. Corrected Outdated Cloud Provider Configurations
- **Groq**:
  - Removed `llama-3.1-8b-instant` as default model due to official shutdown on August 16, 2026.
  - Selected currently active verified model: `llama-3.3-70b-versatile` / `llama-3.2-3b-preview`.
  - Removed assumption of universal 30 RPM / 14,400 RPD; documented model-specific developer tier rate limits.
- **Google Gemini**:
  - Replaced deprecated `gemini-1.5-flash` candidate with active Flash generation (`gemini-2.0-flash` / `gemini-2.0-flash-exp`).
  - Added mandatory **Data Governance & Privacy Notice**: Google AI Studio free tier prompts and responses may be logged and reviewed by human reviewers to train models.
- **Qdrant Cloud Free Tier**:
  - Corrected inactivity policy: Free cluster (1 GB RAM, 0.5 vCPU, 4 GB disk) is **suspended after 1 week** of inactivity and **permanently deleted after 4 weeks** if not reactivated.
  - Specified automated collection backup and re-indexing procedure using pre-cached vectors.
- **Hugging Face Serverless**:
  - Clarified that free-tier access is subject to community compute availability and rate limits; cold starts can introduce initial latency.
  - Added strict rule forbidding silent embedding model switching within an existing vector collection.
- **Cohere**:
  - Removed assertion that 1,000 reranking queries/month are permanently free.
  - Kept reranking strictly optional with Non-ML RRF fallback as default (`RERANKER_PROVIDER=none`).

---

### 2. Orthogonal Configuration Dimensions
- Replaced mutually exclusive 3 modes with four independent, orthogonal axes:
  - `EXECUTION_MODE`: `mock` | `cloud`
  - `DEPLOYMENT_TARGET`: `local` | `cloud`
  - `VECTOR_STORE`: `memory/mock` | `qdrant_cloud`
  - `RERANKER_PROVIDER`: `none` | `hosted_provider`
- Enables running mock mode on cloud deployment (e.g. testing HF Spaces UI without API spend), or cloud inference on local workstations.

---

### 3. RAM Measurement Refinement
- Defined the 1–2 GB RAM target strictly as **additional peak working-set memory (Resident Set Size / RSS)** consumed by VeritasOps application processes.
- Excluded operating system, IDE, and browser baselines.
- Established dual-measurement tooling: `psutil` (process RSS) and `tracemalloc` (Python heap allocations).
- Relaxed pandas restriction: Pandas is permitted for small evaluation tables and reporting, but prohibited for bulk corpus ingestion in favor of streaming JSONL generators.

---

### 4. Ingestion Budget & Scope Controls
- Implemented configurable bounds in `config/settings.py`: `MAX_ISSUES`, `MAX_PULL_REQUESTS`, `MAX_COMMENTS_PER_ITEM`, `MAX_REVIEWS_PER_PR`, `MAX_DOCS`, `MAX_CHUNKS`, `EMBEDDING_BATCH_SIZE`, and `MAX_EMBEDDING_REQUESTS_PER_RUN`.
- Made ingestion resumable and guarded against duplicate embedding calls via content-hash deduplication.

---

### 5. Persistent SQLite Caching Protocol
- Specified persistent disk-based caching in SQLite (`data/cache/veritas_cache.db`).
- Cached entities: Document embeddings, Query embeddings, LLM completions, and Reranker scores.
- Enforced structured compound keys (`model_id`, `content_sha256`, `prompt_version`, `candidate_ids_hash`).

---

### 6. Provider Failure Resilience & Failover
- Added configurable secondary failover provider (`SECONDARY_LLM_PROVIDER=gemini`).
- Added provider switch event logging.
- Prohibited treating outputs from different LLM providers as experimentally identical in evaluation.

---

### 7. Enhanced Research Evaluation
- Comprehensive metrics: Recall@K, Precision@K, MRR, nDCG@K.
- Citation Precision (% of citations that support claims) and Citation Recall (% of claims supported).
- Abstention Precision and Abstention Recall.
- Added **No-Retrieval Control Experiment** to quantify pretraining hallucination vs. grounded retrieval.

---

## Version 1.2 --- Hybrid Architecture & Resource-Constrained (8 GB RAM) Specification
**Date:** 2026-11-18  
- Documented developer machine specifications (i5-1235U, 8 GB RAM, Windows 11).
- Established 1-2 GB RAM budget and streaming JSONL processing.

---

## Version 1.1 --- Cloud-First & Free-Tier Architectural Overhaul
**Date:** 2026-11-18  
- Initial transition from local model assumptions to cloud inference APIs and free-tier cost prioritization.
