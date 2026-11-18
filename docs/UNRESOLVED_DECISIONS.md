# VeritasOps: Unresolved Technical Decisions & Unverified Assumptions

**Document Version:** 1.2  
**Date:** 2026-11-18  
**Status:** Open for User Review & Explicit Choice  

---

## 1. Unverified Free-Tier Cloud Assumptions

The following items are based on documented vendor specifications and will be validated live during Phase 4 and Phase 7:

| Item | Service / Provider | Documented Free Limit | Risk / Assumption | Verification Plan |
| :--- | :--- | :--- | :--- | :--- |
| **HF Serverless Embedding API** | Hugging Face (`BAAI/bge-small-en-v1.5`) | Free with Community user token | Cold-start latency (10–20s on first call); rate limits on rapid batch requests. | Implement batching ($\le 32$ items/batch) with 1s sleep and local disk caching. Fallback: Google Gemini `text-embedding-004`. |
| **Groq Free Tier Quota** | Groq (`llama-3.1-8b-instant`) | 30 RPM, 14,400 Requests/Day | High throughput, but per-minute spikes during rapid agent loops may trigger HTTP 429. | Verify with simple prompt. Implement exponential backoff in `GroqProvider`. |
| **Gemini 1.5 Flash Free Tier** | Google AI Studio | 15 RPM, 1M TPM, 1,500 Requests/Day | Requires Google account API key. Subject to geographic availability. | Verify availability and use as secondary or primary LLM option. |
| **Qdrant Cloud Free Tier** | Qdrant Cloud | 1 cluster, 1 GB RAM, 0.5 CPU, free forever | Inactivity suspension policy if not queried for several months. | Test cluster creation and token connectivity. Local file-based fallback (`QdrantClient(path=...)`) is already built-in. |
| **Cohere Rerank Free Trial** | Cohere | 1,000 queries/month | Trial key may expire or have usage boundaries. | Non-ML RRF fallback is already architected to completely eliminate reranker dependency if desired. |

---

## 2. Unresolved Technical Decisions (User Guidance Welcomed)

1. **Default Startup Execution Mode**:
   - *Option A (Recommended)*: **`EXECUTION_MODE=mock`** — Default out-of-the-box mode so a fresh clone runs tests immediately without needing any API keys.
   - *Option B*: **`EXECUTION_MODE=cloud`** — Default expects user to fill `.env` with Groq/Gemini and HF keys.
   - *Current Stance*: Default set to `mock` for zero-friction setup and tests; easily toggled to `cloud` in `.env`.

2. **Primary Cloud LLM Choice**:
   - *Option A (Recommended)*: **Groq (`llama-3.1-8b-instant`)** — Extremely fast generation (<1s latency), generous 14.4k requests/day free tier.
   - *Option B*: **Google Gemini (`gemini-1.5-flash`)** — Massive context window (1M tokens), generous 1,500 RPD free tier.
   - *Current Stance*: Both supported via `LLMProvider`. Default set to `groq`.

3. **Cloud Reranker vs. Non-ML RRF Fallback as Baseline**:
   - *Option A (Recommended)*: **Use Non-ML RRF Fallback as standard default** (`RERANKER_PROVIDER=none`), enabling cloud reranker only during ablation study Phase 9. This ensures 100% of standard queries use zero reranker API quota.
   - *Option B*: Use Cohere Rerank API or HF cross-encoder for all queries.
   - *Current Stance*: Default set to `none` (pure RRF ranking) to maximize reliability and preserve free quotas.
