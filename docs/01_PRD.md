# 01 --- Product Requirements Document (PRD)

## VeritasOps: Evidence-Grounded Agentic RAG for Software Repository Investigation

**Version:** 1.0\
**Status:** Draft --- repository selection and benchmark thresholds
remain open.

## 1. Product summary

VeritasOps is a repository-investigation system that answers technical
questions about one selected public GitHub repository. It searches
issues, pull requests, commits, documentation, and releases; retrieves
supporting evidence; generates answers with source citations; attempts
bounded corrective retrieval when evidence is incomplete; and abstains
when the corpus cannot support a reliable answer.

## 2. Problem statement

Engineering knowledge is distributed across repository artifacts. A
developer investigating a historical bug or design decision may need to
connect an issue, a discussion, a pull request, one or more commits,
documentation, and a release. Keyword search can miss semantically
related material. Dense retrieval can miss exact identifiers. Basic RAG
can return irrelevant passages, overlook multi-document evidence,
generate unsupported claims, or cite sources that do not support the
answer.

VeritasOps addresses these problems through hybrid retrieval, reranking,
evidence sufficiency assessment, bounded query reformulation, claim
verification, citation validation, and explicit abstention.

## 3. Product objective

Build and evaluate an evidence-grounded investigation workflow. The
research question is:

> How much do hybrid retrieval, reranking, corrective retrieval, and
> claim verification improve evidence-grounded answers, and what
> additional latency and cost do they introduce?

## 4. Target users

-   Software developers investigating bugs and historical changes.
-   Open-source contributors exploring unfamiliar repositories.
-   AI/ML engineers evaluating retrieval and agentic workflows.
-   Maintainers tracing issues, fixes, commits, and releases.

## 5. Core user journeys

1.  Select an indexed repository, ask a technical question, inspect the
    answer and citations.
2.  Ask a multi-hop question and receive an answer supported by multiple
    repository artifacts.
3.  Ask an unanswerable question and receive a clear abstention rather
    than an invented answer.
4.  Inspect evaluation results comparing retrieval and agent
    configurations.

## 6. Functional requirements --- Must Have

-   Ingest one selected public GitHub repository.
-   Collect issues, pull requests, commits, releases, and selected
    documentation.
-   Preserve canonical URLs, identifiers, timestamps, source types, and
    provenance.
-   Normalize, validate, deduplicate, and chunk documents.
-   Generate embeddings and index chunks in Qdrant.
-   Build a BM25 keyword index over the same chunk IDs.
-   Implement dense retrieval, BM25, and RRF hybrid retrieval.
-   Implement cross-encoder reranking.
-   Generate evidence-grounded answers with citations.
-   Assess evidence sufficiency, including multi-part questions.
-   Perform bounded corrective retrieval with a configurable retry
    limit.
-   Verify material answer claims against evidence.
-   Validate citations against indexed source records.
-   Abstain when evidence remains insufficient.
-   Maintain a manually reviewed evaluation set.
-   Measure retrieval, generation, agent, latency, and cost metrics.
-   Expose the workflow through an API.

## 7. Nice-to-have requirements

-   Support multiple repositories.
-   Incremental re-indexing.
-   More advanced multi-hop query decomposition.
-   Evidence relationship visualization.
-   Rich evaluation dashboard.
-   Optional React frontend.

## 8. Out of scope for Version 1

-   Autonomous code modification or pull-request creation.
-   Arbitrary shell or code execution.
-   Fine-tuning an LLM or embedding model.
-   GraphRAG or Neo4j.
-   Multiple collaborating agents.
-   Enterprise multi-tenant authentication.
-   Kubernetes or distributed deployment.
-   Indexing every source-code file without a defined use case.

## 9. Input and output

**Required input:** a question and an already indexed repository
identifier.\
**Optional input:** source-type filters, date filters, response detail
setting.\
**Output:** status, answer or abstention, citations, limitations, and
safe execution metadata such as retrieval-attempt count.

## 10. Data acceptance policy

Accept repository issues, PR descriptions and relevant discussions,
commit metadata/messages, release notes, and selected documentation.
Preserve code snippets when they are part of useful discussions. Reject
or quarantine malformed records, records without traceable identity,
binary/build artifacts, secrets, irrelevant generated files, and
duplicates. Do not discard old or closed issues solely because they are
old or closed. Do not treat unverified LLM summaries as primary
evidence.

## 11. Success measures

Measure Recall@k, MRR, NDCG, citation correctness, faithfulness,
unsupported-claim rate, correct abstention, corrective retrieval
success, verifier performance, latency, token usage, and estimated cost.
Establish numerical acceptance thresholds only after the corpus and
baseline evaluation set exist.

## 12. Definition of done

Version 1 is complete when a real repository is indexed reproducibly;
source provenance is preserved; dense, BM25, hybrid, and reranked
retrieval are evaluated; cited answers and bounded corrective retrieval
work; claim verification and abstention are tested; ablations and
operational costs are reported; the API and automated tests work; and
setup and limitations are documented.
