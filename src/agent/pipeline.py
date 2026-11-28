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

    def investigate(self, query: str) -> Dict[str, Any]:
        """
        Executes end-to-end repository investigation using the LangGraph state machine.
        """
        start_time = time.perf_counter()
        settings = get_settings()
        logger.info("Starting investigation for query: '%s'", query)

        initial_state: AgentState = {
            "query": query,
            "original_query": query,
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

        return {
            "query": query,
            "answer": final_state.get("final_answer", ""),
            "is_abstention": final_state.get("is_abstention", False),
            "retrieved_chunk_ids": [c.chunk_id for c in final_state.get("retrieved_chunks", [])],
            "citations": [c.model_dump() for c in final_state.get("citations", [])],
            "claims": [c.model_dump() for c in final_state.get("claims", [])],
            "retrieval_attempts": final_state.get("retrieval_attempts", 1),
            "reformulation_history": final_state.get("reformulation_history", []),
            "trace_steps": final_state.get("trace_steps", []),
            "execution_time_sec": duration,
            "peak_ram_rss_mb": peak_rss,
            "execution_mode": settings.EXECUTION_MODE,
        }
