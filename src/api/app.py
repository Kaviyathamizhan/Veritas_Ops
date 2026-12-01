"""FastAPI service exposing VeritasOps investigation, source lookup, and indexing endpoints."""

from contextlib import asynccontextmanager
import json
import time
from typing import Any, Dict, List, Optional
from fastapi import FastAPI, HTTPException
import psutil

from config.settings import get_settings
from src.agent.pipeline import VeritasAgent
from src.api.schemas import (
    AdminIndexRequest,
    AdminIndexResponse,
    AskMetadata,
    AskRequest,
    AskResponse,
    CitationResponse,
    ClaimResponse,
    HealthResponse,
    SourceChunkItem,
    SourceDocumentResponse,
    TokenUsageResponse,
)
from src.cache.sqlite_cache import get_cache
from src.generation.cloud_provider import LLMProviderError, RateLimitExceededError
from src.indexing.pipeline import run_indexing_pipeline
from src.utils.logging import get_logger

logger = get_logger("api.app")

# Lazy agent cache keyed by execution_mode to keep memory low
_agents: Dict[str, VeritasAgent] = {}


def get_agent(execution_mode: Optional[str] = None) -> VeritasAgent:
    """Return or initialize a cached VeritasAgent for the requested execution mode."""
    settings = get_settings()
    mode = execution_mode or settings.EXECUTION_MODE
    if mode not in _agents:
        logger.info("Initializing VeritasAgent singleton (mode=%s)...", mode)
        orig_mode = settings.EXECUTION_MODE
        try:
            settings.EXECUTION_MODE = mode
            _agents[mode] = VeritasAgent()
        finally:
            settings.EXECUTION_MODE = orig_mode
    return _agents[mode]


def _get_indexed_chunks_count() -> int:
    settings = get_settings()
    manifest_path = settings.INDEXES_DIR / "manifest.json"
    if manifest_path.exists():
        try:
            with open(manifest_path, "r", encoding="utf-8") as f:
                data = json.load(f)
                return int(data.get("indexed_chunks", data.get("total_chunks", 0)))
        except Exception:
            pass
    if settings.CHUNKS_FILE.exists():
        with open(settings.CHUNKS_FILE, "r", encoding="utf-8") as f:
            return sum(1 for line in f if line.strip())
    return 0


def _current_rss_mb() -> float:
    return round(psutil.Process().memory_info().rss / (1024 * 1024), 2)


@asynccontextmanager
async def lifespan(app: FastAPI):
    logger.info("VeritasOps FastAPI service starting (RSS: %.2f MB)", _current_rss_mb())
    yield
    _agents.clear()
    logger.info("VeritasOps FastAPI service shutting down.")


app = FastAPI(
    title="VeritasOps API",
    description="Evidence-Grounded Agentic RAG for Software Repository Investigation",
    version="1.3.0",
    lifespan=lifespan,
)


@app.get("/health", response_model=HealthResponse, tags=["System"])
def health_check() -> HealthResponse:
    """Return configuration dimensions, cache metrics, index size, and RAM RSS telemetry."""
    settings = get_settings()
    cache_stats: Dict[str, int] = {}
    try:
        cache_stats = get_cache().stats()
    except Exception as exc:
        logger.warning("Failed to fetch SQLite cache stats: %s", exc)

    return HealthResponse(
        status="ok",
        repository=settings.REPOSITORY,
        execution_mode=settings.EXECUTION_MODE,
        deployment_target=settings.DEPLOYMENT_TARGET,
        vector_store=settings.VECTOR_STORE,
        reranker_provider=settings.RERANKER_PROVIDER,
        llm_provider="mock" if settings.EXECUTION_MODE == "mock" else settings.LLM_PROVIDER,
        llm_model="mock-llama-3.3-70b" if settings.EXECUTION_MODE == "mock" else settings.LLM_MODEL,
        indexed_chunks_count=_get_indexed_chunks_count(),
        cache_stats=cache_stats,
        current_ram_rss_mb=_current_rss_mb(),
    )


@app.post("/ask", response_model=AskResponse, tags=["Investigation"])
def ask_repository(request: AskRequest) -> AskResponse:
    """Execute end-to-end LangGraph investigation with verified citations and explicit abstention."""
    settings = get_settings()
    mode = request.execution_mode or settings.EXECUTION_MODE
    start_ts = time.perf_counter()

    try:
        agent = get_agent(execution_mode=mode)
        result = agent.investigate(
            query=request.question,
            source_type_filter=request.source_type_filter,
        )
    except RateLimitExceededError as exc:
        latency_ms = round((time.perf_counter() - start_ts) * 1000.0, 2)
        logger.warning("Cloud quota exhausted during /ask: %s", exc)
        return AskResponse(
            status="quota_exhausted",
            answer="Cloud inference quota reached on the active provider. Please wait for quota reset or switch to EXECUTION_MODE=mock.",
            limitations=[str(exc)],
            metadata=AskMetadata(
                execution_mode=mode,
                vector_store=settings.VECTOR_STORE,
                reranker_provider=settings.RERANKER_PROVIDER,
                verification_status="skipped",
                cloud_provider=settings.LLM_PROVIDER,
                llm_model=settings.LLM_MODEL,
                peak_ram_rss_mb=_current_rss_mb(),
                latency_ms=latency_ms,
            ),
        )
    except LLMProviderError as exc:
        latency_ms = round((time.perf_counter() - start_ts) * 1000.0, 2)
        logger.error("Cloud LLM provider error during /ask: %s", exc)
        return AskResponse(
            status="service_limitation",
            answer="The upstream cloud LLM service returned an error. No fabricated answer was generated.",
            limitations=[str(exc)],
            metadata=AskMetadata(
                execution_mode=mode,
                vector_store=settings.VECTOR_STORE,
                reranker_provider=settings.RERANKER_PROVIDER,
                verification_status="skipped",
                cloud_provider=settings.LLM_PROVIDER,
                llm_model=settings.LLM_MODEL,
                peak_ram_rss_mb=_current_rss_mb(),
                latency_ms=latency_ms,
            ),
        )

    latency_ms = round(result.get("execution_time_sec", 0.0) * 1000.0, 2)
    is_abstain = bool(result.get("is_abstention", False))

    chunk_lookup = {c["chunk_id"]: c for c in result.get("evidence_chunks", [])}
    citations_out: List[CitationResponse] = []
    for cit in result.get("citations", []):
        cid = cit.get("chunk_id", "")
        chunk_info = chunk_lookup.get(cid, {})
        citations_out.append(
            CitationResponse(
                citation_id=cit.get("index", 1),
                chunk_id=cid,
                source_type=cit.get("source_type", ""),
                title=cit.get("title", ""),
                url=cit.get("canonical_url", ""),
                excerpt=chunk_info.get("text", "")[:350],
                score=chunk_info.get("score"),
            )
        )

    claims_out = [
        ClaimResponse(
            claim_text=cl.get("claim_text", ""),
            citation_indices=cl.get("citation_indices", []),
            verification_status=cl.get("verification_status", "unverified"),
            evidence_chunk_ids=cl.get("evidence_chunk_ids", []),
        )
        for cl in result.get("claims", [])
    ]

    limitations: List[str] = []
    if is_abstain:
        limitations.append(
            result.get("abstention_reason")
            or "Insufficient verified evidence found in the indexed repository corpus."
        )

    prompt_toks = int(result.get("prompt_tokens", 0))
    comp_toks = int(result.get("completion_tokens", 0))
    all_supported = bool(result.get("all_claims_supported", False))

    return AskResponse(
        status="abstained" if is_abstain else "answered",
        answer=result.get("answer", ""),
        citations=citations_out,
        claims=claims_out,
        limitations=limitations,
        metadata=AskMetadata(
            execution_mode=mode,
            vector_store=settings.VECTOR_STORE,
            reranker_provider=settings.RERANKER_PROVIDER,
            retrieval_attempts=int(result.get("retrieval_attempts", 1)),
            verification_status="abstained" if is_abstain else ("passed" if all_supported else "partial"),
            cloud_provider=result.get("provider_used", "mock"),
            llm_model=result.get("model_used", "mock"),
            from_cache=bool(result.get("from_cache", False)),
            peak_ram_rss_mb=float(result.get("peak_ram_rss_mb", _current_rss_mb())),
            latency_ms=latency_ms,
            tokens=TokenUsageResponse(
                prompt_tokens=prompt_toks,
                completion_tokens=comp_toks,
                total_tokens=prompt_toks + comp_toks,
            ),
            estimated_cost_usd=0.0,
            trace_steps=result.get("trace_steps", []),
        ),
    )


@app.get("/sources/{document_id:path}", response_model=SourceDocumentResponse, tags=["Sources"])
def get_source_document(document_id: str) -> SourceDocumentResponse:
    """Stream-lookup a normalized document and its indexed chunks by document_id."""
    settings = get_settings()
    docs_file = settings.PROCESSED_DATA_DIR / "documents.jsonl"
    chunks_file = settings.CHUNKS_FILE

    if not docs_file.exists():
        raise HTTPException(status_code=404, detail="Processed documents corpus not found.")

    found_doc: Optional[Dict[str, Any]] = None
    with open(docs_file, "r", encoding="utf-8") as f:
        for line in f:
            if not line.strip():
                continue
            item = json.loads(line)
            if item.get("document_id") == document_id:
                found_doc = item
                break

    if found_doc is None:
        raise HTTPException(status_code=404, detail=f"Document '{document_id}' not found.")

    chunks: List[SourceChunkItem] = []
    if chunks_file.exists():
        with open(chunks_file, "r", encoding="utf-8") as f:
            for line in f:
                if not line.strip():
                    continue
                chunk = json.loads(line)
                if chunk.get("document_id") == document_id:
                    chunks.append(
                        SourceChunkItem(
                            chunk_id=chunk["chunk_id"],
                            chunk_index=chunk["chunk_index"],
                            section=chunk.get("section"),
                            text=chunk["text"],
                            token_count=chunk.get("token_count", 0),
                        )
                    )
    chunks.sort(key=lambda c: c.chunk_index)

    return SourceDocumentResponse(
        document_id=found_doc["document_id"],
        repository=found_doc["repository"],
        source_type=found_doc["source_type"],
        source_id=found_doc["source_id"],
        title=found_doc.get("title"),
        url=found_doc["url"],
        author=found_doc.get("author"),
        created_at=found_doc.get("created_at"),
        text=found_doc["text"],
        chunks=chunks,
        metadata=found_doc.get("metadata", {}),
    )


@app.post("/admin/index", response_model=AdminIndexResponse, tags=["Admin"])
def trigger_indexing(request: Optional[AdminIndexRequest] = None) -> AdminIndexResponse:
    """Trigger incremental dual indexing (BM25 + Dense Vector Store) and refresh cached agent."""
    settings = get_settings()
    req = request or AdminIndexRequest()
    mode = req.execution_mode or settings.EXECUTION_MODE
    store = req.vector_store or settings.VECTOR_STORE

    start_ts = time.perf_counter()
    try:
        manifest = run_indexing_pipeline(execution_mode=mode, vector_store_type=store)
        _agents.pop(mode, None)
        cache_stats = get_cache().stats()
        duration = round(time.perf_counter() - start_ts, 2)
        return AdminIndexResponse(
            status="completed",
            execution_mode=manifest["execution_mode"],
            vector_store=manifest["vector_store"],
            chunks_indexed=manifest.get("indexed_chunks", manifest.get("total_chunks", 0)),
            peak_ram_rss_mb=manifest.get("memory_profile", {}).get("peak_rss_mb", _current_rss_mb()),
            duration_sec=duration,
            cache_stats=cache_stats,
        )
    except Exception as exc:
        logger.error("Admin indexing failed: %s", exc)
        raise HTTPException(status_code=500, detail=f"Indexing failed: {exc}")
