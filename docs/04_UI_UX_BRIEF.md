# 04 --- UI/UX Design Brief

## VeritasOps

**Version:** 1.0\
**Status:** Initial visual direction; refine after the first functional
prototype.

## 1. Design objective

Create a focused engineering investigation interface. It should feel
like a technical tool for inspecting repository evidence, not a generic
chatbot or marketing website.

## 2. Aesthetic direction

-   Minimal, professional, information-dense but readable.
-   Light or dark theme may be selected during implementation;
    prioritize consistency and contrast.
-   Use restrained accent colors.
-   Avoid decorative animation and unnecessary gradients.
-   Keep source evidence visually prominent.

## 3. Layout

### Investigation page

-   Header: product name and selected repository.
-   Main column: question input and answer.
-   Evidence area: citation cards grouped by source.
-   Optional side panel: retrieval status and evidence coverage.
-   Limitations/abstention area: visible and unambiguous.

### Evidence card

Display: - Source type badge (Issue, PR, Commit, Documentation,
Release). - Title and identifier. - Short supporting excerpt. -
Canonical GitHub link. - Optional metadata such as date and
relationship.

### Evaluation page

Use simple tables and charts for: - Recall@k, MRR, NDCG. - Citation
correctness and unsupported-claim rate. - Correct abstention. - Latency
and token/cost. - Configuration comparisons.

## 4. Typography and components

-   Use a legible sans-serif UI font.
-   Use monospace for commit SHAs, code, identifiers, and technical
    metadata.
-   Maintain clear heading hierarchy.
-   Use consistent spacing and component states.
-   Use accessible contrast and keyboard navigation.

## 5. Responsive behavior

-   Desktop: answer and evidence may appear in two columns.
-   Mobile: stack answer and evidence vertically.
-   Tables should remain readable or scroll horizontally.
-   Citation controls must remain easy to tap.

## 6. Required states

-   Empty: no question submitted.
-   Loading: investigation in progress.
-   Answered: answer with citations.
-   Abstained: insufficient evidence.
-   Error: technical failure.
-   No evidence: retrieval returned no useful candidates.
-   Repository unavailable/not indexed.

## 7. Scope control

Use Streamlit or an API-only demonstration for Version 1. Do not build a
large React frontend before the retrieval and evaluation pipeline is
validated.
