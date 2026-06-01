"""Document storage and management."""
import json
import logging
from pathlib import Path
from typing import List, Optional

from app.config.settings import settings
from app.schemas.document import Document, DocumentMetadata

logger = logging.getLogger(__name__)


class DocumentStorage:
    """Manages document persistence."""

    def __init__(self, storage_path: Optional[Path] = None):
        """Initialize document storage."""
        self.storage_path = storage_path or settings.DOCUMENT_STORAGE_PATH
        self.storage_path.mkdir(parents=True, exist_ok=True)
        self.metadata_file = self.storage_path / "metadata.jsonl"

    def save_document(self, document: Document) -> None:
        """Save document to storage."""
        doc_id = document.metadata.document_id

        # Save content
        content_file = self.storage_path / f"{doc_id}.txt"
        with open(content_file, "w", encoding="utf-8") as f:
            f.write(document.content)

        # Append metadata
        metadata_line = document.metadata.model_dump_json() + "\n"
        with open(self.metadata_file, "a", encoding="utf-8") as f:
            f.write(metadata_line)

        logger.info(f"Saved document {doc_id} to storage")

    def get_document(self, document_id: str) -> Optional[Document]:
        """Retrieve document from storage."""
        content_file = self.storage_path / f"{document_id}.txt"

        if not content_file.exists():
            logger.warning(f"Document {document_id} not found")
            return None

        with open(content_file, "r", encoding="utf-8") as f:
            content = f.read()

        # Get metadata
        metadata = self._get_metadata(document_id)
        if not metadata:
            logger.warning(f"Metadata for {document_id} not found")
            return None

        return Document(content=content, metadata=metadata)

    def delete_document(self, document_id: str) -> None:
        """Delete document from storage."""
        content_file = self.storage_path / f"{document_id}.txt"

        if content_file.exists():
            content_file.unlink()

        # Rewrite metadata file without deleted document
        self._remove_metadata(document_id)
        logger.info(f"Deleted document {document_id}")

    def list_documents(self) -> List[DocumentMetadata]:
        """List all documents with their metadata."""
        documents = []

        if not self.metadata_file.exists():
            return documents

        with open(self.metadata_file, "r", encoding="utf-8") as f:
            for line in f:
                if line.strip():
                    try:
                        data = json.loads(line)
                        metadata = DocumentMetadata(**data)
                        documents.append(metadata)
                    except (json.JSONDecodeError, ValueError) as e:
                        logger.error(f"Error parsing metadata: {e}")

        return documents

    def _get_metadata(self, document_id: str) -> Optional[DocumentMetadata]:
        """Get metadata for a specific document."""
        if not self.metadata_file.exists():
            return None

        with open(self.metadata_file, "r", encoding="utf-8") as f:
            for line in f:
                if line.strip():
                    try:
                        data = json.loads(line)
                        if data.get("document_id") == document_id:
                            return DocumentMetadata(**data)
                    except (json.JSONDecodeError, ValueError):
                        pass

        return None

    def _remove_metadata(self, document_id: str) -> None:
        """Remove metadata for a specific document."""
        if not self.metadata_file.exists():
            return

        temp_file = self.metadata_file.with_suffix(".tmp")

        with open(self.metadata_file, "r", encoding="utf-8") as f_in:
            with open(temp_file, "w", encoding="utf-8") as f_out:
                for line in f_in:
                    if line.strip():
                        try:
                            data = json.loads(line)
                            if data.get("document_id") != document_id:
                                f_out.write(line)
                        except json.JSONDecodeError:
                            f_out.write(line)

        temp_file.replace(self.metadata_file)


# Global document storage instance
document_storage = DocumentStorage()
