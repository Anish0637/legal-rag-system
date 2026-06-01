"""Document and metadata schemas."""
from datetime import datetime, timezone
from enum import Enum
from typing import Any, Dict, List, Optional

from pydantic import BaseModel, ConfigDict, Field


class DocumentType(str, Enum):
    """Legal document types."""

    CONTRACT = "contract"
    POLICY = "policy"
    AGREEMENT = "agreement"
    REGULATION = "regulation"
    STATUTE = "statute"
    CASE_LAW = "case_law"
    COMPLIANCE = "compliance"
    PRIVACY = "privacy"
    TERMS = "terms"
    OTHER = "other"


class DocumentMetadata(BaseModel):
    """Document metadata model."""

    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "document_id": "DOC-2024-001",
                "title": "Service Agreement",
                "document_type": "agreement",
                "version": "1.0",
                "jurisdiction": "US-CA",
                "department": "Legal",
                "tags": ["saas", "customers", "2024"],
            }
        }
    )

    document_id: str = Field(..., description="Unique document identifier")
    title: str = Field(..., description="Document title")
    document_type: DocumentType = Field(..., description="Type of document")
    version: str = Field(..., description="Document version (e.g., 1.0, 1.1)")
    effective_date: Optional[datetime] = Field(None, description="Effective date")
    expiration_date: Optional[datetime] = Field(None, description="Expiration date")
    jurisdiction: Optional[str] = Field(None, description="Legal jurisdiction")
    department: Optional[str] = Field(None, description="Owning department")
    tags: List[str] = Field(default_factory=list, description="Document tags")
    source: Optional[str] = Field(None, description="Document source")
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    updated_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    custom_fields: Dict[str, Any] = Field(default_factory=dict)


class Document(BaseModel):
    """Full document model."""

    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "content": "This agreement...",
                "metadata": {
                    "document_id": "DOC-2024-001",
                    "title": "Service Agreement",
                    "document_type": "agreement",
                    "version": "1.0",
                },
            }
        }
    )

    content: str = Field(..., description="Document content/text")
    metadata: DocumentMetadata = Field(..., description="Document metadata")


class DocumentChunk(BaseModel):
    """Document chunk for retrieval."""

    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "chunk_id": "DOC-2024-001-0",
                "document_id": "DOC-2024-001",
                "content": "This section describes...",
                "chunk_index": 0,
                "metadata": {},
            }
        }
    )

    chunk_id: str = Field(..., description="Unique chunk identifier")
    document_id: str = Field(..., description="Parent document ID")
    content: str = Field(..., description="Chunk content")
    chunk_index: int = Field(..., description="Chunk position in document")
    metadata: DocumentMetadata = Field(..., description="Document metadata")
    embedding: Optional[List[float]] = Field(None, description="Vector embedding")


class RetrievalResult(BaseModel):
    """Retrieved document result."""

    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "chunk_id": "DOC-2024-001-0",
                "document_id": "DOC-2024-001",
                "content": "Retrieved content...",
                "metadata": {},
                "relevance_score": 0.95,
            }
        }
    )

    chunk_id: str
    document_id: str
    content: str
    metadata: DocumentMetadata
    relevance_score: float = Field(..., ge=0, le=1)
    source_section: Optional[str] = None

