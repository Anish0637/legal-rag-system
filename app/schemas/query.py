"""Query and response schemas."""
from enum import Enum
from typing import Any, Dict, List, Optional

from pydantic import BaseModel, ConfigDict, Field


class QueryType(str, Enum):
    """Types of queries."""

    LEGAL_SEARCH = "legal_search"
    COMPLIANCE_CHECK = "compliance_check"
    DOCUMENT_LOOKUP = "document_lookup"
    CLAUSE_SEARCH = "clause_search"
    RISK_ASSESSMENT = "risk_assessment"
    SUMMARY = "summary"
    COMPARISON = "comparison"


class QueryRequest(BaseModel):
    """Query request model."""

    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "query": "What are the data protection clauses?",
                "query_type": "clause_search",
                "conversation_id": "conv-12345",
                "max_results": 5,
                "document_types": ["agreement"],
                "jurisdiction": "US-CA",
            }
        }
    )

    query: str = Field(..., description="User query")
    query_type: Optional[QueryType] = Field(default=QueryType.LEGAL_SEARCH)
    conversation_id: Optional[str] = Field(None, description="Conversation/session identifier")
    max_results: int = Field(default=5, ge=1, le=20)
    document_types: Optional[List[str]] = Field(None, description="Filter by doc types")
    jurisdiction: Optional[str] = Field(None, description="Filter by jurisdiction")
    context: Optional[Dict[str, Any]] = Field(None, description="Additional context")
    metadata_filters: Optional[Dict[str, Any]] = Field(None, description="Metadata filters")


class QueryResponse(BaseModel):
    """Query response model."""

    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "query_id": "Q-2024-001",
                "query": "What are the data protection clauses?",
                "route": "compliance_check",
                "conversation_id": "conv-12345",
                "memory_summary": "User previously asked about obligations. Current focus: data protection details.",
                "retrieved_documents": [],
                "answer": "The data protection clauses state...",
                "confidence_score": 0.92,
                "sources": ["DOC-2024-001"],
            }
        }
    )

    query_id: str = Field(..., description="Unique query identifier")
    query: str
    route: str = Field(..., description="Routing decision")
    conversation_id: Optional[str] = Field(None, description="Conversation ID for memory context")
    memory_summary: Optional[str] = Field(None, description="Conversation summary from memory")
    retrieved_documents: List[Dict[str, Any]] = Field(default_factory=list)
    answer: str = Field(..., description="Generated answer")
    confidence_score: float = Field(..., ge=0, le=1)
    sources: List[str] = Field(default_factory=list)
    metadata: Dict[str, Any] = Field(default_factory=dict)


class HealthCheckResponse(BaseModel):
    """Health check response."""

    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "status": "healthy",
                "version": "1.0.0",
                "components": {
                    "vector_store": "healthy",
                    "llm": "healthy",
                },
            }
        }
    )

    status: str = Field(..., description="Service status")
    version: str = Field(..., description="API version")
    components: Dict[str, str] = Field(default_factory=dict)
