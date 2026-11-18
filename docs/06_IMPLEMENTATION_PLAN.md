# 06 --- Implementation Plan

## VeritasOps

**Version:** 1.0\
**Approach:** Incremental, test-driven, evaluation-first development.

## Development rules

-   Implement one phase at a time.
-   Do not generate the entire application in one coding-agent prompt.
-   Do not invent repository records, metrics, or results.
-   Preserve source provenance.
-   Write tests for each module.
-   Record decisions and configuration.
-   Do not add infrastructure without a demonstrated need.

## Phase 0 --- Repository audit and selection

Tasks: 1. Compare candidate GitHub repositories. 2. Inspect
representative issues, PRs, commits, docs, and releases. 3. Check
cross-reference quality. 4. Check API accessibility, pagination, and
rate limits. 5. Review license and data-use suitability. 6. Select one
repository and record the selection rationale.

Exit criteria: - Repository is selected based on evidence quality. - A
small sample demonstrates useful source records and traceable
relationships. - Scope and collection limits are documented.

## Phase 1 --- Project setup

Tasks: - Initialize Git repository. - Create Python virtual
environment. - Add project structure and configuration. - Add
`.env.example` and `.gitignore`. - Configure logging and pytest.

Exit criteria: - Clean environment installs dependencies. - Secrets are
excluded from version control. - Basic test passes.

## Phase 2 --- GitHub ingestion

Tasks: - Implement API client. - Implement issues, PRs, commits,
releases, and documentation collectors. - Handle pagination, rate
limits, retries, and partial failures. - Save raw responses. - Record
ingestion manifest and counts.

Exit criteria: - Repeatable ingestion produces raw files. - Failed
records are logged. - No silent pagination truncation.

## Phase 3 --- Normalization and chunking

Tasks: - Define Pydantic source schemas. - Normalize source types. -
Deduplicate using stable identifiers. - Preserve Markdown/code where
useful. - Implement source-aware chunking. - Save processed documents
and chunks.

Exit criteria: - Every chunk maps to a parent document and canonical
source. - Validation and deduplication tests pass.

## Phase 4 --- Embeddings and indexing

Tasks: - Select and record embedding model. - Batch-encode chunks. -
Create Qdrant collection. - Persist vectors and metadata. - Build BM25
index over identical chunk IDs. - Add index validation and rebuild
scripts.

Exit criteria: - Index can be rebuilt from processed data. - Dense and
BM25 retrieval return resolvable chunk IDs.

## Phase 5 --- Gold evaluation set and retrieval baseline

Tasks: - Create lookup, semantic, multi-hop, and unanswerable
questions. - Manually verify gold evidence. - Implement dense
retrieval. - Implement BM25. - Implement RRF. - Calculate Recall@k, MRR,
NDCG, and relevant precision metrics.

Exit criteria: - Benchmark annotations are reviewed. - Baseline results
are reproducible and saved.

## Phase 6 --- Reranking

Tasks: - Select cross-encoder. - Rerank hybrid candidates. - Tune
candidate count and final context count. - Measure ranking metrics and
latency.

Exit criteria: - Reranker can be enabled/disabled. - Its contribution
and latency cost are reported.

## Phase 7 --- Baseline grounded RAG

Tasks: - Integrate one LLM. - Define evidence-grounded prompt. -
Generate structured answers and claims. - Attach citations. - Validate
citation IDs and URLs. - Implement initial abstention behavior.

Exit criteria: - Supported questions return cited answers. - Unsupported
questions do not receive fabricated facts. - Provider errors are
distinct from abstention.

## Phase 8 --- Agentic corrective retrieval

Tasks: - Define typed LangGraph state. - Implement evidence grader. -
Implement query reformulation. - Add bounded retry loop (initial
maximum: three attempts, configurable). - Implement claim
verification. - Add bounded answer repair or abstention. - Validate
grader and verifier on manually reviewed examples.

Exit criteria: - Missing evidence can trigger targeted retrieval. - Loop
terminates within configured bounds. - Verification and abstention
behavior are measurable.

## Phase 9 --- Evaluation and ablation

Experiments: - Dense only. - BM25 only. - Hybrid RRF. - Hybrid plus
reranker. - Hybrid plus reranker plus corrective retrieval. - Previous
configuration plus claim verification. - No-retrieval control on a
selected subset.

Measure: - Retrieval: Recall@k, MRR, NDCG. - Answer: faithfulness,
relevance, citation correctness, unsupported-claim rate. - Agent:
correction success, unnecessary retries, grader/verifier performance,
correct abstention. - Operations: latency, tokens, estimated cost.

Exit criteria: - Same benchmark and corpus version used for
comparisons. - Failure cases are documented. - No unsubstantiated
performance claims.

## Phase 10 --- API and minimal interface

Tasks: - Implement `/health`, `/ask`, `/sources/{document_id}`. - Add
protected indexing/admin endpoint if needed. - Validate
requests/responses. - Build Streamlit UI or API-only demo. - Display
citations, limitations, loading, and error states.

Exit criteria: - User can complete an investigation end to end. - Errors
are clear and do not leak secrets.

## Phase 11 --- Testing, packaging, and deployment

Tasks: - Add unit, integration, and end-to-end tests. - Test prompt
injection in retrieved content. - Add Dockerfile. - Document environment
setup. - Deploy to a suitable host after checking resource and cost
constraints. - Publish README, architecture, benchmark methodology,
results, and limitations.

Exit criteria: - Clean setup and deployment instructions work. - Core
workflow tests pass. - Secrets are protected. - Results are
reproducible.

## Final definition of done

The project is not complete merely because a chatbot responds. It is
complete when ingestion is reproducible, citations are traceable,
retrieval methods are benchmarked, corrective retrieval is bounded,
verification and abstention are evaluated, ablations and costs are
reported, and the application is tested and documented.
