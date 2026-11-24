"""Retrieval data models and result containers for VeritasOps."""

from typing import Any
from pydantic import BaseModel, Field


class RetrievalResult(BaseModel):
    """Represents a scored and ranked chunk retrieved from an index."""
    chunk_id: str
    score: float
    rank: int = 1
    text: str = ""
    url: str = ""
    source_type: str = ""
    document_id: str = ""
    section: str = ""
    metadata: dict[str, Any] = Field(default_factory=dict)
