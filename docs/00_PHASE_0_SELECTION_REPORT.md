# Phase 0: Repository Audit and Selection Report

**Project:** VeritasOps  
**Phase:** 0 — Repository Audit and Selection  
**Date:** 2026-11-13  
**Status:** Completed  

---

## 1. Candidate Comparison Matrix

Three candidate repositories were evaluated against the technical requirements:

| Criteria | `langchain-ai/langgraph` | `tiangolo/fastapi` | `qdrant/qdrant` |
| :--- | :--- | :--- | :--- |
| **License** | MIT (Permissive, open) | MIT (Permissive, open) | Apache-2.0 (Permissive) |
| **Cross-Reference Quality** | **Superior**: PR bodies consistently use `Fixes #...`; Releases cite PRs in changelog lines e.g. `(#9683)` | **Good**: Releases have structured sections; PRs reference issues | **High**: Releases link to milestone URLs and issue URLs |
| **Scope Manageability** | High: ~476 open issues/PRs, compact modular repo | Medium: High PR backlog (>16k PRs) requires strict pagination windows | High: ~800 open issues/PRs, Rust core |
| **Multi-Hop Traceability** | Direct Issue ➔ PR ➔ Commit ➔ Release ➔ Documentation linkages | Strong, but larger release bundles | Strong, milestone-oriented |
| **Domain Relevance** | Python agentic workflows (mirrors VeritasOps' domain) | Python web framework | Rust vector engine |

---

## 2. Selected Repository & Rationale

**Selected Repository:** `langchain-ai/langgraph`

### Selection Rationale:
1. **Unambiguous Multi-Hop Chains**:
   - The live audit demonstrated clear provenance chains:
     - Sample PR `#9693` explicitly begins with `Fixes #9689`.
     - Release `1.2.21` directly enumerates PRs in its changelog: `* release(langgraph): 1.2.21 (#9683) * fix(langgraph): match whole namespace segments in get_subgraphs (#9615)`.
   - This provides reliable ground-truth triples (`Issue`, `PR`, `Release`) for the Gold Evaluation Set without ambiguity.
2. **Standard Permissive License**: MIT license allows full data collection, processing, and public benchmarking.
3. **Traceable Technical Disagreements and Fixes**: Issues and PRs contain architectural discussions, regression bug reports, and design choices.

---

## 3. Sample Evidence Traceability Check

- **Issue:** `#9689` (Bug reported: injection argument resolution failure in tool node)
- **Pull Request:** `#9693` (`fix(prebuilt): use the selected tool's injection metadata`)
  - Canonical URL: `https://github.com/langchain-ai/langgraph/pull/9693`
  - References: Explicitly declares `Fixes #9689` in its body.
- **Release:** Tagged releases (e.g. `1.2.21`) explicitly reference associated PR numbers.

---

## 4. API Accessibility & Rate Limits

- **Unauthenticated Rate Limit:** 60 requests/hour (verified live: `limit: 60, remaining: 60`).
- **Authenticated Rate Limit:** 5,000 requests/hour with `GITHUB_TOKEN`.
- **Ingestion Policy:**
  - Ingestion scripts must support `GITHUB_TOKEN` authentication.
  - Implement exponential backoff and inspect `X-RateLimit-Remaining` / `X-RateLimit-Reset` headers.
  - Offline raw JSONL caching ensures we only fetch from GitHub once and replay locally.

---

## 5. Scope and Collection Bounds for Version 1

To keep Version 1 reproducible and within reasonable embedding/indexing budgets:
1. **Releases:** Collect the latest 15–20 releases and their changelog descriptions.
2. **Pull Requests:** Collect the most recent 100–150 closed/merged PRs.
3. **Issues:** Collect corresponding closed issues referenced by those PRs + latest 100 closed issues.
4. **Commits:** Collect commit metadata for the merged PRs (no full diff trees, just commit message, author, timestamp, SHA).
5. **Documentation:** Collect core Markdown files from the repository (`docs/`, `README.md`).
6. **Code files:** Excluded from initial corpus ingestion in Version 1 (per TRD Section 8 / Master Spec Section 4.4).

---

## 6. Phase 0 Exit Criteria Verification

- [x] **Repository is selected based on evidence quality**: `langchain-ai/langgraph` chosen.
- [x] **Small sample demonstrates useful source records and traceable relationships**: Issue `#9689` ➔ PR `#9693` ➔ Release verified.
- [x] **Scope and collection limits are documented**: Bounded window defined above.

