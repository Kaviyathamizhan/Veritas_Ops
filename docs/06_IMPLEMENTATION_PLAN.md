# 06 --- Implementation Plan

## VeritasOps: Incremental, Cloud-First, Evaluation-Driven Roadmap

**Version:** 1.1 (Cloud-First & Free-Tier Prioritized)  
**Methodology:** Incremental, test-driven, cost-aware development. Local components are verified first before incurring cloud API calls.

---

## Strict Engineering Directives

1. **Zero Local GPU**: Never attempt to run local LLMs or local embedding models. Use cloud APIs exclusively for ML inference.
2. **Local Work First**: Build, normalize, chunk, and verify all data locally on CPU before making remote embedding calls.
3. **Cache All Remote Inference**: Embeddings and model responses must be cached locally to prevent redundant cloud API quota consumption.
4. **No Synthetic Shortcuts**: Never invent GitHub records, citation links, or benchmark performance metrics.
5. **Phase-by-Phase Execution**: Never jump ahead or build monolithic unverified code. Implement only the active phase and verify exit criteria with unit tests.

---

## Phase 0 --- Repository Audit and Selection (COMPLETED)
- **Tasks**: Compared `langchain-ai/langgraph`, `fastapi/fastapi`, `qdrant/qdrant`. Audited cross-reference quality (`Fixes #...` in PRs, PR numbers in release changelogs). Selected `langchain-ai/langgraph`. Verified API limits.
- **Exit Criteria**: Met. Documented in [00_PHASE_0_SELECTION_REPORT.md](file:///d:/VeritasOps/docs/00_PHASE_0_SELECTION_REPORT.md).

---

## Phase 1 --- Project Setup and Configuration (COMPLETED)
- **Tasks**: Initialized Git repository with remote `https://github.com/Kaviyathamizhan/Veritas_Ops.git` on branch `main`. Created Python 3.13 virtual environment. Added `.env.example`, `.gitignore`, `config/settings.py` (Pydantic Settings), structured logging, and verified test harness with `pytest`.
- **Exit Criteria**: Met. 6/6 tests passing, secrets strictly excluded from version control.

---

## Phase 2 --- GitHub Ingestion (COMPLETED)
- **Tasks**: Built robust `GitHubClient` with rate-limit tracking and backoff. Built collectors for Releases, Pull Requests, genuine Issues (filtering out PRs), Commits, and Documentation. Ingested live data from `langchain-ai/langgraph` into `data/raw/` (15 releases, 50 PRs, 25 issues, 25 commits, 10 docs). Generated [manifest.json](file:///d:/VeritasOps/data/raw/manifest.json).
- **Exit Criteria**: Met. 14/14 tests passing. Clean raw JSONL files verified.

---

## Phase 3 --- Normalization, Deduplication, and Chunking (NEXT)
- **Tasks**:
  1. Define Pydantic models for `SourceDocument` and `DocumentChunk` in `src/processing/schemas.py`.
  2. Implement normalization logic mapping raw GitHub releases, PRs, issues, commits, and Markdown documentation into unified `SourceDocument` records.
  3. Extract explicit cross-references (e.g. `Fixes #...`, `(#PR)`) into `DocumentRelationship` records.
  4. Implement stable deduplication by composite ID (`repo:type:id`).
  5. Implement source-aware chunking preserving Markdown headings, issue comments, and code blocks with parent document provenance.
  6. Save output locally to `data/processed/documents.jsonl` and `data/chunks/chunks.jsonl`.
- **Exit Criteria**:
  - Every chunk has a resolvable parent document ID and canonical GitHub URL.
  - Zero cloud API calls consumed.
  - Normalization and chunking tests pass with 100% coverage.

---

## Phase 4 --- Sparse BM25 Indexing & Cloud Embedding Setup
- **Tasks**:
  1. Build a local in-memory/persisted BM25 keyword index over all chunk texts using `rank-bm25`.
  2. Ensure BM25 returns exact `chunk_id` strings identical to the chunking stage.
  3. Implement the `EmbeddingProvider` abstraction with local disk caching (`EmbeddingCacheEntry` in `data/cache/embeddings.jsonl`).
  4. Implement cloud embedding client (Hugging Face Serverless Inference API for `BAAI/bge-small-en-v1.5` or Gemini `text-embedding-004`).
  5. Implement batch embedding generation with rate-limit delays and caching.
  6. Configure Qdrant client: Support **Qdrant Cloud Free Tier** with a seamless local file-based CPU fallback (`QdrantClient(path="data/indexes/qdrant")`) for zero-cost offline development.
  7. Index chunk vectors and metadata into Qdrant collection.
- **Exit Criteria**:
  - Dense and BM25 indices share identical `chunk_id`s.
  - All vectors are cached locally; re-running indexing incurs 0 additional cloud API calls.
  - Index verification script validates vector counts, dimensions, and payload integrity.

---

## Phase 5 --- Gold Benchmark & Baseline Retrieval (Dense, BM25, RRF)
- **Tasks**:
  1. Construct a manually annotated evaluation dataset (`data/evaluation/gold_questions.jsonl`):
     - Category A: Lookup queries (exact identifiers, PR/Issue numbers).
     - Category B: Semantic queries (technical rationale, conceptual questions).
     - Category C: Multi-hop queries (Issue ➔ PR ➔ Release linkages).
     - Category D: Unanswerable queries (features or metrics absent from the repo).
  2. Implement Dense retrieval module querying Qdrant.
  3. Implement Lexical retrieval module querying BM25.
  4. Implement Reciprocal Rank Fusion (RRF) combining dense and BM25 candidate lists.
  5. Compute baseline retrieval metrics: Recall@1, Recall@5, Recall@10, MRR, NDCG.
- **Exit Criteria**:
  - Gold questions are manually verified against authentic GitHub URLs.
  - Baseline retrieval experiments (Dense-only, BM25-only, Hybrid RRF) are reproducible and saved to `data/evaluation/retrieval_baseline.json`.

---

## Phase 6 --- Reranking & Non-ML Fallback
- **Tasks**:
  1. Implement `RerankerProvider` interface.
  2. Integrate cloud-hosted cross-encoder reranker via Hugging Face Inference API or Cohere Rerank API.
  3. Implement **Non-ML RRF Fallback**: If cloud reranking is disabled, rate-limited, or unavailable, rank candidates directly by fused RRF scores without ML overhead.
  4. Benchmark reranking contribution vs. non-reranked hybrid baseline and measure latency/cost overhead.
- **Exit Criteria**:
  - Reranker can be toggled on/off via configuration.
  - Contribution and latency impact are quantitatively documented.

---

## Phase 7 --- Cloud LLM Integration & Grounded Generation
- **Tasks**:
  1. Implement `LLMProvider` abstraction supporting Groq (Llama-3.1-8B-Instant), Google Gemini (1.5 Flash), and Hugging Face Serverless API.
  2. Implement evidence-grounded prompt templates enforcing strict inline citation tags (`[1]`, `[2]`).
  3. Generate structured answers with extracted claims and citation references.
  4. Implement citation validator resolving citation IDs to indexed canonical URLs.
  5. Implement initial evidence-based abstention when context lacks relevant evidence.
  6. Implement quota exhaustion and rate-limit error handling (returning typed `service_limitation` without crashing).
- **Exit Criteria**:
  - Supported questions return answers with 100% resolvable canonical GitHub citations.
  - Unsupported questions abstain cleanly without hallucination.
  - Token counts and latency are recorded for every invocation.

---

## Phase 8 --- LangGraph Agentic Workflow & Claim Verification
- **Tasks**:
  1. Define typed `AgentState` in LangGraph.
  2. Implement `EvidenceGrader` node assessing sufficiency of retrieved evidence for all query facets.
  3. Implement `QueryReformulator` node for targeted re-retrieval when evidence is incomplete.
  4. Enforce strict bounded retry loop ($\le 3$ retrieval attempts).
  5. Implement `ClaimVerifier` node classifying claims as Supported, Contradicted, or Insufficient against source passages.
  6. Implement bounded answer repair or explicit abstention when claims fail verification.
- **Exit Criteria**:
  - Multi-hop questions recover missing evidence through corrective retrieval.
  - Infinite loops impossible; loop terminates within $\le 3$ retries.
  - Verifier performance evaluated against sample ground truth.

---

## Phase 9 --- Full Evaluation & Ablation Study
- **Tasks**:
  1. Execute automated ablation matrix:
     - E1: Dense Retrieval Only
     - E2: BM25 Retrieval Only
     - E3: Hybrid Retrieval (RRF)
     - E4: Hybrid + Cross-Encoder Reranking
     - E5: Hybrid + Reranking + Corrective Retrieval
     - E6: Full System (+ Claim Verification)
     - Control: No-retrieval baseline (testing pretraining hallucination vs. grounded truth)
  2. Measure retrieval metrics (Recall@k, MRR, NDCG), answer metrics (faithfulness, citation accuracy, unsupported claim rate), agent metrics (correction success, abstention accuracy), and operational metrics (latency, token usage, estimated cost).
  3. Publish results in `docs/BENCHMARK_RESULTS.md`.
- **Exit Criteria**:
  - Identical benchmark dataset used across all ablations.
  - Latency, token consumption, and cost transparently documented.

---

## Phase 10 --- FastAPI Service & Minimal Web UI
- **Tasks**:
  1. Implement FastAPI endpoints: `GET /health`, `POST /ask`, `GET /sources/{document_id}`, `POST /admin/index`.
  2. Validate request and response schemas with Pydantic.
  3. Build lightweight web UI (Streamlit or Vanilla HTML/Tailwind) featuring query input, progress indicators, citation cards with GitHub links, and quota alerts.
  4. Deploy to free cloud hosting (Hugging Face Spaces Free CPU Basic Tier or Render).
- **Exit Criteria**:
  - End-to-end investigation runs smoothly through the web UI and REST API.
  - Zero local GPU or heavy dependencies required for deployment.

---

## Phase 11 --- Final Hardening, Testing, and Documentation
- **Tasks**:
  1. End-to-end test suite covering lookup, semantic, multi-hop, unanswerable, rate-limited, and prompt injection test cases.
  2. Package with lightweight Dockerfile.
  3. Finalize README with architectural diagrams, benchmark tables, and clear setup instructions.
- **Exit Criteria**:
  - Clean clone runs out of the box with free API keys.
  - All unit and integration tests pass.
