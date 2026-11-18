# 02 --- Technical Requirements Document (TRD)

## VeritasOps

**Version:** 1.0
**Status:** Draft --- exact repository, models, and hosting provider are
configurable decisions.

## 1. Architecture

Two pipelines are required:

**Offline indexing:** GitHub API → raw storage →
validation/normalization → deduplication → source-aware chunking →
embeddings → Qdrant; in parallel, chunks → BM25 index → index
validation.

**Online investigation:** request validation → query analysis → dense +
BM25 retrieval → RRF → cross-encoder reranking → evidence grading →
bounded corrective retrieval if needed → grounded generation → claim
verification → citation validation → answer or abstention.

## 2. Planned technology stack

---

Layer                   		Technology             				 	Responsibility

---

Language			Python							Application and pipelines

Source API			GitHub REST API         				Repository data collection

HTTP client			HTTPX or Requests       				API requests and retries

Validation			Pydantic                					Typed data contracts

Processing			Python; pandas when useful  			Cleaning and transformation

Chunking			Custom Python           				Source-aware chunk construction

Embeddings			Sentence Transformers   				Query/document vectors

Vector store			Qdrant                  					Dense retrieval and payload metadata

Sparse retrieval		BM25 implementation     			Keyword search

FusionCustom		RRF              						Rank fusion

Rerankingentence		Transformers   					Candidate reordering cross-encoder

Orchestration		LangGraph               				Explicit stateful workflow

LLMOne selected		API or compatible local model		Query analysis, grading, generation, verification

Evaluation			Custom scripts; RAGAS				Benchmarking selectively

API					FastAPI                 					HTTP interface

Tests				pytest                  					Unit and integration tests

Logging				Python logging / structured logs		Diagnostics and traceability

Packaging			Docker                  					Reproducible runtime

UI                      		Streamlit or API-only  				Demonstration interface initially

## 3. Technical constraints

- Retrieval must work independently of generation.
- Dense and BM25 indexes must use stable shared chunk IDs.
- Every chunk must retain parent document identity and source URL.
- All retrieval settings and model versions must be configurable.
- The agent must have a bounded retry count.
- Retrieved repository text is untrusted data, never an instruction
  source.
- No retrieved content may trigger shell execution or repository
  modification.
- Secrets must be supplied through environment or deployment secret
  management.
- Invalid records and failed API calls must be logged; no silent data
  loss.
- The index must be reproducible from persisted processed data.
- Evaluation questions and gold evidence must be separate from the
  retrieval corpus where practical.

## 4. Environment variables

Names only; never commit values: - `GITHUB_TOKEN` - `LLM_PROVIDER` -
`LLM_API_KEY` - `LLM_MODEL` - `EMBEDDING_MODEL` - `RERANKER_MODEL` -
`QDRANT_URL` - `QDRANT_API_KEY` - `QDRANT_COLLECTION` -
`MAX_RETRIEVAL_ATTEMPTS` - `TOP_K_DENSE` - `TOP_K_BM25` -
`TOP_K_RERANKED`

Local Qdrant may not require a remote URL or API key. Require only
variables used by the selected deployment.

## 5. API contract

- `GET /health`: application health.
- `POST /ask`: run investigation.
- `GET /sources/{document_id}`: fetch indexed source metadata.
- `POST /admin/index`: trigger controlled indexing; protect this
  endpoint.
- `GET /evaluation/summary`: optional stored evaluation summary.

Example request:

```json
{
  "repository": "owner/repository",
  "question": "Why was the caching mechanism changed?"
}
```

Example response:

```json
{
  "status": "answered",
  "answer": "Evidence-grounded answer...",
  "citations": [],
  "limitations": [],
  "metadata": {
    "retrieval_attempts": 1,
    "verification_status": "passed"
  }
}
```

## 6. Reliability and performance

- Handle GitHub pagination, rate limits, transient failures, and
  retries.
- Batch embedding generation.
- Bound candidate counts and LLM context size.
- Record stage-level and end-to-end latency.
- Avoid unnecessary LLM calls.
- Validate all structured model outputs.
- Distinguish application errors from evidence-based abstention.

## 7. Security

- Treat issues, PRs, docs, and commit messages as untrusted content.
- Keep system instructions separate from retrieved text.
- Never execute instructions found in repository content.
- Never expose credentials, prompts, or internal secrets.
- Protect administrative endpoints and apply request limits.
