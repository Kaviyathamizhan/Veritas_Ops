import datetime
import gc
import json
from pathlib import Path
from typing import Any, Dict, Optional, Set
import psutil

from config.settings import get_settings
from src.processing.chunking import stream_chunk_documents
from src.processing.normalization import stream_normalize_source
from src.processing.relationships import extract_relationships_from_document
from src.processing.schemas import SourceType
from src.utils.logging import get_logger, setup_logging

logger = get_logger("processing.pipeline")


def get_current_rss_mb() -> float:
    """Return the current process Resident Set Size (RSS) memory in megabytes."""
    process = psutil.Process()
    return process.memory_info().rss / (1024 * 1024)


def run_processing_pipeline(
    raw_dir: Optional[Path] = None,
    processed_dir: Optional[Path] = None,
    chunks_dir: Optional[Path] = None,
    repository: Optional[str] = None,
) -> Dict[str, Any]:
    """Execute streaming normalization, relationship extraction, and chunking with RAM profiling."""
    settings = get_settings()
    repo = repository or settings.REPOSITORY
    in_dir = raw_dir or settings.RAW_DATA_DIR
    out_processed = processed_dir or settings.PROCESSED_DATA_DIR
    out_chunks = chunks_dir or settings.CHUNKS_DATA_DIR

    out_processed.mkdir(parents=True, exist_ok=True)
    out_chunks.mkdir(parents=True, exist_ok=True)

    start_rss = get_current_rss_mb()
    peak_rss = start_rss
    start_time = datetime.datetime.now(datetime.timezone.utc)

    logger.info("Starting Phase 3 processing for %s (Initial RSS: %.2f MB)", repo, start_rss)

    source_files = [
        (in_dir / "releases.jsonl", SourceType.RELEASE),
        (in_dir / "pull_requests.jsonl", SourceType.PULL_REQUEST),
        (in_dir / "issues.jsonl", SourceType.ISSUE),
        (in_dir / "commits.jsonl", SourceType.COMMIT),
        (in_dir / "documentation.jsonl", SourceType.DOCUMENTATION),
    ]

    docs_output_path = out_processed / "documents.jsonl"
    rels_output_path = out_processed / "relationships.jsonl"
    chunks_output_path = out_chunks / "chunks.jsonl"

    seen_doc_ids: Set[str] = set()
    counts = {
        "releases": 0,
        "pull_requests": 0,
        "issues": 0,
        "commits": 0,
        "documentation": 0,
        "total_documents": 0,
        "relationships": 0,
        "chunks": 0,
    }

    # 1. Normalize and extract relationships line-by-line
    with open(docs_output_path, "w", encoding="utf-8") as doc_f, \
         open(rels_output_path, "w", encoding="utf-8") as rel_f:
        
        for file_path, source_type in source_files:
            if not file_path.exists():
                logger.warning("Source file not found, skipping: %s", file_path)
                continue

            type_count = 0
            for doc in stream_normalize_source(file_path, source_type, repo, seen_doc_ids):
                # Write normalized document
                doc_f.write(doc.model_dump_json() + "\n")
                type_count += 1
                counts["total_documents"] += 1

                # Extract and write relationships
                rels = extract_relationships_from_document(doc)
                for rel in rels:
                    rel_f.write(rel.model_dump_json() + "\n")
                    counts["relationships"] += 1

                # Track peak memory
                current_rss = get_current_rss_mb()
                if current_rss > peak_rss:
                    peak_rss = current_rss

            key = source_type.value if source_type.value != "pull_request" else "pull_requests"
            if key == "issue":
                key = "issues"
            elif key == "commit":
                key = "commits"
            elif key == "release":
                key = "releases"
            counts[key] = type_count
            logger.info("Normalized %d %s documents", type_count, source_type.value)

    # 2. Chunk documents line-by-line from the normalized documents file
    logger.info("Chunking normalized documents into %s", chunks_output_path)
    with open(chunks_output_path, "w", encoding="utf-8") as chunk_f, \
         open(docs_output_path, "r", encoding="utf-8") as doc_f:
        
        from src.processing.chunking import chunk_document
        from src.processing.schemas import SourceDocument

        for line in doc_f:
            line_str = line.strip()
            if not line_str:
                continue
            doc = SourceDocument.model_validate_json(line_str)
            for chunk in chunk_document(doc):
                chunk_f.write(chunk.model_dump_json() + "\n")
                counts["chunks"] += 1

            current_rss = get_current_rss_mb()
            if current_rss > peak_rss:
                peak_rss = current_rss

    gc.collect()
    end_rss = get_current_rss_mb()
    end_time = datetime.datetime.now(datetime.timezone.utc)
    duration = (end_time - start_time).total_seconds()

    manifest: Dict[str, Any] = {
        "repository": repo,
        "processed_at": end_time.isoformat(),
        "duration_seconds": duration,
        "counts": counts,
        "memory_profile": {
            "initial_rss_mb": round(start_rss, 2),
            "peak_rss_mb": round(peak_rss, 2),
            "final_rss_mb": round(end_rss, 2),
            "memory_delta_mb": round(peak_rss - start_rss, 2),
        },
        "files": {
            "documents": str(docs_output_path),
            "relationships": str(rels_output_path),
            "chunks": str(chunks_output_path),
        },
        "status": "completed",
    }

    # Save manifest
    with open(out_processed / "manifest.json", "w", encoding="utf-8") as f:
        json.dump(manifest, f, indent=2)

    logger.info(
        "Processing complete in %.2fs: %d docs, %d rels, %d chunks. Peak RSS: %.2f MB (Target: <= 2000 MB)",
        duration, counts["total_documents"], counts["relationships"], counts["chunks"], peak_rss
    )
    return manifest


if __name__ == "__main__":
    setup_logging()
    run_processing_pipeline()
