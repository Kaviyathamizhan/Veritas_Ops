# 04 --- UI/UX Design Brief

## VeritasOps: User Interface & Experience Specification

**Version:** 1.1 (Cloud-First & Engineering-Focused)  
**Status:** Approved Visual & Interaction Design  

---

## 1. Design Objective

Create an information-dense, high-clarity engineering workbench for repository investigation. The interface must look and behave like a professional developer tool (similar to GitHub, Sentry, or Grafana), avoiding generic consumer chatbot tropes, decorative animations, or vague AI marketing aesthetics.

---

## 2. Visual Direction & Themes

- **Palette**: Monochromatic slate/gray foundation with high-contrast functional accents:
  - Primary Accent: Deep Indigo / Electric Slate (Focus, submit actions)
  - Success / Supported Badge: Emerald Green (`#10b981`)
  - Abstention / Missing Evidence: Amber / Warning Gold (`#f59e0b`)
  - Quota / Service Limitation: Violet / Purple (`#8b5cf6`)
  - Error: Crimson (`#ef4444`)
- **Typography**:
  - UI Text: System Sans-Serif (`Inter`, `Segoe UI`, or system standard)
  - Technical Data & Identifiers: Monospace (`JetBrains Mono`, `Consolas`, `monospace`) for commit SHAs, PR/Issue numbers, URLs, and token counts.
- **Tone**: Objective, precise, evidence-first.

---

## 3. Screen Layout & Component Structure

### 3.1 Header & System Status Bar
- Left: `VeritasOps` logo badge + active target repository (`langchain-ai/langgraph`).
- Right: Cloud Connectivity Status Pill:
  - Vector DB: `Qdrant Cloud: Connected` (Green dot)
  - LLM Provider: `LLM: Groq (Llama-3.1-8B)` or `Gemini (1.5 Flash)`
  - Embedding Provider: `Embeddings: HF Cloud (BGE-Small)`

### 3.2 Main Investigation Column
1. **Query Input Form**:
   - Single-line or compact multi-line text input with clear placeholder: *"Ask a technical question about PRs, issues, commits, or releases..."*
   - Filter chips (optional): `[Issues]` `[PRs]` `[Commits]` `[Releases]` `[Docs]`
   - Primary `Investigate` button with loading state.
2. **Investigation Progress Bar (Active during execution)**:
   - Visual step indicator: `[1. Query Analysis] ➔ [2. Hybrid Retrieval] ➔ [3. Evidence Grading] ➔ [4. Grounded Generation] ➔ [5. Verification]`
3. **Answer & Evidence Container**:
   - **Direct Answer Block**: Clean markdown rendering with explicit inline citation markers like `[1]`, `[2]`.
   - **Limitations / Missing Facts Callout**: Rendered prominently in amber when facts are absent or inferred.
   - **Abstention Banner**: If evidence was insufficient, an amber card explaining which requested facts could not be verified in the indexed repository.

### 3.3 Evidence Drawer / Cards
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

### 3.4 Quota Exhaustion & Cloud Limitation Banner
When cloud provider quotas are reached:
- Distinct purple banner: *"Cloud Inference Quota Reached on [Provider Name]. Daily/monthly allocation exhausted. Reset in [HH:MM]. You can also switch LLM_PROVIDER in your configuration."*
- Distinguishes cloud provider limits from system bugs and from repository evidence abstentions.

---

## 4. Responsive & Ergonomic Requirements

- **Two-Column Desktop View**: Left 60% for Question & Answer; Right 40% for Evidence Cards and Execution Diagnostics.
- **Single-Column Mobile / Narrow View**: Stacks Answer above Evidence Cards.
- **Keyboard Shortcuts**: `Ctrl + Enter` (or `Cmd + Enter`) submits the query; `Escape` clears active evidence drawers.
- **Clickable Citations**: Clicking an inline citation badge `[1]` smoothly highlights the corresponding evidence card.

---

## 5. Technology Selection for Version 1 UI

- **Framework**: Streamlit or FastAPI with lightweight Vanilla HTML/Tailwind/CSS, deployable directly on **Hugging Face Spaces (Free CPU Basic Tier)**.
- **Zero Heavy Frontend Build**: Do not introduce complex node/npm/react toolchains before the core retrieval and verification pipeline is validated.
