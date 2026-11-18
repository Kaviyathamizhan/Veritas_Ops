# 03 --- Application Flow

## VeritasOps: Investigation Flow & State Transitions

**Version:** 1.2 (Hybrid Architecture & Resource-Conscious Flow)  
**Scope:** Lightweight investigation interface and operational workflows under hybrid cloud/local constraints.

---

## 1. Hardware Constraints and Resource Management

### 1.1 Hardware Baseline & Constraints
- **Target Hardware**: Intel Core i5-1235U (10 cores), 8 GB RAM (~7.69 GB usable), Intel UHD Graphics (128 MB VRAM), 64-bit Windows.
- **Resource Boundary**: The application workflow must execute with **$\le 1.0\dots2.0$ GB of additional local RAM**.
- **No Heavy Background Daemons**: No local container runtime (Docker Desktop) or local database servers running in the background. State flows must not buffer large multi-megabyte payloads in memory.

---

## 2. Primary Screens & Operational States

### Screen A: Repository Status & Selection
- Display target repository (`langchain-ai/langgraph`).
- Show corpus statistics: number of ingested releases, pull requests, issues, commits, and documentation chunks.
- Show **Execution Mode Badge**:
  - `[MODE: LOCAL MOCK]` (Deterministic test execution, 0 API cost, works fully offline)
  - `[MODE: CLOUD INFERENCE]` (Live query execution with Groq/Gemini/HF and Qdrant Cloud)
  - `[MODE: CLOUD DEPLOYMENT]` (Hosted public demo on Hugging Face Spaces)
- Show Cloud Provider Health:
  - Vector DB: `Qdrant Cloud: Connected` (or `Local CPU Storage: Active`)
  - LLM Provider: `Groq (Llama-3.1-8B)` / `Gemini (1.5 Flash)` / `Mock LLM`
  - Embedding Provider: `HF Serverless (BGE-Small)` / `Mock Embeddings`
- Disable query submission if repository index or primary inference is unavailable.

### Screen B: Investigation Workspace
- **Input Area**: Single question input box, optional source-type filter chips (`[Issues]`, `[PRs]`, `[Commits]`, `[Releases]`, `[Docs]`).
- **Execution Bar**: Multi-stage progress indicators:
  1. *Analyzing query...*
  2. *Retrieving evidence (Dense + BM25 in parallel)...*
  3. *Evaluating evidence sufficiency...*
  4. *Generating grounded answer...*
  5. *Verifying claims & citations...*
- **Result Area**:
  - Evidence-grounded answer or explicit abstention.
  - Interactive Citation Cards with canonical external GitHub links.
  - Documented Limitations (facts missing or unverified).
- **Diagnostics Sidebar / Drawer**:
  - Execution Mode (`mock` | `cloud` | `deployment`).
  - Retrieval attempts ($1 \dots 3$).
  - Stage latencies (Retrieval ms, Reranking ms, Generation ms).
  - Token usage & estimated cost ($0.000 for free tiers / mock).
  - Real-time process RAM usage (RSS MB).

### Screen C: Evidence Inspector Drawer
- Full text excerpt of the retrieved passage.
- Source Type badge (`[ISSUE #123]`, `[PR #456]`, `[COMMIT abc1234]`, `[RELEASE v1.2]`, `[DOC]`).
- Canonical external GitHub URL.
- Retrieval scores: Dense similarity, BM25 rank, and RRF/Reranker score clearly labeled as *retrieval relevance*, not *factual truth*.

### Screen D: Cloud Service Limitation / Quota Alert (Overlay/Banner)
- Rendered when cloud inference quotas are reached (HTTP 429 / 403 quota exhaustion).
- Clearly explains provider limits, reset window, or provides instructions to switch to `EXECUTION_MODE=mock` for testing.

---

## 3. Workflow Journeys by Execution Mode

### Journey 1: Local Mock Mode (`EXECUTION_MODE=mock`)
1. User enters a test query (e.g. *"Which PR fixed issue #9689?"*).
2. Query classifier categorizes query deterministically.
3. Mock embeddings retrieve pre-indexed sample chunks; local `rank-bm25` searches local tokens.
4. RRF merges candidate lists.
5. Mock LLM returns pre-packaged, verified grounded text and structured claims.
6. Citation validator verifies canonical URLs against local chunk fixtures.
7. Result renders instantly with **zero API consumption**, zero internet dependency, and minimal RAM (<250 MB).

### Journey 2: Cloud Inference Mode (`EXECUTION_MODE=cloud`)
1. User submits real technical question.
2. Cloud embedding API generates vector for query (or pulls from local SHA256 cache).
3. Qdrant Cloud executes dense vector search; local BM25 executes lexical search in parallel.
4. Candidates fused via Reciprocal Rank Fusion (RRF).
5. Cloud cross-encoder reranks candidates (or fallback to pure RRF if disabled).
6. Evidence Grader checks coverage. If insufficient and retries $<3$, reformulates query and re-retrieves.
7. Cloud LLM generates answer strictly citing retrieved chunk IDs.
8. Claim verifier validates claims against passage text.
9. Citation validator ensures every citation ID resolves to an authentic GitHub URL.
10. Result renders with live latency, token counts, and memory telemetry.

---

## 4. Failure States vs. Abstention (Strict Taxonomy)

| Outcome State | Root Cause | User-Facing Message | Backend Behavior |
| :--- | :--- | :--- | :--- |
| **Abstention (`status: abstained`)** | Corpus lacks evidence to answer the question truthfully | Explains what facts could not be found; displays inspected sources. | Clean exit from agent loop; zero error logs. |
| **Quota Exhausted (`status: quota_exhausted`)** | Cloud API monthly/daily quota reached (HTTP 403/429) | *"Cloud inference quota reached on [Provider]. Reset at [Time] or switch to mock mode."* | Surface service limitation; do NOT attempt local GPU/model execution. |
| **Temporary Rate Limit (`status: rate_limited`)** | Cloud API per-minute rate limit hit (HTTP 429) | *"Request throttled by cloud provider. Auto-retrying in [N]s..."* | Exponential backoff (up to 3 retries); fail gracefully if exceeded. |
| **System Error (`status: error`)** | Network disconnect, invalid JSON schema, Qdrant down | *"Technical error encountered. Your question was preserved."* | Log traceback securely (no API keys); preserve question in input box. |

---

## 5. Interaction Safety & Usability Rules

- **Duplicate Submission Guard**: Disable submit button and show spinner while request is in flight.
- **Question Preservation**: If an API error or quota exhaustion occurs, the question remains in the input field.
- **External Provenance Links**: Every citation card opens the authentic GitHub source URL in a new browser tab (`target="_blank" rel="noopener noreferrer"`).
- **RAM Footprint Monitoring**: UI diagnostic drawer surfaces memory consumption for developers during evaluation.
