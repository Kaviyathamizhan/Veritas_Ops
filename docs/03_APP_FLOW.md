# 03 --- Application Flow

## VeritasOps

**Version:** 1.0\
**Scope:** Minimal investigation UI; evaluation dashboard may follow
after the core workflow works.

## 1. Screens

### A. Repository selection / home

-   Show available indexed repository.
-   Show indexing status and corpus statistics.
-   Allow user to select a repository.
-   Disable investigation if the repository is not ready.

### B. Investigation

-   Question input.
-   Optional source-type/date filters.
-   Submit action.
-   Loading/progress state.
-   Answer or abstention.
-   Citations and limitations.

### C. Evidence inspection

-   Source title and type.
-   Issue/PR/commit/release identifier.
-   Retrieved passage.
-   Original canonical URL.
-   Parent document and relevant metadata.
-   Retrieval/reranker scores only when clearly labeled as scores, not
    truth values.

### D. Evaluation dashboard (later milestone)

-   Retrieval metrics by configuration and question category.
-   Generation and citation metrics.
-   Abstention and verifier results.
-   Latency and token/cost information.
-   Failure examples and experiment identifiers.

## 2. Primary user journey

1.  User opens application.
2.  User selects an indexed repository.
3.  User enters a technical question.
4.  Client validates that the question is not empty.
5.  Client submits `POST /ask`.
6.  UI displays a loading state.
7.  Backend runs query analysis, retrieval, reranking, evidence grading,
    optional correction, generation, verification, and citation
    validation.
8.  UI displays answer or abstention.
9.  User opens citations to inspect original GitHub sources.

## 3. Unanswerable journey

1.  User submits question.
2.  Retrieval finds incomplete evidence.
3.  Agent performs bounded corrective retrieval.
4.  Evidence remains insufficient or retry limit is reached.
5.  Backend returns `status: abstained`.
6.  UI explains which requested information could not be established and
    may show relevant evidence found.

## 4. Error states

Distinguish these from abstention: - Repository not indexed. - Invalid
request. - GitHub ingestion/API failure. - Qdrant unavailable. -
Embedding failure. - LLM provider timeout/error. - Invalid structured
LLM output. - Internal server error.

Show a useful message without exposing stack traces, API keys, or
secrets.

## 5. Navigation

Keep navigation simple: - Home / Repositories. - Investigate. - Evidence
details. - Evaluation (when implemented).

No authentication flow is required for the initial local demonstration.
Add authentication only if a concrete deployment requirement demands it.

## 6. Interaction requirements

-   Disable duplicate submission while a request is running.
-   Show a clear loading state.
-   Preserve the question if a request fails.
-   Make citations clickable and visually distinct.
-   Display limitations prominently.
-   Do not present a technical failure as an evidence-based refusal.
