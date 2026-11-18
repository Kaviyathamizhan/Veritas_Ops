# 03 --- Application Flow

## VeritasOps: Investigation Flow & State Transitions

**Version:** 1.1 (Cloud-First & Quota-Aware)  
**Scope:** Lightweight investigation interface and operational workflows under cloud free-tier constraints.

---

## 1. Primary Screens & States

### Screen A: Repository Status & Selection
- Display indexed repository (`langchain-ai/langgraph`).
- Show corpus statistics: number of ingested releases, pull requests, issues, commits, and documentation chunks.
- Show Cloud Provider Health:
  - Vector DB connectivity (Qdrant Cloud status).
  - Cloud LLM provider status (Active / Quota Remaining).
  - Cloud Embedding provider status.
- Disable query submission if repository index or primary cloud inference is unavailable.

### Screen B: Investigation Workspace
- **Input Area**: Question box, optional filters (source-type filters: issue, PR, commit, release, doc).
- **Execution Bar**: Multi-stage progress indicators:
  1. *Analyzing query...*
  2. *Retrieving evidence (Dense + BM25)...*
  3. *Evaluating evidence sufficiency...*
  4. *Generating grounded answer...*
  5. *Verifying claims & citations...*
- **Result Area**:
  - Evidence-grounded answer or explicit abstention.
  - Interactive Citation Cards with canonical external GitHub links.
  - Documented Limitations (facts missing or unverified).
- **Metadata Sidebar / Drawer**:
  - Retrieval attempts ($1 \dots 3$).
  - Cloud provider used (`groq`, `gemini`, `huggingface`).
  - Stage latencies (Retrieval ms, Reranking ms, Generation ms).
  - Token usage & estimated cost ($0.000).

### Screen C: Evidence Inspector Drawer
- Full text excerpt of the retrieved passage.
- Source Type badge (Issue, Pull Request, Commit, Release, Documentation).
- Identifier (e.g. Issue `#9689`, PR `#9693`, Release `1.2.21`, SHA `c0ffee`).
- Canonical external GitHub URL.
- Retrieval scores: Dense similarity, BM25 rank, and RRF/Reranker score clearly labeled as *retrieval relevance*, not *factual truth*.

### Screen D: Cloud Service Limitation / Quota Alert (Overlay/Banner)
- Rendered when cloud inference quotas are reached (HTTP 429 / 403 quota exhaustion).
- Clearly explains the quota status and gives retry timestamp or provider switch instruction.

---

## 2. Core User Journey: Answered Investigation

1. **User Query**: User submits: *"Which issue motivated the tool injection fix, and which PR resolved it?"*
2. **Client Validation**: UI checks question length (non-empty, $\le 500$ chars).
3. **Dispatch**: Submits `POST /ask`.
4. **Backend Pipeline**:
   - Query analyzed via rule classifier or cloud LLM.
   - Cloud embedding generated for query (or retrieved from cache).
   - Dense retrieval against Qdrant + Lexical retrieval via local BM25 executed in parallel.
   - Candidates merged via Reciprocal Rank Fusion (RRF).
   - Cloud cross-encoder reranks candidates (or fallback to pure RRF if disabled).
   - Evidence Grader checks coverage. If sufficient, proceeds to generation.
   - Cloud LLM generates answer strictly citing retrieved chunk IDs.
   - Claim verifier validates claims against passage text.
   - Citation validator ensures every citation ID resolves to a real indexed record and canonical URL.
5. **Presentation**: UI renders the answer, verified citations, and execution metrics.

---

## 3. Unanswerable Journey: Evidence-Based Abstention

1. **User Query**: User asks: *"What exact latency reduction was measured for this PR?"*
2. **Retrieval**: Retrieval identifies relevant PR and issue discussions, but no benchmark numbers exist in the corpus.
3. **Evidence Grader**: Detects missing metric evidence.
4. **Corrective Loop**: Generates reformulated query searching specifically for performance numbers. Re-retrieves.
5. **Termination**: Retry bound reached ($\le 3$ attempts); evidence remains absent.
6. **Abstention Generation**: Backend returns `status: abstained`.
7. **Presentation**: UI clearly states: *"The repository does not contain verified performance benchmark measurements for this change."* UI lists the inspected PRs/issues so the user knows what was verified.

---

## 4. Failure States vs. Abstention (Strict Taxonomy)

VeritasOps strictly separates four distinct categories of non-standard outcomes:

| Outcome State | Root Cause | User-Facing Message | Backend Behavior |
| :--- | :--- | :--- | :--- |
| **Abstention (`status: abstained`)** | Corpus lacks evidence to answer the question truthfully | Explains what facts could not be found; displays inspected sources. | Clean exit from agent loop; zero error logs. |
| **Quota Exhausted (`status: quota_exhausted`)** | Cloud API monthly/daily quota reached (HTTP 403/429) | *"Cloud inference quota reached on [Provider]. Reset at [Time] or configure secondary provider."* | Surface service limitation; do NOT attempt local GPU/model execution. |
| **Temporary Rate Limit (`status: rate_limited`)** | Cloud API per-minute rate limit hit (HTTP 429) | *"Request throttled by cloud provider. Auto-retrying in [N]s..."* | Exponential backoff (up to 3 retries); fail gracefully if exceeded. |
| **System Error (`status: error`)** | Network disconnect, invalid JSON schema, Qdrant down | *"Technical error encountered. Your question was preserved."* | Log traceback securely (no API keys); preserve question in input box. |

---

## 5. Interaction Safety & Usability Rules

- **Duplicate Submission Guard**: Disable submit button and show spinner while request is in flight.
- **Question Preservation**: If an API error or quota exhaustion occurs, the question remains in the input field so the user never loses their query.
- **External Provenance Links**: Every citation card opens the authentic GitHub source URL in a new browser tab (`target="_blank" rel="noopener noreferrer"`).
- **Cost Transparency**: Every response surfaces token usage and estimated API cost.
