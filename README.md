# VeritasOps

> **Evidence-Grounded Agentic RAG for Software Repository Investigation**

VeritasOps is a hybrid local-cloud agentic RAG workbench engineered to investigate software repositories (`langchain-ai/langgraph`) with verified GitHub citations, claim-level verification, bounded corrective retrieval ($\le 3$ attempts), and explicit abstention when evidence is missing.

Designed specifically for **zero-GPU, 8 GB RAM developer laptops** (Intel Core i5-1235U, Windows 11), all heavy inference runs on free-tier cloud APIs (`Groq`, `Google Gemini`, `Hugging Face Serverless`, `Qdrant Cloud`) backed by a persistent SQLite disk cache, while lightweight retrieval, LangGraph orchestration, FastAPI, and Streamlit run cleanly under a **$2000$ MB working-set RAM ceiling** (typically **$30$–$150$ MB RSS**).

---

## Architecture Overview

```mermaid
flowchart LR
    Q[User Query] --> R[Hybrid Retrieval<br/>BM25Plus + Dense Cosine]
    R --> F[Reciprocal Rank Fusion<br/>k=60 + Optional Reranker]
    F --> G{Evidence Grader}
    G -->|Missing Facets & Attempts < 3| QR[Query Reformulator]
    QR --> R
    G -->|Sufficient| GEN[Grounded Generator<br/>Groq / Gemini / Mock]
    G -->|Attempts Exhausted or Out-of-Scope| ABS[Honest Abstention]
    GEN --> CV{Claim Verifier &<br/>Citation Validator}
    CV -->|Supported| OUT[Verified Answer +<br/>GitHub URLs]
    CV -->|Unsupported & Attempts < 3| QR
    CV -->|Unsupported & Exhausted| ABS
```

### Orthogonal Configuration Dimensions

| Dimension | Supported Values | Default | Description |
|:---|:---|:---:|:---|
| `EXECUTION_MODE` | `mock` \| `cloud` | `mock` | Zero-cost offline deterministic mode vs. live Cloud APIs |
| `DEPLOYMENT_TARGET` | `local` \| `cloud` | `local` | Local `.venv` execution vs. Hugging Face Spaces / Docker |
| `VECTOR_STORE` | `memory/mock` \| `qdrant_cloud` | `memory/mock` | Pure-Python vector store vs. Qdrant Cloud Free Tier |
| `RERANKER_PROVIDER` | `none` \| `huggingface` \| `cohere` \| `mock` | `none` | Non-ML RRF fallback (`none`) vs. hosted cross-encoder |

---

## Benchmark & Ablation Summary (`langchain-ai/langgraph`)

Evaluated across `20` gold questions (`5` lookup, `5` semantic, `5` multi-hop, `5` unanswerable) over `467` source-aware chunks (`mock` baseline). See [docs/BENCHMARK_RESULTS.md](docs/BENCHMARK_RESULTS.md) for full details.

| Config | Architecture | Citation Precision | Recall@5 | Hallucination Rate | Abstention Accuracy | Peak RAM RSS |
|:---|:---|:---:|:---:|:---:|:---:|:---:|
| **E0** | No-Retrieval Control | 100.0% | 0.0% | 0.0% | 100.0% | 58.4 MB |
| **E1** | Sparse-Only (`BM25Plus`) | 100.0% | 83.3% | 0.0% | 100.0% | 59.3 MB |
| **E3** | Hybrid RRF ($k=60$) | 100.0% | 76.7% | 0.0% | 100.0% | 65.3 MB |
| **E6** | **Full VeritasOps** (LangGraph + Claim Verification + Abstention) | **100.0%** | **70.0%** | **0.0%** | **100.0%** | **30.0 MB** |

---

## Project Structure

```
VeritasOps/
├── app.py                   # Root Streamlit entrypoint (Hugging Face Spaces compatible)
├── Dockerfile               # Lightweight Python 3.13 deployment container
├── config/                  # Pydantic Settings (orthogonal config & ingestion budgets)
├── data/
│   ├── cache/               # Persistent SQLite cache (veritas_cache.db)
│   ├── chunks/              # Source-aware DocumentChunk JSONL corpus
│   ├── evaluation/          # Gold benchmark (20 Qs), baseline JSON, & ablation reports
│   ├── indexes/             # Persisted BM25 index & indexing manifest
│   └── processed/           # Normalized documents & 169 extracted relationships
├── docs/                    # Architecture, PRD, TRD, Schemas, & Benchmark Results
├── src/
│   ├── agent/               # LangGraph StateGraph, Grader, Reformulator, ClaimVerifier
│   ├── api/                 # FastAPI REST service (/health, /ask, /sources, /admin/index)
│   ├── cache/               # SQLite cache (embeddings, LLM completions, reranker scores)
│   ├── embeddings/          # Mock, HuggingFace Serverless, and Cached providers
│   ├── evaluation/          # IR metrics, baseline benchmark runner, & ablation runner
│   ├── generation/          # Groq, Gemini, HuggingFace, Failover, Prompts, Citations
│   ├── indexing/            # Memory-profiled dual indexing pipeline
│   ├── ingestion/           # Streaming GitHub REST API client & collectors
│   ├── processing/          # Normalization, relationship extraction, source-aware chunking
│   ├── reranking/           # Non-ML RRF fallback, Mock, CloudCrossEncoder, Cached
│   ├── retrieval/           # BM25Plus, VectorStore (Mock/Qdrant), UnifiedRetriever
│   ├── ui/                  # Streamlit developer workbench UI
│   └── utils/               # Dual stream/file logging helpers
└── tests/                   # Comprehensive unit, API, agent, ablation, & hardening tests
```

---

## Quick Start (Zero-Credential Mock Mode)

A clean clone runs immediately out of the box in `mock` mode with **zero API keys required**:

```powershell
# 1. Clone and enter repository
git clone https://github.com/Kaviyathamizhan/Veritas_Ops.git
cd Veritas_Ops

# 2. Create and activate virtual environment (Windows)
python -m venv .venv
.\.venv\Scripts\activate

# 3. Install dependencies
pip install -r requirements.txt

# 4. Copy environment template (defaults to EXECUTION_MODE=mock)
copy .env.example .env

# 5. Run the complete test suite
pytest
```

---

## Running the API & Web Workbench

### 1. Launch Streamlit Workbench (Standalone Mode)
```powershell
.\.venv\Scripts\streamlit run app.py
```
Opens the interactive repository investigation workbench at `http://localhost:8501`.

### 2. Launch FastAPI REST Service
```powershell
.\.venv\Scripts\uvicorn src.api.app:app --host 0.0.0.0 --port 8000
```
Available endpoints:
- `GET /health` — Configuration dimensions, cache stats, index size, and `psutil` RAM RSS telemetry.
- `POST /ask` — Runs the LangGraph investigation pipeline and returns grounded answers, citations, claims, and telemetry.
- `GET /sources/{document_id}` — Streams full normalized document provenance and chunk details.
- `POST /admin/index` — Runs incremental dual indexing with SQLite cache deduplication.

### 3. Switching to Cloud Mode
Edit `.env` to set `EXECUTION_MODE=cloud` and supply free-tier developer keys (`LLM_API_KEY` for Groq `llama-3.3-70b-versatile`, `SECONDARY_LLM_API_KEY` for Google Gemini `gemini-2.0-flash`, `EMBEDDING_API_KEY` for Hugging Face Serverless, and optionally `QDRANT_URL`/`QDRANT_API_KEY`).

---

## License

MIT
