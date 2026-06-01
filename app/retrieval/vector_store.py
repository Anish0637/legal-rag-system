"""Document retrieval and vector store management with Pinecone."""
import logging
import re
import time
from collections import Counter
from typing import Any, Dict, List, Optional

from pinecone import Pinecone, ServerlessSpec
from langchain_openai import OpenAIEmbeddings

from app.config.settings import settings
from app.schemas.document import DocumentChunk, DocumentMetadata, RetrievalResult

logger = logging.getLogger(__name__)


class VectorStore:
    """Production-grade vector store using Pinecone."""

    def __init__(self):
        """Initialize Pinecone vector store."""
        self.embeddings = OpenAIEmbeddings(
            model=settings.EMBEDDING_MODEL,
            openai_api_key=settings.OPENAI_API_KEY,
        )

        # Initialize Pinecone client
        self.pc = Pinecone(api_key=settings.PINECONE_API_KEY)
        
        # Get or create index
        self.index_name = settings.PINECONE_INDEX_NAME
        self._ensure_index_exists()
        
        # Get index reference
        self.index = self.pc.Index(self.index_name)
        self.index_metric = self._get_index_metric()
        
        logger.info(f"Initialized Pinecone vector store with index: {self.index_name}")

    def _get_index_metric(self) -> str:
        """Get the configured metric for the active Pinecone index."""
        try:
            description = self.pc.describe_index(self.index_name)
            metric = getattr(description, "metric", None)
            if isinstance(description, dict):
                metric = description.get("metric", metric)
            return str(metric or "").lower()
        except Exception as exc:
            logger.warning(f"Unable to determine index metric for {self.index_name}: {exc}")
            return ""

    def _ensure_index_exists(self) -> None:
        """Ensure Pinecone index exists, create if not."""
        try:
            # List existing indexes
            existing_indexes = self.pc.list_indexes()
            if hasattr(existing_indexes, "indexes"):
                # Newer Pinecone SDK returns an IndexList object.
                index_names = [
                    idx.name if hasattr(idx, "name") else idx.get("name")
                    for idx in existing_indexes.indexes
                ]
            elif isinstance(existing_indexes, dict):
                # Older SDK response shape.
                index_names = [idx.get("name") for idx in existing_indexes.get("indexes", [])]
            else:
                # Fallback for iterable responses.
                index_names = [
                    idx.name if hasattr(idx, "name") else idx.get("name")
                    for idx in existing_indexes
                ]
            
            if self.index_name not in index_names:
                logger.info(f"Creating Pinecone index: {self.index_name}")
                self.pc.create_index(
                    name=self.index_name,
                    dimension=settings.EMBEDDING_DIMENSION,
                    metric=settings.PINECONE_METRIC,
                    spec=ServerlessSpec(
                        cloud=settings.PINECONE_CLOUD,
                        region=settings.PINECONE_REGION,
                    ),
                )
                # Wait for index to be ready
                while not self.pc.describe_index(self.index_name).status.ready:
                    time.sleep(1)
                logger.info(f"Index {self.index_name} created and ready")
            else:
                logger.info(f"Index {self.index_name} already exists")
        except Exception as e:
            logger.error(f"Error ensuring index exists: {e}")
            raise

    def add_documents(self, documents: List[DocumentChunk]) -> None:
        """Add document chunks to Pinecone vector store."""
        if not documents:
            logger.info("No documents to add")
            return

        try:
            # Generate embeddings for all documents
            logger.info(f"Generating embeddings for {len(documents)} documents")
            embeddings = [
                self.embeddings.embed_query(doc.content) for doc in documents
            ]

            # Prepare vectors for Pinecone
            vectors_to_upsert = []
            for doc, embedding in zip(documents, embeddings):
                effective_date_iso = None
                effective_timestamp = None
                if doc.metadata.effective_date:
                    effective_date_iso = doc.metadata.effective_date.isoformat()
                    effective_timestamp = float(doc.metadata.effective_date.timestamp())

                expiration_date_iso = None
                expiration_timestamp = None
                if doc.metadata.expiration_date:
                    expiration_date_iso = doc.metadata.expiration_date.isoformat()
                    expiration_timestamp = float(doc.metadata.expiration_date.timestamp())

                version_number = self._parse_numeric_version(doc.metadata.version)

                metadata = {
                    "document_id": doc.document_id,
                    "chunk_index": doc.chunk_index,
                    "document_type": doc.metadata.document_type,
                    "version": doc.metadata.version,
                    "version_number": version_number,
                    "jurisdiction": doc.metadata.jurisdiction or "UNKNOWN",
                    "title": doc.metadata.title,
                    "effective_date": effective_date_iso,
                    "effective_timestamp": effective_timestamp,
                    "expiration_date": expiration_date_iso,
                    "expiration_timestamp": expiration_timestamp,
                    "content": doc.content[:5000],  # Store first 5k chars in metadata
                }

                # Promote primitive custom fields to top-level metadata for filterability.
                for key, value in (doc.metadata.custom_fields or {}).items():
                    if key in metadata:
                        continue
                    if isinstance(value, (bool, int, float, str)):
                        metadata[key] = value

                vector_payload: Dict[str, Any] = {
                    "id": doc.chunk_id,
                    "values": embedding,
                    "metadata": metadata,
                }

                if settings.ENABLE_PINECONE_NATIVE_HYBRID:
                    sparse_values = self._build_sparse_vector(doc.content)
                    if sparse_values["indices"]:
                        vector_payload["sparse_values"] = sparse_values

                vectors_to_upsert.append(vector_payload)

            # Batch upsert to Pinecone (max 100 vectors per request)
            batch_size = 100
            for i in range(0, len(vectors_to_upsert), batch_size):
                batch = vectors_to_upsert[i : i + batch_size]
                self.index.upsert(vectors=batch)
                logger.info(f"Upserted batch {i//batch_size + 1}")

            logger.info(f"Successfully added {len(documents)} document chunks to Pinecone")
        except Exception as e:
            logger.error(f"Error adding documents to vector store: {e}")
            raise

    def _parse_numeric_version(self, version: str) -> Optional[float]:
        """Parse semantic-like version strings into numeric values for range filters."""
        if not version:
            return None
        match = re.search(r"(\d+(?:\.\d+)?)", str(version))
        if not match:
            return None
        try:
            return float(match.group(1))
        except ValueError:
            return None

    def search(
        self,
        query: str,
        top_k: int = 5,
        metadata_filters: Optional[Dict[str, Any]] = None,
    ) -> List[RetrievalResult]:
        """Search for relevant documents using hybrid dense+lexical ranking."""
        try:
            logger.info(f"Searching for: {query[:50]}...")
            
            # Generate query embedding
            query_embedding = self.embeddings.embed_query(query)

            # Build filter expression if provided
            filter_expr = self._build_metadata_filter(metadata_filters)

            candidate_k = top_k
            if settings.ENABLE_HYBRID_SEARCH:
                candidate_k = min(max(top_k * settings.HYBRID_CANDIDATE_MULTIPLIER, top_k), 50)

            # Query Pinecone (native hybrid when enabled and compatible).
            use_native_hybrid = self._can_use_native_hybrid()
            if use_native_hybrid:
                query_sparse = self._build_sparse_vector(query)
                results = self.index.query(
                    vector=query_embedding,
                    sparse_vector=query_sparse,
                    top_k=candidate_k,
                    include_metadata=True,
                    filter=filter_expr,
                )
            else:
                results = self.index.query(
                    vector=query_embedding,
                    top_k=candidate_k,
                    include_metadata=True,
                    filter=filter_expr,
                )

            # Process results
            retrieved = []
            if results and results.get("matches"):
                query_terms = self._tokenize_text(query)
                for match in results["matches"]:
                    metadata_dict = match.get("metadata", {})
                    content = metadata_dict.get("content", "")
                    raw_score = float(match.get("score", 0.0))
                    dense_score = min(max(raw_score, 0.0), 1.0)
                    hybrid_score = dense_score

                    if settings.ENABLE_HYBRID_SEARCH and not use_native_hybrid:
                        lexical_score = self._compute_lexical_score(query_terms, content)
                        hybrid_score = self._fuse_dense_and_lexical_scores(
                            dense_score=dense_score,
                            lexical_score=lexical_score,
                        )
                    
                    retrieval_result = RetrievalResult(
                        chunk_id=match.get("id", ""),
                        document_id=metadata_dict.get("document_id", ""),
                        content=content,
                        metadata=DocumentMetadata(
                            document_id=metadata_dict.get("document_id", ""),
                            title=metadata_dict.get("title", ""),
                            document_type=metadata_dict.get("document_type", "other"),
                            version=metadata_dict.get("version", "1.0"),
                            jurisdiction=metadata_dict.get("jurisdiction"),
                        ),
                        relevance_score=hybrid_score,
                    )
                    retrieved.append(retrieval_result)

            if settings.ENABLE_HYBRID_SEARCH and retrieved:
                retrieved = sorted(retrieved, key=lambda doc: doc.relevance_score, reverse=True)[:top_k]

            logger.info(f"Retrieved {len(retrieved)} relevant documents")
            return retrieved
        except Exception as e:
            logger.error(f"Error searching vector store: {e}")
            return []

    def _tokenize_text(self, text: str) -> List[str]:
        """Tokenize text into normalized terms for lexical matching."""
        return [term for term in re.findall(r"[a-z0-9]+", text.lower()) if len(term) > 2]

    def _build_sparse_vector(self, text: str) -> Dict[str, List[float] | List[int]]:
        """Build a sparse vector payload for Pinecone from hashed term frequencies."""
        terms = self._tokenize_text(text)
        if not terms:
            return {"indices": [], "values": []}

        counts = Counter(terms)
        sparse_items: Dict[int, float] = {}

        for term, frequency in counts.most_common(settings.SPARSE_MAX_TERMS):
            index = hash(term) % settings.SPARSE_VOCAB_SIZE
            sparse_items[index] = sparse_items.get(index, 0.0) + float(frequency)

        indices = sorted(sparse_items.keys())
        values = [sparse_items[idx] for idx in indices]
        return {"indices": indices, "values": values}

    def _can_use_native_hybrid(self) -> bool:
        """Return True when native sparse+dense hybrid can be used safely."""
        if not settings.ENABLE_PINECONE_NATIVE_HYBRID:
            return False
        if self.index_metric != "dotproduct":
            logger.warning(
                "Native Pinecone hybrid requires dotproduct metric; "
                f"current index metric is '{self.index_metric or 'unknown'}'. Falling back to app-layer hybrid."
            )
            return False
        return True

    def _compute_lexical_score(self, query_terms: List[str], content: str) -> float:
        """Compute a lightweight lexical overlap score between query and content."""
        if not query_terms or not content:
            return 0.0

        query_counts = Counter(query_terms)
        content_counts = Counter(self._tokenize_text(content))

        overlap = 0
        for term, count in query_counts.items():
            overlap += min(count, content_counts.get(term, 0))

        return overlap / max(sum(query_counts.values()), 1)

    def _fuse_dense_and_lexical_scores(self, dense_score: float, lexical_score: float) -> float:
        """Fuse dense and lexical scores into a single hybrid relevance score."""
        lexical_weight = min(max(settings.HYBRID_LEXICAL_WEIGHT, 0.0), 1.0)
        dense_weight = 1.0 - lexical_weight
        dense_component = min(max(dense_score, 0.0), 1.0)
        lexical_component = min(max(lexical_score, 0.0), 1.0)
        return (dense_component * dense_weight) + (lexical_component * lexical_weight)

    def delete_document(self, document_id: str) -> None:
        """Delete all chunks of a document from Pinecone."""
        try:
            logger.info(f"Deleting document: {document_id}")
            
            # Query to find all chunks for this document
            results = self.index.query(
                vector=[0.0] * settings.EMBEDDING_DIMENSION,
                top_k=10000,
                include_metadata=True,
                filter={"document_id": {"$eq": document_id}},
            )
            
            # Delete matching chunks
            if results and results.get("matches"):
                chunk_ids = [match.get("id") for match in results["matches"]]
                if chunk_ids:
                    self.index.delete(ids=chunk_ids)
                    logger.info(f"Deleted {len(chunk_ids)} chunks for document {document_id}")
        except Exception as e:
            logger.error(f"Error deleting document: {e}")
            raise

    def _build_metadata_filter(
        self, metadata_filters: Optional[Dict[str, Any]]
    ) -> Optional[Dict[str, Any]]:
        """Build Pinecone metadata filter from filters dict."""
        if not metadata_filters:
            return None

        filter_dict: Dict[str, Any] = {}
        allowed_ops = {"$eq", "$ne", "$gt", "$gte", "$lt", "$lte", "$in", "$nin"}

        for key, value in metadata_filters.items():
            # Backward-compatible path: scalar values are treated as equality filters.
            if not isinstance(value, dict):
                filter_dict[key] = {"$eq": value}
                continue

            # Operator path: allow a safe subset of Pinecone operators.
            op_filter: Dict[str, Any] = {}
            for op, op_value in value.items():
                if op in allowed_ops:
                    op_filter[op] = op_value

            if op_filter:
                filter_dict[key] = op_filter

        return filter_dict if filter_dict else None

    def get_document_chunks(self, document_id: str) -> List[Dict[str, Any]]:
        """Get all chunks for a specific document."""
        try:
            logger.info(f"Getting chunks for document: {document_id}")
            
            results = self.index.query(
                vector=[0.0] * settings.EMBEDDING_DIMENSION,
                top_k=10000,
                include_metadata=True,
                filter={"document_id": {"$eq": document_id}},
            )

            chunks = []
            if results and results.get("matches"):
                for match in results["matches"]:
                    metadata = match.get("metadata", {})
                    chunks.append(
                        {
                            "chunk_id": match.get("id", ""),
                            "content": metadata.get("content", ""),
                            "metadata": metadata,
                        }
                    )

            return chunks
        except Exception as e:
            logger.error(f"Error getting document chunks: {e}")
            return []

    def health_check(self) -> bool:
        """Check if vector store is healthy."""
        try:
            stats = self.index.describe_index_stats()
            logger.info(f"Vector store health check passed. Stats: {stats}")
            return True
        except Exception as e:
            logger.error(f"Vector store health check failed: {e}")
            return False


# Global vector store instance
vector_store = VectorStore()

