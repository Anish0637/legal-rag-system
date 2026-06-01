"""Utility functions and helpers."""
import hashlib
import json
import logging
from typing import List, Optional

from app.schemas.document import Document, DocumentChunk, DocumentMetadata

logger = logging.getLogger(__name__)


def chunk_document(
    document: Document, chunk_size: int = 1000, overlap: int = 200
) -> List[DocumentChunk]:
    """Split document into overlapping chunks."""
    chunks = []
    content = document.content
    chunk_index = 0

    for i in range(0, len(content), chunk_size - overlap):
        chunk_content = content[i : i + chunk_size]

        if len(chunk_content.strip()) > 50:  # Skip very small chunks
            chunk_id = f"{document.metadata.document_id}-{chunk_index}"

            chunk = DocumentChunk(
                chunk_id=chunk_id,
                document_id=document.metadata.document_id,
                content=chunk_content,
                chunk_index=chunk_index,
                metadata=document.metadata,
            )
            chunks.append(chunk)
            chunk_index += 1

    logger.info(
        f"Chunked document {document.metadata.document_id} "
        f"into {len(chunks)} chunks"
    )
    return chunks


def calculate_document_hash(content: str) -> str:
    """Calculate SHA-256 hash of document content."""
    return hashlib.sha256(content.encode()).hexdigest()


def validate_document(document: Document) -> tuple[bool, Optional[str]]:
    """Validate document structure and content."""
    if not document.content or len(document.content.strip()) == 0:
        return False, "Document content cannot be empty"

    if len(document.content) > 50000000:  # 50MB limit
        return False, "Document exceeds maximum size (50MB)"

    if not document.metadata.document_id:
        return False, "Document ID is required"

    if not document.metadata.title:
        return False, "Document title is required"

    return True, None


def format_citations(content: str, sources: List[str]) -> str:
    """Format citations in generated content."""
    formatted = content

    for source in sources:
        formatted += f"\n\nSource: {source}"

    return formatted


def escape_json(data: dict) -> str:
    """Safely escape JSON data."""
    return json.dumps(data, ensure_ascii=True)


def parse_query_filters(query: str) -> dict:
    """Extract filters from natural language query."""
    filters = {}

    # Check for jurisdiction filter
    if "us " in query.lower():
        filters["jurisdiction"] = "US"
    elif "california" in query.lower():
        filters["jurisdiction"] = "US-CA"
    elif "uk" in query.lower() or "united kingdom" in query.lower():
        filters["jurisdiction"] = "UK"
    elif "eu" in query.lower() or "europe" in query.lower():
        filters["jurisdiction"] = "EU"

    # Check for document type
    if "contract" in query.lower():
        filters["document_type"] = "contract"
    elif "policy" in query.lower():
        filters["document_type"] = "policy"
    elif "agreement" in query.lower():
        filters["document_type"] = "agreement"

    return filters


def generate_audit_log(
    query_id: str,
    user_id: str,
    action: str,
    details: Optional[dict] = None
) -> dict:
    """Generate audit log entry."""
    from datetime import datetime, timezone

    return {
        "query_id": query_id,
        "user_id": user_id,
        "action": action,
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "details": details or {},
    }
