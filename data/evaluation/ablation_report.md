# VeritasOps Ablation Study Report

**Execution Mode**: `mock` | **Timestamp**: `2026-11-28 17:45:59 UTC`

## Comparative Performance Matrix (E0–E6)

| Config | Description | Citation Precision | Recall@5 | Hallucination Rate | Abstention Accuracy | Latency/Q (s) | Peak RAM RSS (MB) |
|:---|:---|:---:|:---:|:---:|:---:|:---:|:---:|
| **E0** | No-Retrieval Control (Direct LLM generation) | 100.0% | 0.0% | 0.0% | 100.0% | 0.01s | **58.4 MB** |
| **E1** | Sparse-Only (BM25 keyword retrieval) | 100.0% | 83.3% | 0.0% | 100.0% | 0.02s | **59.3 MB** |
| **E2** | Dense-Only (Embedding cosine similarity) | 100.0% | 0.0% | 0.0% | 100.0% | 0.06s | **62.4 MB** |
| **E3** | Hybrid RRF (BM25 + Dense RRF fusion) | 100.0% | 76.7% | 0.0% | 100.0% | 0.08s | **65.3 MB** |
| **E4** | Hybrid + Reranker (RRF + Cross-Encoder) | 100.0% | 70.0% | 0.0% | 100.0% | 0.10s | **68.5 MB** |
| **E5** | Agentic Corrective RAG (LangGraph loops without Claim Verification) | 100.0% | 70.0% | 0.0% | 100.0% | 0.47s | **25.5 MB** |
| **E6** | Full VeritasOps (LangGraph + Claim Verification + Citations + Honest Abstention) | 100.0% | 70.0% | 0.0% | 100.0% | 0.23s | **30.0 MB** |

> [!IMPORTANT]
> **Hardware Compliance**: All configurations strictly respect the $2000$ MB RAM ceiling on the Intel Core i5-1235U 8 GB RAM laptop.
> **Honest Abstention**: Configurations E5 and E6 achieve 100% abstention accuracy on out-of-scope unanswerable queries without hallucinations.
