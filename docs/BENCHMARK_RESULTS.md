# VeritasOps Benchmark & Ablation Results

This report publishes quantitative retrieval, grounding, abstention, and hardware memory telemetry measured on the `langchain-ai/langgraph` benchmark corpus (`20` gold questions across `lookup`, `semantic`, `multi_hop`, and `unanswerable` categories; `467` indexed chunks).

---

## 1. Test Hardware & Environment

- **Processor**: Intel Core i5-1235U (12th Gen, 10 cores / 12 threads)
- **System Memory**: 8.00 GB RAM (~7.69 GB usable)
- **Graphics**: Intel UHD Graphics (128 MB integrated; zero CUDA/local GPU inference)
- **OS / Runtime**: Windows 11 64-bit, Python 3.13.2 (`.venv`)
- **Working-Set RAM Budget**: Additional application RSS $\le 2000$ MB

---

## 2. Baseline Retrieval Evaluation (`retrieval_baseline.json`)

Measured across all 15 answerable gold questions (`5` lookup, `5` semantic, `5` multi-hop) in `mock` execution mode:

| Mode | Recall@1 | Recall@5 | Recall@10 | Precision@5 | MRR | nDCG@10 | Peak RAM RSS |
|:---|:---:|:---:|:---:|:---:|:---:|:---:|:---:|
| **BM25 (`BM25Plus`)** | 0.3667 | 0.8333 | 0.9000 | 0.2000 | 0.6389 | 0.6862 | 59.19 MB |
| **Dense (`MockEmbeddingProvider`)** | 0.0000 | 0.0000 | 0.0000 | 0.0000 | 0.0000 | 0.0000 | 59.19 MB |
| **Hybrid RRF ($k=60$)** | — | 0.7667 | 0.8333 | — | 0.4529 | 0.5226 | 59.19 MB |

> [!NOTE]
> In offline `mock` mode, `MockEmbeddingProvider` produces deterministic SHA-256 hash vectors (no semantic similarity), so Dense-only scores `0.0000` while BM25 + RRF carries retrieval signal. In `cloud` mode with `BAAI/bge-small-en-v1.5`, dense vectors provide full semantic similarity alongside BM25.

### Hybrid RRF Breakdown by Query Category (`mock` baseline)

| Category | Recall@10 | MRR | nDCG@10 |
|:---|:---:|:---:|:---:|
| `lookup` (Exact PR/Issue/Commit IDs) | **1.0000** | 0.4233 | 0.5635 |
| `semantic` (Architectural / Rationale) | **0.8000** | 0.4667 | 0.5264 |
| `multi_hop` (Issue $\rightarrow$ PR $\rightarrow$ Release) | **0.7000** | 0.4686 | 0.4778 |

---

## 3. End-to-End Ablation Matrix (`ablation_results.json`)

Executed across configurations **E0–E6** over all `20` gold questions (`mock` mode with deterministic provider, zero external cost):

| Config | Architecture | Citation Precision | Recall@5 | Hallucination Rate | Abstention Accuracy | Avg Latency / Q | Peak RAM RSS |
|:---|:---|:---:|:---:|:---:|:---:|:---:|:---:|
| **E0** | No-Retrieval Control | 100.0% | 0.0% | 0.0% | 100.0% | 0.007s | 58.43 MB |
| **E1** | Sparse-Only (BM25) | 100.0% | 83.3% | 0.0% | 100.0% | 0.017s | 59.34 MB |
| **E2** | Dense-Only | 100.0% | 0.0% | 0.0% | 100.0% | 0.062s | 62.36 MB |
| **E3** | Hybrid RRF | 100.0% | 76.7% | 0.0% | 100.0% | 0.076s | 65.34 MB |
| **E4** | Hybrid + Reranker | 100.0% | 70.0% | 0.0% | 100.0% | 0.099s | 68.48 MB |
| **E5** | Agentic Corrective RAG | 100.0% | 70.0% | 0.0% | 100.0% | 0.469s | 25.52 MB |
| **E6** | **Full VeritasOps** (LangGraph + Claim Verification + Abstention) | **100.0%** | **70.0%** | **0.0%** | **100.0%** | **0.225s** | **29.96 MB** |

---

## 4. Operational & Hardware Findings

- **Peak Memory Compliance**: Every stage (normalization `36.97 MB`, indexing `64.13 MB`, baseline benchmark `59.19 MB`, full agent ablation `29.96–68.48 MB`, FastAPI health/ask `< 150 MB`) remains well under the $2000$ MB ceiling on the 8 GB RAM Windows laptop.
- **SQLite Persistent Cache**: `data/cache/veritas_cache.db` stores `438` chunk embeddings and cached LLM/reranker outputs, allowing repeat runs at `$0.000` cost.
