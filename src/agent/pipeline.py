"""High-level execution pipeline for VeritasOps Agentic Investigation."""

import time
from typing import Any, Dict, Optional
import psutil

from config.settings import get_settings
from src.agent.graph import create_agent_graph
from src.agent.state import AgentState
from src.generation.factory import get_llm_provider
from src.generation.grounded_generator import GroundedGenerator
from src.reranking.factory import get_reranker
from src.retrieval.bm25_retriever import BM25Retriever
from src.retrieval.dense_retriever import DenseRetriever
from src.retrieval.unified import UnifiedRetriever
from src.utils.logging import get_logger

logger = get_logger("agent.pipeline")


class VeritasAgent:
    """End-to-end evidence-grounded agent orchestrator for repository investigation."""

    def __init__(
        self,
        retriever: Optional[UnifiedRetriever] = None,
        generator: Optional[GroundedGenerator] = None,
        max_retrieval_attempts: Optional[int] = None,
    ):
        settings = get_settings()
        self.max_attempts = max_retrieval_attempts or settings.MAX_RETRIEVAL_ATTEMPTS

        # 1. Initialize retriever if not supplied
        if retriever is None:
            bm25 = BM25Retriever()
            reranker = get_reranker()

            if settings.EXECUTION_MODE == "mock":
                from src.embeddings.mock_provider import MockEmbeddingProvider
                from src.retrieval.vector_store import MockVectorStore
                import json
                from src.processing.schemas import DocumentChunk

                embed = MockEmbeddingProvider(embedding_dim=settings.EMBEDDING_DIM)
                vstore = MockVectorStore()
                if settings.CHUNKS_FILE.exists():
                    chunks = []
                    with open(settings.CHUNKS_FILE, "r", encoding="utf-8") as f:
                        for line in f:
                            if line.strip():
                                chunks.append(DocumentChunk(**json.loads(line)))
                    vecs = embed.embed_texts([c.text for c in chunks])
                    vstore.index_chunks(chunks, vecs)
                dense = DenseRetriever(embedding_provider=embed, vector_store=vstore)
            else:
                from src.embeddings.cached_provider import CachedEmbeddingProvider
                from src.embeddings.cloud_provider import CloudEmbeddingProvider
                from src.retrieval.vector_store import QdrantVectorStore

                raw_embed = CloudEmbeddingProvider()
                embed = CachedEmbeddingProvider(raw_embed)
                vstore = QdrantVectorStore()
                dense = DenseRetriever(embedding_provider=embed, vector_store=vstore)

            retriever = UnifiedRetriever(
                dense_retriever=dense,
                bm25_retriever=bm25,
                reranker=reranker,
            )
        self.retriever = retriever

        # 2. Initialize generator if not supplied
        if generator is None:
            llm_prov = get_llm_provider()
            generator = GroundedGenerator(llm_provider=llm_prov)
        self.generator = generator

        # 3. Compile LangGraph workflow
        self.app = create_agent_graph(
            retriever=self.retriever,
            generator=self.generator,
            max_retrieval_attempts=self.max_attempts,
        )

    def investigate(
        self,
        query: str,
        source_type_filter: Optional[list[str]] = None,
    ) -> Dict[str, Any]:
        """
        Executes end-to-end repository investigation using the LangGraph state machine.
        """
        start_time = time.perf_counter()
        settings = get_settings()
        logger.info("Starting investigation for query: '%s'", query)

        initial_state: AgentState = {
            "query": query,
            "original_query": query,
            "source_type_filter": source_type_filter,
            "reformulation_history": [],
            "retrieval_attempts": 0,
            "max_retrieval_attempts": self.max_attempts,
            "retrieved_chunks": [],
            "is_sufficient": False,
            "missing_facets": [],
            "trace_steps": [],
            "execution_mode": settings.EXECUTION_MODE,
        }

        # Run StateGraph
        final_state = self.app.invoke(initial_state)

        duration = round(time.perf_counter() - start_time, 3)
        process = psutil.Process()
        peak_rss = round(process.memory_info().rss / (1024 * 1024), 2)
        gen_resp = final_state.get("generation_response")
        retrieved_chunks = final_state.get("retrieved_chunks", [])

        return {
            "query": query,
            "answer": final_state.get("final_answer", ""),
            "is_abstention": final_state.get("is_abstention", False),
            "abstention_reason": (
                final_state.get("insufficiency_reason")
                if final_state.get("is_abstention", False)
                else None
            ),
            "retrieved_chunk_ids": [c.chunk_id for c in retrieved_chunks],
            "evidence_chunks": [
                {
                    "chunk_id": c.chunk_id,
                    "document_id": c.document_id,
                    "source_type": c.source_type,
                    "section": c.section,
                    "url": c.url,
                    "score": c.score,
                    "rank": c.rank,
                    "text": c.text,
                }
                for c in retrieved_chunks
            ],
            "citations": [c.model_dump() for c in final_state.get("citations", [])],
            "claims": [c.model_dump() for c in final_state.get("claims", [])],
            "all_claims_supported": final_state.get("all_claims_supported", False),
            "retrieval_attempts": final_state.get("retrieval_attempts", 1),
            "reformulation_history": final_state.get("reformulation_history", []),
            "trace_steps": final_state.get("trace_steps", []),
            "model_used": gen_resp.model_used if gen_resp else self.generator.llm_provider.model_name,
            "provider_used": gen_resp.provider_used if gen_resp else self.generator.llm_provider.provider_name,
            "prompt_tokens": gen_resp.prompt_tokens if gen_resp else 0,
            "completion_tokens": gen_resp.completion_tokens if gen_resp else 0,
            "from_cache": gen_resp.from_cache if gen_resp else False,
            "execution_time_sec": duration,
            "peak_ram_rss_mb": peak_rss,
            "execution_mode": settings.EXECUTION_MODE,
        }
