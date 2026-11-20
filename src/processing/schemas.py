import enum
from typing import Any, Dict, Optional
from pydantic import BaseModel, Field


class SourceType(str, enum.Enum):
    ISSUE = "issue"
    PULL_REQUEST = "pull_request"
    COMMIT = "commit"
    RELEASE = "release"
    DOCUMENTATION = "documentation"


class SourceDocument(BaseModel):
    """Normalized repository document prior to chunking."""
    document_id: str = Field(description="Deterministic ID, e.g. 'repo:issue:9689'")
    repository: str = Field(description="Target repository, e.g. 'langchain-ai/langgraph'")
    source_type: str = Field(description="issue | pull_request | commit | release | documentation")
    source_id: str = Field(description="Source identifier (e.g. '9689', '9693', 'c0ffee', 'v1.2')")
    title: Optional[str] = Field(default=None, description="Artifact title or commit headline")
    text: str = Field(description="Normalized Markdown or text content")
    url: str = Field(description="Canonical external GitHub URL")
    author: Optional[str] = Field(default=None, description="Author username where applicable")
    created_at: Optional[str] = Field(default=None, description="ISO-8601 creation timestamp")
    updated_at: Optional[str] = Field(default=None, description="ISO-8601 update timestamp")
    metadata: Dict[str, Any] = Field(default_factory=dict, description="Source-specific structured metadata")


class DocumentChunk(BaseModel):
    """Source-aware retrieval chunk inheriting parent provenance."""
    chunk_id: str = Field(description="Deterministic ID, e.g. 'repo:pull_request:9693:chunk:1'")
    document_id: str = Field(description="Parent SourceDocument ID")
    repository: str = Field(description="Target repository name")
    source_type: str = Field(description="Inherited source type")
    source_id: str = Field(description="Inherited source ID")
    chunk_index: int = Field(description="0-indexed position within parent document")
    section: Optional[str] = Field(default=None, description="Heading title or section name")
    text: str = Field(description="Chunk text content")
    content_sha256: str = Field(description="SHA256 hex digest of the chunk text for caching and deduplication")
    token_count: int = Field(description="Estimated token count")
    url: str = Field(description="Canonical GitHub source URL")
    metadata: Dict[str, Any] = Field(default_factory=dict, description="Inherited and chunk-specific metadata")


class DocumentRelationship(BaseModel):
    """Explicit cross-reference extracted from authentic repository text."""
    source_document_id: str = Field(description="Originating document ID (e.g. PR ID)")
    target_document_id: str = Field(description="Referenced document ID (e.g. Issue ID)")
    relationship_type: str = Field(description="fixes | references | included_in_release | implements")
    provenance_text: str = Field(description="Snippet asserting relationship (e.g. 'Fixes #9689')")
    metadata: Dict[str, Any] = Field(default_factory=dict)
