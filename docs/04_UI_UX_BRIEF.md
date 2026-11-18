# 04 --- UI/UX Design Brief

## VeritasOps: User Interface & Experience Specification

**Version:** 1.3 (Production-Grade Hybrid Architecture & Realistic Free-Tier Governance)  
**Status:** Approved Visual & Interaction Design  

---

## 1. Hardware Constraints and Resource Management

### 1.1 Target Hardware Specification
- **Hardware Profile**: Intel Core i5-1235U, 8.00 GB RAM, Intel UHD Graphics (128 MB VRAM), Windows 11 64-bit.
- **Frontend Memory Boundary**: The web interface and backend combined must consume **$\le 500$ MB RAM** during local execution.
- **Lightweight Tooling**: Implemented in **Streamlit** (native Python) running directly inside `.venv`. No Node.js build processes, no npm daemons, no heavy frontend frameworks.

---

## 2. Design Objective

Create an information-dense, high-clarity developer workbench for repository investigation. The interface must look and behave like a professional engineering diagnostic tool (similar to GitHub, Sentry, or Grafana), avoiding consumer chatbot tropes, decorative animations, or vague AI marketing aesthetics.

---

## 3. Visual Direction & Themes

- **Palette**: Slate/gray monochromatic foundation with high-contrast functional accents:
  - Primary Accent: Deep Indigo / Slate (`#4f46e5`)
  - Success / Supported Badge: Emerald Green (`#10b981`)
  - Abstention / Missing Evidence: Amber / Warning Gold (`#f59e0b`)
  - Quota / Service Limitation: Violet / Purple (`#8b5cf6`)
  - Mock Mode Indicator: Sky Blue / Cyan (`#0284c7`)
  - Error: Crimson (`#ef4444`)
- **Typography**:
  - UI Text: System Sans-Serif (`Inter`, `Segoe UI`, or system standard)
  - Technical Data & Identifiers: Monospace (`JetBrains Mono`, `Consolas`, `monospace`) for commit SHAs, PR/Issue numbers, URLs, and token counts.
- **Tone**: Objective, precise, evidence-first.

---

## 4. Screen Layout & Component Structure

### 4.1 Header & System Status Bar
- Left: `VeritasOps` logo badge + active target repository (`langchain-ai/langgraph`).
- Center: **Configuration Dimension Pills**:
  - `[EXEC: MOCK]` (Cyan) or `[EXEC: CLOUD]` (Green)
  - `[TARGET: LOCAL]` or `[TARGET: CLOUD]`
  - `[STORE: QDRANT_CLOUD]` or `[STORE: MEMORY/MOCK]`
- Right: Cloud Connectivity Status Pill:
  - Vector DB: `Qdrant Cloud: Connected` (or `Local CPU Store: Active`)
  - LLM Provider: `Groq (Llama-3.3-70B)` / `Gemini (2.0 Flash)` / `Mock`

### 4.2 Main Investigation Column
1. **Query Input Form**:
   - Single-line or compact multi-line text input with clear placeholder: *"Ask a technical question about PRs, issues, commits, or releases..."*
   - Filter chips (optional): `[Issues]` `[PRs]` `[Commits]` `[Releases]` `[Docs]`
   - Primary `Investigate` button with loading state.
2. **Investigation Progress Bar (Active during execution)**:
   - Visual step indicator: `[1. Cache Check] ➔ [2. Hybrid Retrieval] ➔ [3. Evidence Grading] ➔ [4. Grounded Generation] ➔ [5. Verification]`
3. **Answer & Evidence Container**:
   - **Direct Answer Block**: Clean markdown rendering with explicit inline citation markers like `[1]`, `[2]`.
   - **Limitations / Missing Facts Callout**: Rendered prominently in amber when facts are absent or inferred.
   - **Abstention Banner**: If evidence was insufficient, an amber card explaining which requested facts could not be verified in the indexed repository.

### 4.3 Evidence Cards
Each cited passage is presented as an individual **Evidence Card**:
- Header:
  - Source Type Badge (`[ISSUE #123]`, `[PR #456]`, `[COMMIT abc1234]`, `[RELEASE v1.2]`, `[DOC]`)
  - Document Title with clickable link directly to GitHub
- Body:
  - Exact supporting text excerpt highlighted
  - Parent section or comment author where available
- Footer Metadata:
  - Fused relevance score (clearly labeled as *Relevance Rank*, never as *Truth Probability*)
  - Verification Badge: `Verified Claim Support`

### 4.4 Diagnostic Sidebar / Telemetry Drawer
Displays real-time hardware and execution metrics:
- Process Working-Set Memory (psutil RSS): e.g. `Working Set RAM: 218 MB (Target: ≤ 2000 MB)`
- Latency Breakdown: Embedding (ms), Retrieval (ms), Reranking (ms), Generation (ms), Total (ms)
- Token Usage & Estimated Cost: `Prompt: 820 | Completion: 94 | Cost: $0.000`
- Active Provider & Failover Status: `Provider: groq (llama-3.3-70b-versatile) | Failover: standby`

### 4.5 Quota Exhaustion & Cloud Limitation Banner
When cloud provider quotas are reached:
- Distinct purple banner: *"Cloud Inference Quota Reached on [Provider Name]. Daily/monthly allocation exhausted. Reset in [HH:MM]. You can also switch to EXECUTION_MODE=mock for testing."*
- Distinguishes cloud provider limits from system bugs and from repository evidence abstentions.

---

## 5. Technology Selection & Deployment

- **Implementation**: **Streamlit** (native Python) running directly in the local `.venv`.
- **Target Cloud Hosting**: **Hugging Face Spaces (CPU Basic: 2 vCPU, 16 GB RAM)** for public deployment.
- **Memory Consumption**: Strictly constrained to $< 250$ MB RAM during idle and active query states.
