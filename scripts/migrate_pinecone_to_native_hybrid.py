#!/usr/bin/env python3
"""Migrate existing documents to a new Pinecone dotproduct index with sparse vectors."""

from __future__ import annotations

import argparse
import re
import sys
import time
from collections import Counter
from dataclasses import dataclass
from typing import Dict, List

from langchain_openai import OpenAIEmbeddings
from pinecone import Pinecone, ServerlessSpec
from pinecone.errors import NotFoundError

from app.config.settings import settings
from app.storage.document_storage import document_storage
from app.utils.helpers import chunk_document


@dataclass
class MigrationStats:
    documents: int = 0
    chunks: int = 0
    batches: int = 0


def tokenize_text(text: str) -> List[str]:
    """Tokenize text into normalized terms for sparse vector creation."""
    return [term for term in re.findall(r"[a-z0-9]+", text.lower()) if len(term) > 2]


def build_sparse_vector(text: str, vocab_size: int, max_terms: int) -> Dict[str, List[float] | List[int]]:
    """Build hashed sparse vector payload for Pinecone native hybrid search."""
    terms = tokenize_text(text)
    if not terms:
        return {"indices": [], "values": []}

    counts = Counter(terms)
    sparse_items: Dict[int, float] = {}

    for term, frequency in counts.most_common(max_terms):
        index = hash(term) % vocab_size
        sparse_items[index] = sparse_items.get(index, 0.0) + float(frequency)

    indices = sorted(sparse_items.keys())
    values = [sparse_items[idx] for idx in indices]
    return {"indices": indices, "values": values}


def ensure_index(pc: Pinecone, index_name: str, metric: str) -> None:
    """Create target index if needed."""
    existing_indexes = pc.list_indexes()
    if hasattr(existing_indexes, "indexes"):
        names = [idx.name if hasattr(idx, "name") else idx.get("name") for idx in existing_indexes.indexes]
    elif isinstance(existing_indexes, dict):
        names = [idx.get("name") for idx in existing_indexes.get("indexes", [])]
    else:
        names = [idx.name if hasattr(idx, "name") else idx.get("name") for idx in existing_indexes]

    if index_name in names:
        return

    pc.create_index(
        name=index_name,
        dimension=settings.EMBEDDING_DIMENSION,
        metric=metric,
        spec=ServerlessSpec(cloud=settings.PINECONE_CLOUD, region=settings.PINECONE_REGION),
    )

    while True:
        status = pc.describe_index(index_name).status
        if getattr(status, "ready", False):
            break
        time.sleep(1)


def migrate(new_index: str, wipe_target: bool, batch_size: int) -> MigrationStats:
    """Migrate all stored documents to the target index using dense+sparse vectors."""
    if not settings.OPENAI_API_KEY:
        raise RuntimeError("OPENAI_API_KEY is missing")
    if not settings.PINECONE_API_KEY:
        raise RuntimeError("PINECONE_API_KEY is missing")

    pc = Pinecone(api_key=settings.PINECONE_API_KEY)
    ensure_index(pc, new_index, metric="dotproduct")

    index = pc.Index(new_index)

    if wipe_target:
        try:
            index.delete(delete_all=True)
        except NotFoundError:
            # Fresh indexes may not yet contain a default namespace.
            pass

    embeddings = OpenAIEmbeddings(
        model=settings.EMBEDDING_MODEL,
        openai_api_key=settings.OPENAI_API_KEY,
    )

    stats = MigrationStats()
    documents = document_storage.list_documents()
    stats.documents = len(documents)

    for metadata in documents:
        document = document_storage.get_document(metadata.document_id)
        if document is None:
            continue

        chunks = chunk_document(document)
        if not chunks:
            continue

        chunk_embeddings = [embeddings.embed_query(chunk.content) for chunk in chunks]

        vectors = []
        for chunk, embedding in zip(chunks, chunk_embeddings):
            sparse_values = build_sparse_vector(
                chunk.content,
                vocab_size=settings.SPARSE_VOCAB_SIZE,
                max_terms=settings.SPARSE_MAX_TERMS,
            )
            metadata_payload = {
                "document_id": chunk.document_id,
                "chunk_index": chunk.chunk_index,
                "document_type": chunk.metadata.document_type,
                "version": chunk.metadata.version,
                "jurisdiction": chunk.metadata.jurisdiction or "UNKNOWN",
                "title": chunk.metadata.title,
                "content": chunk.content[:5000],
            }
            payload = {
                "id": chunk.chunk_id,
                "values": embedding,
                "metadata": metadata_payload,
            }
            if sparse_values["indices"]:
                payload["sparse_values"] = sparse_values
            vectors.append(payload)

        for offset in range(0, len(vectors), batch_size):
            batch = vectors[offset : offset + batch_size]
            index.upsert(vectors=batch)
            stats.batches += 1

        stats.chunks += len(vectors)

    return stats


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Migrate vectors to Pinecone native hybrid index")
    parser.add_argument(
        "--new-index",
        required=True,
        help="Target Pinecone index name (should use dotproduct metric)",
    )
    parser.add_argument(
        "--wipe-target",
        action="store_true",
        help="Delete all vectors in target index before migration",
    )
    parser.add_argument(
        "--batch-size",
        type=int,
        default=100,
        help="Upsert batch size",
    )
    return parser.parse_args()


def main() -> int:
    args = parse_args()

    if args.batch_size < 1:
        print("batch-size must be >= 1", file=sys.stderr)
        return 2

    stats = migrate(args.new_index, args.wipe_target, args.batch_size)
    print(f"Target index: {args.new_index}")
    print(f"Documents migrated: {stats.documents}")
    print(f"Chunks upserted: {stats.chunks}")
    print(f"Upsert batches: {stats.batches}")
    print("Migration completed")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
