"""Streamlit developer workbench UI for VeritasOps."""

import os
from typing import Any, Dict, List, Optional
import httpx
import psutil
import streamlit as st

from config.settings import get_settings
from src.cache.sqlite_cache import get_cache


def get_rss_mb() -> float:
    return round(psutil.Process().memory_info().rss / (1024 * 1024), 2)


@st.cache_resource(show_spinner="Initializing VeritasOps agent and indexes...")
def get_local_agent(execution_mode: str):
    from src.agent.pipeline import VeritasAgent

    settings = get_settings()
    orig_mode = settings.EXECUTION_MODE
    try:
        settings.EXECUTION_MODE = execution_mode
        return VeritasAgent()
    finally:
        settings.EXECUTION_MODE = orig_mode


def run_query_inprocess(
    question: str,
    execution_mode: str,
    source_filter: Optional[List[str]] = None,
) -> Dict[str, Any]:
    """Execute investigation directly in-process (for standalone / HF Spaces deployment)."""
    from src.generation.cloud_provider import LLMProviderError, RateLimitExceededError

    settings = get_settings()
    try:
        agent = get_local_agent(execution_mode)
        raw = agent.investigate(query=question, source_type_filter=source_filter)
        chunk_lookup = {c["chunk_id"]: c for c in raw.get("evidence_chunks", [])}
        citations = []
        for cit in raw.get("citations", []):
            cid = cit.get("chunk_id", "")
            c_info = chunk_lookup.get(cid, {})
            citations.append(
                {
                    "citation_id": cit.get("index", 1),
                    "chunk_id": cid,
                    "source_type": cit.get("source_type", ""),
                    "title": cit.get("title", ""),
                    "url": cit.get("canonical_url", ""),
                    "excerpt": c_info.get("text", "")[:350],
                    "score": c_info.get("score"),
                }
            )
        is_abstain = bool(raw.get("is_abstention", False))
        return {
            "status": "abstained" if is_abstain else "answered",
            "answer": raw.get("answer", ""),
            "citations": citations,
            "claims": raw.get("claims", []),
            "limitations": [raw["abstention_reason"]] if is_abstain and raw.get("abstention_reason") else [],
            "metadata": {
                "execution_mode": execution_mode,
                "vector_store": settings.VECTOR_STORE,
                "reranker_provider": settings.RERANKER_PROVIDER,
                "retrieval_attempts": raw.get("retrieval_attempts", 1),
                "verification_status": "abstained" if is_abstain else ("passed" if raw.get("all_claims_supported") else "partial"),
                "cloud_provider": raw.get("provider_used", "mock"),
                "llm_model": raw.get("model_used", "mock"),
                "from_cache": raw.get("from_cache", False),
                "peak_ram_rss_mb": raw.get("peak_ram_rss_mb", get_rss_mb()),
                "latency_ms": round(raw.get("execution_time_sec", 0.0) * 1000.0, 2),
                "tokens": {
                    "prompt_tokens": raw.get("prompt_tokens", 0),
                    "completion_tokens": raw.get("completion_tokens", 0),
                    "total_tokens": raw.get("prompt_tokens", 0) + raw.get("completion_tokens", 0),
                },
                "estimated_cost_usd": 0.0,
                "trace_steps": raw.get("trace_steps", []),
            },
        }
    except RateLimitExceededError as exc:
        return {
            "status": "quota_exhausted",
            "answer": "Cloud inference quota reached on the active provider.",
            "citations": [],
            "claims": [],
            "limitations": [str(exc)],
            "metadata": {
                "execution_mode": execution_mode,
                "cloud_provider": settings.LLM_PROVIDER,
                "llm_model": settings.LLM_MODEL,
                "peak_ram_rss_mb": get_rss_mb(),
                "latency_ms": 0.0,
                "tokens": {"prompt_tokens": 0, "completion_tokens": 0, "total_tokens": 0},
                "estimated_cost_usd": 0.0,
                "trace_steps": [],
            },
        }
    except LLMProviderError as exc:
        return {
            "status": "service_limitation",
            "answer": "Upstream cloud LLM provider error encountered.",
            "citations": [],
            "claims": [],
            "limitations": [str(exc)],
            "metadata": {
                "execution_mode": execution_mode,
                "cloud_provider": settings.LLM_PROVIDER,
                "llm_model": settings.LLM_MODEL,
                "peak_ram_rss_mb": get_rss_mb(),
                "latency_ms": 0.0,
                "tokens": {"prompt_tokens": 0, "completion_tokens": 0, "total_tokens": 0},
                "estimated_cost_usd": 0.0,
                "trace_steps": [],
            },
        }


def run_query_via_api(
    api_url: str,
    question: str,
    execution_mode: str,
    source_filter: Optional[List[str]] = None,
) -> Dict[str, Any]:
    """Execute investigation via FastAPI REST endpoint."""
    payload = {
        "question": question,
        "execution_mode": execution_mode,
        "source_type_filter": source_filter or None,
    }
    with httpx.Client(timeout=60.0) as client:
        resp = client.post(f"{api_url.rstrip('/')}/ask", json=payload)
        resp.raise_for_status()
        return resp.json()


def render_app():
    settings = get_settings()
    st.set_page_config(
        page_title="VeritasOps | Evidence-Grounded Repo Workbench",
        page_icon="🔍",
        layout="wide",
    )

    st.markdown(
        """
        <style>
        .pill { display:inline-block; padding:2px 10px; border-radius:12px; font-size:0.78rem; font-weight:600; margin-right:6px; font-family:monospace; }
        .pill-mock { background:#e0f2fe; color:#0369a1; border:1px solid #bae6fd; }
        .pill-cloud { background:#dcfce7; color:#15803d; border:1px solid #bbf7d0; }
        .pill-slate { background:#f1f5f9; color:#334155; border:1px solid #cbd5e1; }
        .evidence-card { border:1px solid #e2e8f0; border-left:4px solid #4f46e5; border-radius:6px; padding:12px 16px; margin-bottom:10px; background:#f8fafc; }
        </style>
        """,
        unsafe_allow_html=True,
    )

    # Sidebar: Runtime Controls & Diagnostic Telemetry
    with st.sidebar:
        st.subheader("Configuration & Telemetry")
        exec_mode = st.radio(
            "Execution Mode",
            options=["mock", "cloud"],
            index=0 if settings.EXECUTION_MODE == "mock" else 1,
            help="Use 'mock' for offline zero-cost testing or 'cloud' for live Groq/Gemini/HF APIs.",
        )

        backend_mode = st.selectbox(
            "Execution Backend",
            options=["In-Process (Standalone)", "FastAPI REST Server"],
            index=0,
        )
        api_url = os.getenv("VERITASOPS_API_URL", "http://localhost:8000")
        if backend_mode == "FastAPI REST Server":
            api_url = st.text_input("FastAPI Base URL", value=api_url)

        st.divider()
        rss_now = get_rss_mb()
        st.metric("Process Working-Set RAM", f"{rss_now:.1f} MB", delta=f"Ceiling: {2000 - rss_now:.0f} MB free")

        try:
            stats = get_cache().stats()
            st.caption(
                f"**SQLite Cache**: {stats.get('cached_embeddings', 0)} embeds | "
                f"{stats.get('cached_completions', 0)} LLMs | "
                f"{stats.get('cached_rerankings', 0)} reranks"
            )
        except Exception:
            pass

        telemetry_placeholder = st.empty()

    # Header & Configuration Dimension Pills
    st.title("VeritasOps — Repository Investigation Workbench")
    exec_cls = "pill-mock" if exec_mode == "mock" else "pill-cloud"
    pills_html = (
        f"<span class='pill {exec_cls}'>EXEC: {exec_mode.upper()}</span>"
        f"<span class='pill pill-slate'>TARGET: {settings.DEPLOYMENT_TARGET.upper()}</span>"
        f"<span class='pill pill-slate'>STORE: {settings.VECTOR_STORE.upper()}</span>"
        f"<span class='pill pill-slate'>RERANKER: {settings.RERANKER_PROVIDER.upper()}</span>"
        f"<span class='pill pill-slate'>REPO: {settings.REPOSITORY}</span>"
    )
    st.markdown(pills_html, unsafe_allow_html=True)
    st.divider()

    # Sample query quick-fill
    sample_queries = [
        "Who authored pull request #9631 and what optimization did it implement in add_messages?",
        "Which official release included PR #9631 and what benchmark speedup did this PR document?",
        "What lifecycle defect is identified in checkpoint-sqlite in issue #8589?",
        "What is the CUDA kernel block size configuration used for FP8 matrix multiplication in LangGraph?",
    ]
    selected_sample = st.selectbox("Quick Sample Queries (Optional)", ["Custom query..."] + sample_queries)

    default_q = "" if selected_sample == "Custom query..." else selected_sample
    with st.form("investigate_form"):
        question = st.text_area(
            "Repository Question",
            value=default_q,
            placeholder="Ask a technical question about PRs, issues, commits, or releases...",
            height=90,
        )
        source_filter = st.multiselect(
            "Filter Evidence Source Types (Optional)",
            options=["issue", "pull_request", "commit", "release", "documentation"],
            default=[],
        )
        submitted = st.form_submit_button("Investigate", type="primary")

    if submitted and question.strip():
        with st.spinner("Running LangGraph evidence retrieval, grading & verification..."):
            if backend_mode == "FastAPI REST Server":
                result = run_query_via_api(api_url, question.strip(), exec_mode, source_filter or None)
            else:
                result = run_query_inprocess(question.strip(), exec_mode, source_filter or None)

        status = result.get("status", "answered")
        meta = result.get("metadata", {})

        # Status / Limitations / Abstention Banners
        if status == "quota_exhausted":
            st.error(f"**Cloud Inference Quota Reached ({meta.get('cloud_provider', 'cloud')})** — Switch to `mock` mode or wait for quota reset.")
        elif status == "service_limitation":
            st.error("**Upstream Service Limitation** — Provider returned an error. No hallucinated answer was generated.")
        elif status == "abstained":
            st.warning("**Honest Abstention Triggered** — Insufficient verified evidence found in the indexed repository corpus.")

        # Trace Pipeline Steps
        trace_steps = meta.get("trace_steps", [])
        if trace_steps:
            st.caption("**LangGraph Execution Trace:** `" + " -> ".join(trace_steps) + "`")

        # Direct Answer Block
        st.subheader("Investigation Answer")
        st.markdown(result.get("answer", ""))

        if result.get("limitations"):
            for lim in result["limitations"]:
                st.info(f"**Limitation:** {lim}")

        # Claims Verification Breakdown
        claims = result.get("claims", [])
        if claims:
            with st.expander(f"Claim Verification Verdict ({len(claims)} atomic claims)", expanded=False):
                for idx, cl in enumerate(claims, start=1):
                    vstat = cl.get("verification_status", "unverified")
                    badge = "✅ SUPPORTED" if vstat == "supported" else f"⚠️ {vstat.upper()}"
                    st.markdown(f"**{idx}. [{badge}]** {cl.get('claim_text', '')}")

        # Evidence Cards
        citations = result.get("citations", [])
        st.subheader(f"Verified Evidence Cards ({len(citations)})")
        if not citations:
            st.caption("No citations attached.")
        else:
            for cit in citations:
                st.markdown(
                    f"""
                    <div class="evidence-card">
                        <strong>[{cit['citation_id']}] [{cit['source_type'].upper()}]</strong>
                        <a href="{cit['url']}" target="_blank">{cit['title'] or cit['chunk_id']}</a>
                        <br/><small><code>{cit['chunk_id']}</code> | Relevance Rank Score: <code>{cit.get('score', 'N/A')}</code></small>
                        <p style="margin-top:8px; margin-bottom:0; font-size:0.9rem;">{cit.get('excerpt', '')}</p>
                    </div>
                    """,
                    unsafe_allow_html=True,
                )

        # Populate sidebar telemetry breakdown
        with telemetry_placeholder.container():
            st.subheader("Last Query Telemetry")
            toks = meta.get("tokens", {})
            st.write(f"- **Provider**: `{meta.get('cloud_provider')}` (`{meta.get('llm_model')}`)")
            st.write(f"- **Retrieval Attempts**: `{meta.get('retrieval_attempts', 1)}`")
            st.write(f"- **Verification**: `{meta.get('verification_status')}`")
            st.write(f"- **Latency**: `{meta.get('latency_ms', 0.0)} ms` (Cache: `{meta.get('from_cache')}`)")
            st.write(f"- **Tokens**: `{toks.get('prompt_tokens', 0)}` in / `{toks.get('completion_tokens', 0)}` out")
            st.write(f"- **Peak RSS**: `{meta.get('peak_ram_rss_mb', 0.0)} MB` | **Cost**: `${meta.get('estimated_cost_usd', 0.0):.3f}`")


if __name__ == "__main__":
    render_app()
