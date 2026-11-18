# 06 --- Implementation Plan

## VeritasOps: Incremental, Hybrid Development Roadmap

**Version:** 1.3 (Production-Grade Hybrid Architecture & Realistic Free-Tier Governance)  
**Methodology:** Incremental, test-driven, memory-conscious development. Local components are verified in Mock Mode before incurring cloud API calls.

---

## 1. Hardware Constraints and Resource Management

### 1.1 Development Machine Profile
- **Processor**: Intel Core i5-1235U, 12th Generation (10 cores, 12 threads).
- **RAM**: 8.00 GB installed (~7.69 GB usable). Max additional application RAM target: **1.0 to 2.0 GB (psutil RSS)**.
- **Graphics**: Intel UHD Graphics (128 MB VRAM, integrated, no CUDA).
- **Storage**: 477 GB SSD (~214 GB free).
- **Operating System**: 64-bit Windows 11.

### 1.2 Development Directives
1. **Zero Local GPU**: Never attempt to run local LLMs or local embedding models. Use cloud APIs or Mock Mode.
2. **Streaming JSONL**: Always stream files line-by-line using generators (`yield`). Never load entire corpora into RAM. Pandas allowed for evaluation tables only.
3. **Mock Mode First**: Build and verify state transitions, prompt formatting, citation mapping, and LangGraph routing in Local Mock Mode before calling live cloud endpoints.
4. **Persistent SQLite Caching**: All embeddings, query vectors, LLM completions, and reranker scores are persisted in `data/cache/veritas_cache.db`.
5. **No Mandatory Container Infrastructure**: Docker is strictly optional; standard Windows Python venv is the primary runtime.

---

## Phase 0 --- Repository Audit and Selection (COMPLETED)
- **Tasks**: Compared candidate repositories against cross-reference quality. Selected `langchain-ai/langgraph` due to explicit `Fixes #...` PR annotations and changelog PR enumeration.
- **Exit Criteria**: Met. Documented in [00_PHASE_0_SELECTION_REPORT.md](file:///d:/VeritasOps/docs/00_PHASE_0_SELECTION_REPORT.md).

---

## Phase 1 --- Project Setup and Configuration (COMPLETED)
- **Tasks**: Initialized Git repository on branch `main` (`https://github.com/Kaviyathamizhan/Veritas_Ops.git`). Created Python 3.13 venv. Configured `.env.example`, `.gitignore`, Pydantic Settings, structured logging, and verified pytest harness.
- **Exit Criteria**: Met. 6/6 tests passing, secrets excluded from Git.

---

## Phase 2 --- GitHub Ingestion (COMPLETED)
- **Tasks**: Built robust `GitHubClient` with rate-limit tracking and backoff. Ingested live data from `langchain-ai/langgraph` into `data/raw/` (15 releases, 50 PRs, 25 issues, 25 commits, 10 docs). Generated [manifest.json](file:///d:/VeritasOps/data/raw/manifest.json).
- **Exit Criteria**: Met. 14/14 tests passing. Streaming raw JSONL files verified.

---

## Phase 3 --- Normalization, Deduplication, and Chunking (NEXT)
- **Tasks**:
  1. Define Pydantic models for `SourceDocument` and `DocumentChunk` in `src/processing/schemas.py`.
  2. Implement streaming normalization (`yield SourceDocument`) mapping raw releases, PRs, issues, commits, and Markdown documentation into unified schemas.
  3. Extract explicit cross-references (`Fixes #...`, `(#PR)`) into `DocumentRelationship` records.
  4. Implement stable deduplication by composite ID (`repo:type:id`).
  5. Implement source-aware chunking preserving Markdown headings, issue comments, and code blocks with parent document provenance. Compute `content_sha256` per chunk.
  6. Stream output locally to `data/processed/documents.jsonl` and `data/chunks/chunks.jsonl`.
  7. Measure process RAM usage using `psutil` to confirm working-set RSS $< 300$ MB.
- **Exit Criteria**:
  - Every chunk maps to a parent document ID and canonical GitHub URL.
  - Zero cloud API calls consumed.
  - Peak working-set RAM remains well below 500 MB.
  - Normalization and chunking tests pass with 100% coverage.

---

## Phase 4 --- Sparse BM25 Indexing, SQLite Caching, Mock Mode & Vector Store
- **Tasks**:
  1. Build a local in-memory/persisted BM25 keyword index over all chunk texts using `rank-bm25`. Ensure exact `chunk_id` alignment.
  2. Implement persistent SQLite caching layer (`data/cache/veritas_cache.db`) for embeddings and completions.
  3. Implement `MockEmbeddingProvider` and in-memory mock vector store for zero-cost offline development (`EXECUTION_MODE=mock`).
  4. Implement `EmbeddingProvider` abstraction with caching. Connect to Hugging Face Serverless API (`BAAI/bge-small-en-v1.5`) or Gemini (`text-embedding-004`).
  5. Configure Qdrant client: Support **Qdrant Cloud Free Tier** with a seamless local file-based CPU fallback (`QdrantClient(path="data/indexes/qdrant")`) for zero-cost offline development. Document 1-week suspension / 4-week deletion policy and automated re-index script.
  6. Batch-encode chunks and index vectors respecting `EMBEDDING_BATCH_SIZE=32` and caching.
- **Exit Criteria**:
  - Dense and BM25 indices share identical `chunk_id`s.
  - Local Mock Mode works 100% offline with zero external network access.
  - Re-running indexing with caching incurs 0 additional cloud API calls.
  - RAM working set (psutil RSS) remains $< 500$ MB during indexing.

---

## Phase 5 --- Gold Benchmark & Baseline Retrieval (Dense, BM25, RRF)
- **Tasks**:
  1. Construct manually annotated evaluation dataset (`data/evaluation/gold_questions.jsonl`):
     - Lookup queries (exact identifiers, PR/Issue numbers).
     - Semantic queries (technical rationale, conceptual questions).
     - Multi-hop queries (Issue ➔ PR ➔ Release linkages).
     - Unanswerable queries (features or metrics absent from the repo).
  2. Implement Dense retrieval querying Qdrant (or Mock store).
  3. Implement Lexical retrieval querying BM25.
  4. Implement Reciprocal Rank Fusion (RRF) combining dense and BM25 candidate lists.
  5. Compute baseline retrieval metrics: Recall@K, Precision@K, MRR, nDCG@K.
- **Exit Criteria**:
  - Baseline retrieval experiments (Dense-only, BM25-only, Hybrid RRF) are reproducible and saved to `data/evaluation/retrieval_baseline.json`.
  - Offline retrieval verification passes in Mock Mode.

---

## Phase 6 --- Reranking & Non-ML Fallback
- **Tasks**:
  1. Implement `RerankerProvider` interface.
  2. Integrate cloud-hosted cross-encoder reranker via Hugging Face Inference API or Cohere Rerank API.
  3. Implement **Non-ML RRF Fallback**: If cloud reranking is disabled (`RERANKER_PROVIDER=none`), rank candidates directly by fused RRF scores without ML overhead.
  4. Benchmark reranking contribution vs. non-reranked hybrid baseline and measure latency/cost overhead.
- **Exit Criteria**:
  - Reranker can be toggled on/off via configuration (`RERANKER_PROVIDER=none`).
  - Contribution and latency impact are quantitatively documented.

---

## Phase 7 --- Cloud LLM Integration, Mock LLM & Grounded Generation
- **Tasks**:
  1. Implement `MockLLMProvider` returning deterministic structured answers and claims for offline testing.
  2. Implement `LLMProvider` abstraction supporting Groq (`llama-3.3-70b-versatile`), Google Gemini (`gemini-2.0-flash`), and Hugging Face Serverless API.
  3. Implement secondary provider failover (`SECONDARY_LLM_PROVIDER`) with switch logging.
  4. Implement evidence-grounded prompt templates enforcing strict inline citation tags (`[1]`, `[2]`).
  5. Generate structured answers with extracted claims and citation references.
  6. Implement citation validator resolving citation IDs to indexed canonical URLs.
  7. Implement initial evidence-based abstention when context lacks relevant evidence.
  8. Handle quota exhaustion and rate-limit errors (returning typed `service_limitation` without crashing).
- **Exit Criteria**:
  - Unit tests verify generation and citation parsing in Mock Mode.
  - Supported questions return answers with 100% resolvable canonical GitHub citations in Cloud Mode.
  - Unsupported questions abstain cleanly without hallucination.

---

## Phase 8 --- LangGraph Agentic Workflow & Claim Verification
- **Tasks**:
  1. Define typed `AgentState` in LangGraph (including `execution_mode`, `peak_ram_rss_mb`, token usage).
  2. Implement `EvidenceGrader` node assessing sufficiency of retrieved evidence for all query facets.
  3. Implement `QueryReformulator` node for targeted re-retrieval when evidence is incomplete.
  4. Enforce strict bounded retry loop ($\le 3$ retrieval attempts).
  5. Implement `ClaimVerifier` node classifying claims as Supported, Contradicted, or Insufficient against source passages.
  6. Implement bounded answer repair or explicit abstention when claims fail verification.
- **Exit Criteria**:
  - Multi-hop questions recover missing evidence through corrective retrieval.
  - Infinite loops impossible; loop terminates within $\le 3$ retries.
  - Complete graph verifies end-to-end in Mock Mode and Cloud Mode.

---

## Phase 9 --- Full Evaluation, Ablation Study & Memory Profiling
- **Tasks**:
  1. Execute automated ablation matrix:
     - E1: Dense Retrieval Only
     - E2: BM25 Retrieval Only
     - E3: Hybrid Retrieval (RRF)
     - E4: Hybrid + Cross-Encoder Reranking
     - E5: Hybrid + Reranking + Corrective Retrieval
     - E6: Full System (+ Claim Verification)
     - Control: **No-Retrieval Baseline** (testing pretraining hallucination vs. grounded truth).
  2. Measure:
     - Retrieval: Recall@K, Precision@K, MRR, nDCG@K.
     - Citations: Citation precision, Citation recall.
     - Generation: Answer correctness, Unsupported claim rate.
     - Agent: Abstention precision, Abstention recall.
     - Operations: Peak RAM (psutil RSS MB), Average RAM, Latency (ms), Token usage, Estimated cost ($).
  3. Publish results in `docs/BENCHMARK_RESULTS.md`.
- **Exit Criteria**:
  - Identical benchmark dataset used across all ablations.
  - Peak working-set RAM documented, confirming $\le 2$ GB footprint on the i5-1235U laptop.

---

## Phase 10 --- FastAPI Service & Minimal Web UI
- **Tasks**:
  1. Implement FastAPI endpoints: `GET /health`, `POST /ask`, `GET /sources/{document_id}`, `POST /admin/index`.
  2. Validate request and response schemas with Pydantic.
  3. Build lightweight web UI with **Streamlit** featuring query input, progress indicators, citation cards with GitHub links, configuration dimension pills, and RAM telemetry.
  4. Deploy to free cloud hosting (**Hugging Face Spaces Free CPU Basic Tier: 2 vCPU, 16 GB RAM**).
- **Exit Criteria**:
  - End-to-end investigation runs smoothly through the web UI and REST API.
  - Total process RAM remains $< 500$ MB during active UI use.

---

## Phase 11 --- Final Hardening, Testing, and Documentation
- **Tasks**:
  1. Comprehensive test suite covering lookup, semantic, multi-hop, unanswerable, rate-limited, and prompt injection test cases.
  2. Package with lightweight Dockerfile (optional deployment asset).
  3. Finalize README with architectural diagrams, benchmark tables, and clear setup instructions.
- **Exit Criteria**:
  - Clean clone runs out of the box in Mock Mode with zero external credentials.
  - All unit and integration tests pass natively on Windows.
