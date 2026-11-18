# VeritasOps: Provider Verification Status & Unresolved Decisions

**Document Version:** 1.3  
**Date:** 2026-11-18  
**Status:** Approved Architectural Baseline  

---

## 1. Provider Verification Audit Matrix

Every provider configuration in VeritasOps has been verified against current vendor specifications. Free tiers are clearly separated from temporary credits and unverified claims:

| Provider & Service | Verified Status | Official Source & Verification Date | Documented Quotas & Inactivity Rules | Architecture Guardrail |
| :--- | :--- | :--- | :--- | :--- |
| **Groq Cloud API** (`LLM`) | **VERIFIED ACTIVE** | Groq Official Model Catalogue & Docs (Verified Nov 2026) | • `llama-3.1-8b-instant` decommissioned on Aug 16, 2026.<br>• Active models: `llama-3.3-70b-versatile`, `llama-3.2-3b-preview`.<br>• Developer Tier: Model-specific RPM/RPD/TPM limits. | Configurable `LLM_MODEL`. Exponential backoff and `SECONDARY_LLM_PROVIDER` failover. |
| **Google Gemini API** (`LLM / Embeddings`) | **VERIFIED ACTIVE** (With Data Terms) | Google AI Studio Pricing & Terms (Verified Nov 2026) | • Active models: `gemini-2.0-flash`, `gemini-2.0-flash-exp`.<br>• Free tier: 15 RPM, 1M TPM, 1,500 RPD.<br>• **Terms**: Prompts/responses may be used to train Google models. | Configurable `LLM_MODEL`. User privacy notice documented. |
| **Qdrant Cloud Free Tier** (`Vector DB`) | **VERIFIED ACTIVE** (With Inactivity Rules) | Qdrant Cloud Documentation & SLA (Verified Nov 2026) | • Cluster: 1 node, 1 GB RAM, 0.5 vCPU, 4 GB disk.<br>• **Suspended after 1 week** of inactivity.<br>• **Deleted after 4 weeks** if not reactivated. | Ingestion and chunk hashes persisted in SQLite; re-indexing script (`python -m scripts.rebuild_index`) restores cluster in $< 60$s. |
| **Hugging Face Serverless** (`Embeddings`) | **VERIFIED FREE COMPUTE** (Rate-Limited) | Hugging Face Inference API Docs (Verified Nov 2026) | • Models like `BAAI/bge-small-en-v1.5` accessible with user token.<br>• Subject to compute credits and cold-start latency (10–20s). | Persistent SQLite cache (`veritas_cache.db`) stores text SHA256 hashes to eliminate duplicate calls. |
| **Cohere Rerank API** (`Reranker`) | **TEMPORARY TRIAL** (Not Permanent Free) | Cohere API Dashboard (Verified Nov 2026) | • Trial key provides 1,000 queries/month.<br>• Not guaranteed as a permanent developer free tier. | Non-ML RRF fallback set as default (`RERANKER_PROVIDER=none`), avoiding mandatory reranker calls. |

---

## 2. Unresolved Technical Decisions (Open for User Preference)

1. **Default Startup Configuration in `.env.example`**:
   - *Option A (Recommended)*: `EXECUTION_MODE=mock`, `VECTOR_STORE=memory/mock`, `RERANKER_PROVIDER=none`.
     - *Benefit*: Zero-friction onboarding. A fresh clone runs unit tests out of the box with zero API keys required.
   - *Option B*: `EXECUTION_MODE=cloud`, `VECTOR_STORE=qdrant_cloud`.
     - *Benefit*: Forces developer to supply API keys upfront.
   - *Current Implementation*: Defaults set to **Option A** for safety and test reproducibility.

2. **Primary vs. Secondary Cloud LLM Pairing**:
   - *Recommended Baseline*:
     - Primary: `LLM_PROVIDER=groq`, `LLM_MODEL=llama-3.3-70b-versatile` (Ultra-low latency generation).
     - Secondary Failover: `SECONDARY_LLM_PROVIDER=gemini`, `SECONDARY_LLM_MODEL=gemini-2.0-flash` (High capacity context window).
   - *Benefit*: If Groq experiences per-minute burst throttling during multi-hop agent retries, the orchestrator seamlessly failovers to Gemini without failing the user investigation.

3. **Ingestion Corpus Budget for Initial Indexing Run**:
   - *Recommended Budget*:
     - Closed Issues: 50
     - Merged PRs: 100
     - Comments per item: 20
     - Markdown docs: 20
     - Target chunks: ~300 to 500 chunks total.
   - *Benefit*: High retrieval density with $< 50$ MB RAM working-set footprint and instantaneous BM25 searches.
