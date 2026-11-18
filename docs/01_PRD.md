# 01 --- Product Requirements Document (PRD)

## VeritasOps: Evidence-Grounded Agentic RAG for Software Repository Investigation

**Version:** 1.1 (Cloud-First & Free-Tier Optimized)  
**Status:** Approved Specification  

---

## 1. Product Summary

VeritasOps is a specialized repository-investigation system that answers technical questions about one selected public GitHub repository (`langchain-ai/langgraph`). It searches issues, pull requests, commits, documentation, and releases; retrieves supporting evidence; generates answers with source citations; attempts bounded corrective retrieval when evidence is incomplete; and explicitly abstains when the corpus cannot support a reliable answer.

The system is engineered under strict **cloud-first, free-tier-first, and zero-GPU local constraints**. All machine learning inference (embeddings, LLM generation, and reranking) is delegated to cloud inference APIs operating within free tiers, while local execution is strictly restricted to lightweight CPU operations (data ingestion, chunking, BM25 keyword search, reciprocal rank fusion, orchestration, and evaluation).

---

## 2. Problem Statement

Engineering knowledge is distributed across repository artifacts. A developer investigating a historical bug, regression, or architectural decision must connect issues, discussions, pull requests, commits, documentation, and releases. Keyword search misses semantically related material. Dense vector retrieval misses exact identifiers. Standard RAG overlooks cross-document provenance, hallucinates unsupported claims, cites irrelevant sources, and fails to recognize when retrieval has failed.

VeritasOps resolves these problems through hybrid retrieval (Dense + BM25), Reciprocal Rank Fusion (RRF), cloud-based cross-encoder reranking (with non-ML RRF fallback), evidence sufficiency assessment, bounded corrective retrieval, claim verification, citation validation, and explicit abstention.

---

## 3. Hardware & Cost Constraints (Critical)

1. **Zero Local GPU Requirement**: The user workstation is a standard laptop without high-performance computing or dedicated GPUs. Local execution must never run local LLMs (e.g. Ollama, llama.cpp), local Sentence Transformers embedding models, or local cross-encoder models.
2. **Cloud-First ML Inference**: Embedding generation, LLM reasoning, and cross-encoder reranking must execute via managed cloud APIs (e.g., Hugging Face Serverless Inference API, Groq Free Tier, Google Gemini Free Tier, Cohere Free Tier).
3. **Strict Free-Tier Cost Optimization**: Every component must prioritize permanently free open-source tools or generous free cloud tiers. No mandatory paid subscriptions or credit-card-gated services are required.
4. **Quota-Aware Execution**: The system must track token usage, estimate API costs, cache remote responses, and handle cloud API rate limits and quota exhaustions gracefully without crashing or silently falling back to unviable local models.

---

## 4. Product Objective & Research Question

Build and empirically evaluate an evidence-grounded investigation workflow under real-world cloud API constraints:

> *How much do hybrid retrieval, reranking, corrective retrieval, and claim verification improve evidence-grounded answers over software repositories, and what additional latency and cost do they introduce when operating over cloud inference APIs?*

---

## 5. Target Users

- **Software Developers & Maintainers**: Investigating historical bugs, regressions, and design decisions across issues, PRs, and commits.
- **Open-Source Contributors**: Exploring unfamiliar repositories with verified citations.
- **AI/ML Engineers**: Evaluating retrieval quality, agentic loops, faithfulness, and cost-latency trade-offs in RAG architectures.

---

## 6. Core User Journeys

1. **Standard Technical Investigation**: Select indexed repository, submit a question, receive a cited answer with clickable GitHub source links, view execution metadata (retrieval attempts, cloud provider used, latency, token count).
2. **Multi-Hop Investigation**: Submit a complex question connecting an issue, a fixing PR, commit details, and the release version that delivered the fix.
3. **Evidence-Based Abstention**: Submit an unanswerable question (e.g., missing metrics). The system performs bounded corrective retrieval, detects that evidence is missing, and explicitly abstains rather than hallucinating an answer.
4. **Graceful Quota / Service Limitation**: If cloud inference quotas are exhausted or rate limits are reached, the system clearly informs the user of provider limits and retry windows, differentiating service limitations from evidence abstention or technical errors.
5. **Evaluation Inspection**: Inspect benchmark metrics (Recall@k, MRR, NDCG, citation correctness, faithfulness, unsupported claim rate) comparing retrieval and agent configurations.

---

## 7. Functional Requirements --- Must Have

- **Repository Ingestion**: Ingest `langchain-ai/langgraph` issues, pull requests, commits, releases, and documentation via GitHub REST API with pagination and rate-limit handling.
- **Provenance Preservation**: Retain canonical URLs, source types, IDs, timestamps, and parent document relationships end to end.
- **Normalization & Deduplication**: Normalize raw data into typed `SourceDocument` schemas with stable identifiers (`repo:type:id`).
- **Source-Aware Chunking**: Segment documents respecting Markdown headings, issue sections, and code snippets into `DocumentChunk` records.
- **Remote Cloud Embedding**: Generate vector embeddings via a free cloud inference API with local disk caching to prevent duplicate API spend.
- **Dual Indexing**:
  - Store vectors and metadata in a managed vector database (Qdrant Cloud Free Tier or lightweight local CPU file-storage fallback).
  - Store BM25 keyword index over **identical chunk IDs** locally via CPU.
- **Hybrid Retrieval & Fusion**: Dense semantic search + BM25 keyword search fused via Reciprocal Rank Fusion (RRF).
- **Reranking**: Cloud-hosted cross-encoder reranker with an automatic, non-ML RRF fallback when reranker API is unavailable.
- **Evidence Sufficiency Grading**: Assess whether retrieved evidence satisfies all facets of the query before generation.
- **Bounded Corrective Retrieval**: Maximum of 3 retrieval attempts with targeted query reformulation when evidence is incomplete.
- **Grounded Answer Generation**: Cloud LLM generates answers strictly grounded in retrieved evidence with inline citations.
- **Claim Verification**: Verify material answer claims against cited evidence chunks (classifying as Supported, Contradicted, or Insufficient).
- **Citation Validation**: Validate every citation against existing indexed source records and canonical GitHub URLs.
- **Explicit Abstention**: Abstain when required evidence cannot be retrieved, clearly stating which facts could not be established.
- **Cost & Latency Tracking**: Record stage-level latency, prompt/completion tokens, and estimated cost for every query.
- **Evaluation & Ablation Framework**: Reproducible benchmark measuring retrieval, answer quality, agent loops, and cost.
- **HTTP API & Minimal UI**: Expose workflow via FastAPI and demonstrate with a lightweight interface (Streamlit or Hugging Face Spaces).

---

## 8. Out of Scope for Version 1

- Local GPU inference, local LLM execution (Ollama/vLLM), or fine-tuning models.
- GraphRAG, Neo4j, or multi-agent swarms.
- Autonomous repository modification or shell execution.
- Ingestion of full source-code trees without targeted necessity.
- Paid enterprise cloud infrastructure (e.g. AWS Bedrock, Azure OpenAI enterprise instances, paid Pinecone).
- Multi-tenant user authentication or complex RBAC.

---

## 9. Data Acceptance Policy

- **Accepted**: Genuine issues, PR descriptions and discussion context, commit metadata and commit messages, release notes/changelogs, and Markdown documentation.
- **Rejected/Quarantined**: PR records returned via the issue API endpoint (deduplicated), records without traceable provenance, binary/build files, secrets/credentials, and unverified synthetic LLM summaries.
- **Historical Content**: Closed or older issues/PRs are preserved to maintain engineering history.

---

## 10. Success Measures & Acceptance Criteria

- **Retrieval Metrics**: Recall@1, Recall@5, Recall@10, MRR, NDCG across lookup, semantic, and multi-hop queries.
- **Answer Quality**: Faithfulness, citation correctness (100% resolvable canonical URLs), unsupported-claim rate near zero.
- **Agent Reliability**: Bounded loop termination (100% within $\le 3$ retries), correct abstention on unanswerable benchmark questions.
- **Operational Feasibility**: Zero cost for local hardware, operation within free-tier API quotas, average query latency documented.

---

## 11. Definition of Done

Version 1 is complete when:
1. Ingestion of `langchain-ai/langgraph` is reproducible and verified in raw JSONL.
2. Embeddings are generated remotely via cloud API and cached locally to prevent redundant costs.
3. Dense (Qdrant Cloud/local fallback) and BM25 indices share identical chunk IDs.
4. Hybrid retrieval, RRF, reranking (with RRF fallback), and bounded corrective retrieval function reliably.
5. Evidence-grounded generation, claim verification, citation validation, and abstention are tested on a gold benchmark.
6. Quota exhaustion and rate limits are handled gracefully without technical crashes.
7. Ablation studies and operational costs are published.
8. FastAPI endpoints and test harness pass with complete test coverage.
