# VeritasOps Documentation CHANGELOG

## Version 1.2 --- Hybrid Architecture & Resource-Constrained (8 GB RAM) Specification

**Date:** 2026-11-18  
**Author:** Senior AI Systems Architect & ML Engineer  
**Scope:** Revisions across all core documentation (`00_MASTER_ARCHITECTURE.md`, `01_PRD.md`, `02_TRD.md`, `03_APP_FLOW.md`, `04_UI_UX_BRIEF.md`, `05_BACKEND_SCHEMA.md`, `06_IMPLEMENTATION_PLAN.md`).

---

### 1. Actual Hardware Profile Codified
- Documented developer machine specifications across every planning document:
  - CPU: Intel Core i5-1235U, 12th Gen (10 cores, 12 threads).
  - RAM: 8.00 GB installed (~7.69 GB usable).
  - Graphics: Intel UHD Graphics (integrated, 128 MB VRAM, zero CUDA).
  - Storage: 477 GB SSD (~214 GB free).
  - OS: 64-bit Windows 11.
- Established strict application RAM ceiling: **1.0 to 2.0 GB maximum additional memory** during local execution.

---

### 2. Hybrid Development Architecture & 3 Execution Modes
- Replaced binary local/cloud paradigm with a flexible **Hybrid Development Architecture**:
  1. **Mode 1: Local Mock Mode (`EXECUTION_MODE=mock`)**: Zero-cost, zero-API offline execution. Uses deterministic mock providers (`MockLLMProvider`, `MockEmbeddingProvider`, `MockRerankerProvider`) for rapid feature development and offline CI testing on the 8 GB laptop.
  2. **Mode 2: Cloud Inference Mode (`EXECUTION_MODE=cloud`)**: Real-world research execution using cloud free-tier APIs (Groq/Gemini, HF Serverless, Qdrant Cloud Free Tier).
  3. **Mode 3: Cloud Deployment Mode (`EXECUTION_MODE=deployment`)**: Public showcase on Hugging Face Spaces (CPU Basic: 2 vCPU, 16 GB RAM).

---

### 3. Strict RAM & Data Pipeline Management
- **Streaming JSONL**: Enforced line-by-line streaming generators (`yield`) for data processing; prohibited loading complete datasets into RAM.
- **Excluded Heavy Dependencies**: Prohibited pandas, polars, Docker Compose, Redis, local Postgres, local Qdrant daemons, and local LLM runtimes.
- **Resource Telemetry**: Added `peak_ram_mb` and `avg_ram_mb` profiling via `tracemalloc` and `psutil` to the evaluation schemas and workflow.

---

## Version 1.1 --- Cloud-First & Free-Tier Architectural Overhaul

**Date:** 2026-11-18  
**Scope:** Initial transition from local model assumptions to cloud inference APIs and free-tier cost prioritization.
