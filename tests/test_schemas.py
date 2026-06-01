"""Tests for document schemas."""
import pytest
from datetime import datetime

from app.schemas.document import Document, DocumentMetadata, DocumentType


class TestDocumentMetadata:
    """Test document metadata."""

    def test_create_metadata(self):
        """Test creating document metadata."""
        metadata = DocumentMetadata(
            document_id="DOC-001",
            title="Service Agreement",
            document_type=DocumentType.AGREEMENT,
            version="1.0",
        )

        assert metadata.document_id == "DOC-001"
        assert metadata.title == "Service Agreement"
        assert metadata.version == "1.0"

    def test_metadata_with_optional_fields(self):
        """Test metadata with optional fields."""
        metadata = DocumentMetadata(
            document_id="DOC-002",
            title="Privacy Policy",
            document_type=DocumentType.PRIVACY,
            version="2.1",
            jurisdiction="US-CA",
            department="Legal",
            tags=["privacy", "gdpr", "2024"],
        )

        assert metadata.jurisdiction == "US-CA"
        assert len(metadata.tags) == 3


class TestDocument:
    """Test full document model."""

    def test_create_document(self):
        """Test creating document."""
        metadata = DocumentMetadata(
            document_id="DOC-003",
            title="Employment Contract",
            document_type=DocumentType.CONTRACT,
            version="1.0",
        )

        doc = Document(
            content="This employment contract...",
            metadata=metadata,
        )

        assert doc.content == "This employment contract..."
        assert doc.metadata.document_id == "DOC-003"
