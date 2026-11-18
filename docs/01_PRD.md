# 01 --- Product Requirements Document (PRD)

## VeritasOps: Evidence-Grounded Agentic RAG for Software Repository Investigation

**Version:** 1.2 (Hybrid Development Architecture & Resource-Constrained Optimization)  
**Status:** Approved Specification  

---

## 1. Product Summary

VeritasOps is an evidence-grounded repository-investigation system that answers technical questions about a target open-source repository (`langchain-ai/langgraph`). It indexes engineering artifacts across issues, pull requests, commits, documentation, and releases; retrieves supporting evidence; synthesizes answers with verifiable citations; performs bounded corrective retrieval when evidence is incomplete; and explicitly abstains when the corpus cannot support a reliable conclusion.

The system is engineered as a **Hybrid Development Architecture** designed specifically for a resource-constrained developer workstation (8 GB RAM, integrated graphics, zero GPU). All heavy machine learning inference (embeddings, LLM reasoning, cross-encoder reranking) is delegated to cloud inference APIs (or simulated locally in zero-cost Mock Mode), while local workstation execution is strictly confined to lightweight, streaming, memory-conscious CPU operations.

---

## 2. Hardware Constraints and Resource Management

### 2.1 Actual Development Hardware Profile
The developer's workstation has the following physical specifications:
- **Processor**: Intel Core i5-1235U, 12th Generation (10 cores: 2 Performance cores, 8 Efficient cores, 12 threads).
- **RAM**: 8.00 GB installed (approximately 7.69 GB usable).
- **Graphics**: Intel UHD Graphics (integrated, 128 MB reported dedicated video memory; no discrete GPU/CUDA).
- **Storage**: 477 GB total SSD (approximately 214 GB available).
- **Operating System**: 64-bit Windows 11.
- **Hardware Profile**: Resource-constrained laptop (approximately 4 years old).

### 2.2 Architectural Implications
1. **Zero Local GPU/CUDA Dependency**: Local execution must never load or run local LLMs (e.g., Ollama, llama.cpp, vLLM), local PyTorch/CUDA embedding models, or local cross-encoder models into memory.
2. **Strict RAM Ceiling (1–2 GB Target)**: The operating system and background tasks consume ~4–5 GB of RAM. The VeritasOps local process must operate within a target budget of **1.0 to 2.0 GB of additional RAM**.
3. **Streaming & Incremental Processing**:
   - Datasets must never be loaded into RAM in their entirety.
   - Ingestion, normalization, and chunking must use generator-based streaming over newline-delimited JSON (`.jsonl`).
   - Pandoc, pandas, and large dataframe libraries are avoided in favor of lightweight Python data structures.
4. **No Mandatory Local Infrastructure**: Docker, Docker Compose, local Qdrant server daemons, Redis, and local PostgreSQL are strictly optional. The system must run directly inside a standard Python virtual environment (`.venv`) on Windows.

---

## 3. Development Execution Modes

To balance development speed, cost, and reproducibility, VeritasOps defines three distinct operational modes:

### Mode 1: Local Mock Mode (`EXECUTION_MODE=mock`)
- **Purpose**: Zero-cost, zero-API development and CI testing on the 8 GB laptop.
- **Behavior**: Uses deterministic mock responses for LLM generation, mock/precomputed embeddings for retrieval, and non-ML ranking.
- **Scope**: Validates GitHub parsing, chunking, BM25 indexing, LangGraph state machine transitions, citation resolution, and abstention logic without consuming external API quotas or requiring internet access.

### Mode 2: Cloud Inference Mode (`EXECUTION_MODE=cloud`)
- **Purpose**: Live system execution and experimental evaluation.
- **Behavior**: Calls remote cloud APIs for embeddings (Hugging Face Serverless API / Gemini), dense vector search (Qdrant Cloud Free Tier), cross-encoder reranking (or non-ML RRF fallback), and generation (Groq / Gemini).
- **Scope**: Real evidence retrieval, actual answer generation, claim verification, and ablation benchmarking.

### Mode 3: Cloud Deployment Mode (`EXECUTION_MODE=deployment`)
- **Purpose**: Public showcase and end-to-end demonstration.
- **Behavior**: The application is packaged and deployed to free cloud hosting (e.g. Hugging Face Spaces Free CPU Basic Tier: 2 vCPU, 16 GB RAM).
- **Scope**: Public FastAPI backend and interactive Streamlit UI with secure secret management and quota alert handling.

---

## 4. Problem Statement & Research Objective

Software engineering knowledge is fragmented across issues, PRs, commits, release notes, and documentation. Basic vector RAG fails on exact identifiers, misses multi-hop relationships, and hallucinates unsupported claims.

VeritasOps addresses these issues through hybrid retrieval (Dense + BM25), Reciprocal Rank Fusion (RRF), cloud reranking (with non-ML RRF fallback), evidence sufficiency assessment, bounded corrective retrieval, and claim verification.

**Core Research Question:**
> *How much do hybrid retrieval, reranking, corrective retrieval, and claim verification improve evidence-grounded answers over software repositories, and what additional latency and computational cost do they introduce across cloud inference services?*

---

## 5. Functional Requirements --- Must Have

- **Repository Ingestion**: Ingest `langchain-ai/langgraph` issues, pull requests, commits, releases, and documentation via GitHub REST API with pagination, rate-limit awareness, and raw JSONL caching.
- **Provenance Preservation**: Maintain canonical URLs, source types, IDs, timestamps, and parent document relationships end to end.
- **Streaming Normalization & Chunking**: Transform raw data into typed `SourceDocument` and `DocumentChunk` records using generator pipelines to respect the 8 GB RAM boundary.
- **Dual Indexing**:
  - Remote Dense: Index vectors in Qdrant Cloud Free Tier (with local disk-cached embeddings).
  - Local Sparse: Index lexical tokens in-memory using lightweight `rank-bm25` sharing **identical chunk IDs**.
- **Hybrid Retrieval & Fusion**: Parallel dense and BM25 search merged via Reciprocal Rank Fusion ($k=60$).
- **Cloud Reranking with Non-ML Fallback**: Remote cross-encoder reranking with an automatic fallback to pure RRF rank order if cloud reranking is disabled or unavailable.
- **LangGraph Agent Loop**: Stateful workflow with an Evidence Grader, Bounded Query Reformulation (maximum 3 attempts), Grounded Generator, and Claim Verifier.
- **Claim Verification & Citation Validation**: Verify material claims against cited chunks; validate citation URLs against authentic GitHub sources.
- **Explicit Abstention**: Explicitly refuse to answer when evidence is absent, clearly identifying missing facts.
- **Resource & Quota Telemetry**: Record peak/average RAM usage, stage latencies, token consumption, and estimated API cost ($0.000 for free tiers).

---

## 6. Out of Scope

- Local LLM execution, local GPU acceleration, or local model training.
- Mandatory Docker, Kubernetes, Neo4j, or GraphRAG.
- Full repository source-code tree ingestion.
- Paid cloud subscriptions or credit-card-gated services.

---

## 7. Definition of Done

Version 1 is complete when:
1. The pipeline runs within the 1–2 GB RAM budget on the developer's Intel i5-1235U laptop.
2. Ingestion produces reproducible raw JSONL files without memory spikes.
3. Local Mock Mode passes 100% of unit tests offline.
4. Cloud Inference Mode connects to free tiers (Groq/Gemini, HF, Qdrant Cloud) and generates cited answers.
5. Corrective retrieval terminates deterministically within $\le 3$ retries.
6. Ablation benchmarks, operational latencies, and RAM profiles are documented.
