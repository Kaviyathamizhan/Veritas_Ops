import hashlib
import re
from typing import Iterator, List, Optional
from src.processing.schemas import DocumentChunk, SourceDocument
from src.utils.logging import get_logger

logger = get_logger("processing.chunking")

# Heading pattern for Markdown sections
HEADING_PATTERN = re.compile(r"^(#{1,4})\s+(.+)$", re.MULTILINE)


def estimate_tokens(text: str) -> int:
    """Fast, lightweight token count estimation (~1.3 tokens per word)."""
    words = len(text.split())
    return max(1, int(words * 1.3))


def compute_sha256(text: str) -> str:
    """Compute deterministic SHA256 hex digest of normalized text."""
    return hashlib.sha256(text.strip().encode("utf-8")).hexdigest()


def chunk_document(
    doc: SourceDocument,
    target_chunk_size: int = 1200,
    min_chunk_size: int = 200,
    chunk_overlap: int = 150,
) -> List[DocumentChunk]:
    """Source-aware chunking preserving Markdown headings and document provenance."""
    text = doc.text.strip()
    if not text:
        return []

    # 1. Short document rule: Keep intact if under target size
    if len(text) <= target_chunk_size:
        return [
            DocumentChunk(
                chunk_id=f"{doc.document_id}:chunk:0",
                document_id=doc.document_id,
                repository=doc.repository,
                source_type=doc.source_type,
                source_id=doc.source_id,
                chunk_index=0,
                section=doc.title,
                text=text,
                content_sha256=compute_sha256(text),
                token_count=estimate_tokens(text),
                url=doc.url,
                metadata=dict(doc.metadata),
            )
        ]

    # 2. Heading-based segmentation for structured Markdown
    chunks: List[DocumentChunk] = []
    heading_matches = list(HEADING_PATTERN.finditer(text))

    if heading_matches:
        sections = []
        for i, match in enumerate(heading_matches):
            start = match.start()
            end = heading_matches[i + 1].start() if i + 1 < len(heading_matches) else len(text)
            section_title = match.group(2).strip()
            section_content = text[start:end].strip()
            if section_content:
                sections.append((section_title, section_content))

        # Check for pre-heading intro text
        if heading_matches[0].start() > 0:
            intro_text = text[:heading_matches[0].start()].strip()
            if intro_text:
                sections.insert(0, (doc.title or "Introduction", intro_text))

        chunk_idx = 0
        for sec_title, sec_content in sections:
            # If section fits comfortably, emit as single chunk
            if len(sec_content) <= target_chunk_size:
                chunks.append(
                    DocumentChunk(
                        chunk_id=f"{doc.document_id}:chunk:{chunk_idx}",
                        document_id=doc.document_id,
                        repository=doc.repository,
                        source_type=doc.source_type,
                        source_id=doc.source_id,
                        chunk_index=chunk_idx,
                        section=sec_title,
                        text=sec_content,
                        content_sha256=compute_sha256(sec_content),
                        token_count=estimate_tokens(sec_content),
                        url=doc.url,
                        metadata=dict(doc.metadata),
                    )
                )
                chunk_idx += 1
            else:
                # Sub-split long section by paragraph boundaries
                paragraphs = [p.strip() for p in sec_content.split("\n\n") if p.strip()]
                buffer = ""
                for p in paragraphs:
                    if buffer and len(buffer) + len(p) + 2 > target_chunk_size:
                        chunks.append(
                            DocumentChunk(
                                chunk_id=f"{doc.document_id}:chunk:{chunk_idx}",
                                document_id=doc.document_id,
                                repository=doc.repository,
                                source_type=doc.source_type,
                                source_id=doc.source_id,
                                chunk_index=chunk_idx,
                                section=sec_title,
                                text=buffer.strip(),
                                content_sha256=compute_sha256(buffer),
                                token_count=estimate_tokens(buffer),
                                url=doc.url,
                                metadata=dict(doc.metadata),
                            )
                        )
                        chunk_idx += 1
                        # Overlap: keep last part of buffer if useful
                        buffer = p
                    else:
                        buffer = f"{buffer}\n\n{p}".strip() if buffer else p

                if buffer:
                    chunks.append(
                        DocumentChunk(
                            chunk_id=f"{doc.document_id}:chunk:{chunk_idx}",
                            document_id=doc.document_id,
                            repository=doc.repository,
                            source_type=doc.source_type,
                            source_id=doc.source_id,
                            chunk_index=chunk_idx,
                            section=sec_title,
                            text=buffer.strip(),
                            content_sha256=compute_sha256(buffer),
                            token_count=estimate_tokens(buffer),
                            url=doc.url,
                            metadata=dict(doc.metadata),
                        )
                    )
                    chunk_idx += 1

        return chunks

    # 3. Fallback: Paragraph-based sliding window
    paragraphs = [p.strip() for p in text.split("\n\n") if p.strip()]
    chunks = []
    chunk_idx = 0
    buffer = ""

    for p in paragraphs:
        if buffer and len(buffer) + len(p) + 2 > target_chunk_size:
            chunks.append(
                DocumentChunk(
                    chunk_id=f"{doc.document_id}:chunk:{chunk_idx}",
                    document_id=doc.document_id,
                    repository=doc.repository,
                    source_type=doc.source_type,
                    source_id=doc.source_id,
                    chunk_index=chunk_idx,
                    section=doc.title,
                    text=buffer.strip(),
                    content_sha256=compute_sha256(buffer),
                    token_count=estimate_tokens(buffer),
                    url=doc.url,
                    metadata=dict(doc.metadata),
                )
            )
            chunk_idx += 1
            buffer = p
        else:
            buffer = f"{buffer}\n\n{p}".strip() if buffer else p

    if buffer:
        chunks.append(
            DocumentChunk(
                chunk_id=f"{doc.document_id}:chunk:{chunk_idx}",
                document_id=doc.document_id,
                repository=doc.repository,
                source_type=doc.source_type,
                source_id=doc.source_id,
                chunk_index=chunk_idx,
                section=doc.title,
                text=buffer.strip(),
                content_sha256=compute_sha256(buffer),
                token_count=estimate_tokens(buffer),
                url=doc.url,
                metadata=dict(doc.metadata),
            )
        )

    return chunks


def stream_chunk_documents(docs_iterator: Iterator[SourceDocument]) -> Iterator[DocumentChunk]:
    """Stream chunks from an iterator of SourceDocuments without buffering in memory."""
    for doc in docs_iterator:
        for chunk in chunk_document(doc):
            yield chunk
