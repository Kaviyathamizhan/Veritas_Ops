# VeritasOps Documentation CHANGELOG

## Version 1.1 --- Cloud-First & Free-Tier Architectural Overhaul

**Date:** 2026-11-18  
**Author:** Senior AI Systems Architect & ML Engineer  
**Scope:** Revisions across all core documentation (`00_MASTER_ARCHITECTURE.md`, `01_PRD.md`, `02_TRD.md`, `03_APP_FLOW.md`, `04_UI_UX_BRIEF.md`, `05_BACKEND_SCHEMA.md`, `06_IMPLEMENTATION_PLAN.md`).

---

### 1. Hardware & Infrastructure Realignment (Zero Local GPU)
- **Eliminated Local Model Execution**: Removed all assumptions that the developer's laptop runs local LLMs (e.g. Ollama/llama.cpp), local Sentence Transformers embedding models, or local cross-encoder models into RAM/VRAM.
- **Defined Local CPU Boundary**: Restricted local computation strictly to lightweight, deterministic CPU tasks: GitHub API ingestion, data normalization, source-aware chunking, BM25 keyword search (`rank-bm25`), Reciprocal Rank Fusion (RRF), LangGraph orchestration, and pytest test execution.
- **Cloud-First ML Delegation**: Re-routed all vector embedding generation, LLM reasoning, and cross-encoder reranking to managed cloud inference APIs.

---

### 2. Cost Governance & Free-Tier Optimization
- **Resource and Cost Comparison Table Added**: Added a comprehensive comparison across LLM inference (Groq / Gemini / HF), embeddings (HF Serverless / Gemini), reranking (HF / Cohere / RRF Fallback), vector database (Qdrant Cloud Free Tier / local file fallback), and hosting (Hugging Face Spaces / Render).
- **Embedded Caching Protocol**: Introduced a local SHA256 disk cache (`data/cache/embeddings.jsonl`) for remote embeddings to guarantee that identical text chunks are never embedded more than once over the cloud API.
- **Non-ML RRF Reranking Fallback**: Specified a deterministic fallback that ranks candidates directly by their fused Reciprocal Rank Fusion scores if the cloud reranker API is unavailable, unconfigured, or quota-exhausted, avoiding local ML inference.

---

### 3. Cloud Provider Abstraction & Fault Tolerance
- **Provider Protocol Abstractions**: Defined strongly typed Python protocols (`LLMProvider`, `EmbeddingProvider`, `RerankerProvider`) in `02_TRD.md` to prevent vendor lock-in and allow seamless switching between Groq, Gemini, and Hugging Face.
- **Taxonomy of Non-Standard Outcomes**: Added explicit state differentiation in `03_APP_FLOW.md` and `04_UI_UX_BRIEF.md` between:
  1. `status: abstained`: Evidence genuinely missing in repository (expected research behavior).
  2. `status: quota_exhausted`: Cloud API quota reached (user alerted with reset window; no crashes).
  3. `status: rate_limited`: Temporary HTTP 429 (handled via exponential backoff).
  4. `status: error`: Network disconnect or unhandled exception.

---

### 4. Implementation Phasing Reordering
- **Local-First Verification**: Reordered the roadmap in `06_IMPLEMENTATION_PLAN.md` so that normalization, chunking, and BM25 indexing are built and tested locally before consuming any remote cloud API calls.
- **Provider Verification Step**: Added explicit connectivity and credential smoke-tests prior to initiating batch embedding runs.
- **Free Cloud Deployment**: Scheduled final application deployment to Hugging Face Spaces (Free CPU Basic Tier) or Render.

---

### 5. Backend Schema & Security Hardening
- **Operational Telemetry**: Expanded `AgentState` and `ExperimentResult` schemas to capture `llm_provider`, `llm_model`, `latency_breakdown_ms`, token usage (`prompt_tokens`, `completion_tokens`, `total_tokens`), and `estimated_cost_usd`.
- **Zero-Secret Persistence Policy**: Enforced explicit rule forbidding the storage or transmission of API keys, authentication tokens, or private environment variables in database records, payloads, or API responses.
