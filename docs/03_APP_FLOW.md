# 03 --- Application Flow

## VeritasOps: Investigation Flow & Operational State Transitions

**Version:** 1.3 (Production-Grade Hybrid Architecture & Realistic Free-Tier Governance)  
**Scope:** Lightweight investigation interface and operational workflows under hybrid cloud/local constraints.

---

## 1. Hardware Constraints and Resource Management

### 1.1 Hardware Baseline & Constraints
- **Target Hardware**: Intel Core i5-1235U (10 cores), 8.00 GB RAM (~7.69 GB usable), Intel UHD Graphics (128 MB VRAM), 64-bit Windows 11.
- **Working-Set Memory Budget**: The VeritasOps application processes must operate within **1.0 to 2.0 GB of additional peak working-set memory (RSS)**.
- **Monitoring Tooling**: Process RSS is measured via `psutil.Process().memory_info().rss` throughout the query lifecycle, while `tracemalloc` profiles Python heap allocations.

---

## 2. Orthogonal Modes in the User Flow

The application flow behaves predictably across orthogonal configuration dimensions:

```
                  ┌───────────────────────────────┐
                  │   User Submits Query via UI   │
                  └──────────────┬────────────────┘
                                 │
                   ┌─────────────┴─────────────┐
                   ▼                           ▼
        [EXECUTION_MODE=mock]       [EXECUTION_MODE=cloud]
        • Zero API consumption       • Checks local SQLite Cache first
        • Deterministic fixtures     • If miss: Calls Cloud Embeddings
        • In-Memory Vector Search    • Queries Qdrant Cloud + BM25
        • Pre-verified Responses     • Grounded Generation via Groq/Gemini
                   │                           │
                   └─────────────┬─────────────┘
                                 │
                                 ▼
                  ┌───────────────────────────────┐
                  │ Citation Validation & Render  │
                  │ Displays Answer & Diagnostics │
                  └───────────────────────────────┘
```

- When deployed on Hugging Face Spaces (`DEPLOYMENT_TARGET=cloud`), the UI displays execution mode pills, cloud connectivity indicators, and live telemetry.

---

## 3. Investigation Lifecycle (Detailed Steps)

1. **Client Submission & Input Validation**:
   - Validates question length ($\le 500$ chars) and optional source filters.
2. **Persistent Cache Check (SQLite)**:
   - System computes SHA256 of normalized query text.
   - If identical query and prompt version exist in `data/cache/veritas_cache.db`, cached answer is returned immediately ($< 10$ ms latency, $0$ API tokens).
3. **Hybrid Retrieval**:
   - Dense Branch: Queries Qdrant Cloud (or in-memory mock store).
   - Sparse Branch: Queries local `rank-bm25` index.
   - Fusion: Reciprocal Rank Fusion (RRF) merges top-20 candidates from both branches.
4. **Cloud Reranking (or Non-ML Fallback)**:
   - If `RERANKER_PROVIDER=hosted_provider`: Calls cloud cross-encoder API.
   - If `RERANKER_PROVIDER=none`: Uses fused RRF rank order directly (zero external calls, zero latency penalty).
5. **LangGraph Agent Loop**:
   - **Evidence Grader**: Evaluates whether retrieved evidence covers all query facets. If insufficient and attempts $< 3$, produces reformulated query and re-retrieves.
   - **Grounded Generator**: Prompts cloud LLM (or mock) with strict instructions to cite source tags (`[1]`, `[2]`).
   - **Provider Failover**: If primary LLM (e.g. Groq) encounters an unrecoverable 429 / 5xx error, the orchestrator logs a provider switch event and retries with the configured `SECONDARY_LLM_PROVIDER` (e.g. Gemini).
   - **Claim Verifier**: Validates every material claim as Supported, Contradicted, or Insufficient against cited chunks.
   - **Citation Validator**: Resolves citation IDs against authentic indexed GitHub URLs.
6. **Result Presentation**:
   - Renders grounded answer or explicit abstention.
   - Displays interactive Evidence Cards with direct GitHub links.
   - Surfaces execution diagnostics: Mode (`mock` | `cloud`), RAM usage (RSS MB), Latency breakdown, Token usage, Estimated API cost.

---

## 4. Failure States vs. Abstention (Strict Taxonomy)

| Outcome State | Root Cause | User-Facing Message | Backend Behavior |
| :--- | :--- | :--- | :--- |
| **Abstention (`status: abstained`)** | Corpus lacks evidence to answer the question truthfully | Explains what facts could not be found; displays inspected sources. | Clean exit from agent loop; zero error logs. |
| **Quota Exhausted (`status: quota_exhausted`)** | Cloud API monthly/daily quota reached (HTTP 403/429) | *"Cloud inference quota reached on [Provider]. Reset at [Time] or switch to mock mode."* | Surface service limitation; do NOT attempt local GPU/model execution. |
| **Temporary Rate Limit (`status: rate_limited`)** | Cloud API per-minute rate limit hit (HTTP 429) | *"Request throttled by cloud provider. Auto-retrying in [N]s..."* | Exponential backoff (up to 3 retries); failover to secondary provider if available. |
| **System Error (`status: error`)** | Network disconnect, invalid JSON schema, Qdrant down | *"Technical error encountered. Your question was preserved."* | Log traceback securely (no API keys); preserve question in input box. |

---

## 5. Interaction Safety & Usability Rules

- **Duplicate Submission Guard**: Disable submit button and show spinner while request is in flight.
- **Question Preservation**: If an API error or quota exhaustion occurs, the question remains in the input field.
- **External Provenance Links**: Every citation card opens the authentic GitHub source URL in a new browser tab (`target="_blank" rel="noopener noreferrer"`).
- **RAM Footprint Monitoring**: Process memory (RSS) is displayed in the developer drawer to continuously verify adherence to the 1–2 GB working-set boundary.
