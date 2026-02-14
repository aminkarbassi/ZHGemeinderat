"""ChromaDB indexer with OpenAI embeddings for Zurich Gemeinderat RAG."""

from __future__ import annotations

import logging
import os
from pathlib import Path

import chromadb
from chromadb.utils.embedding_functions import OpenAIEmbeddingFunction

from src.config import DATA_DIR

logger = logging.getLogger(__name__)

CHROMA_DIR = DATA_DIR / "chroma_db"
COLLECTION_NAME = "gemeinderat_zurich"


def get_embedding_function() -> OpenAIEmbeddingFunction:
    """Create OpenAI embedding function for ChromaDB."""
    api_key = os.environ.get("OPENAI_API_KEY")
    if not api_key:
        raise ValueError(
            "OPENAI_API_KEY environment variable is required. "
            "Set it with: export OPENAI_API_KEY='sk-...'"
        )
    return OpenAIEmbeddingFunction(
        api_key=api_key,
        model_name="text-embedding-3-small",
    )


def get_collection(
    chroma_dir: Path = CHROMA_DIR,
    collection_name: str = COLLECTION_NAME,
) -> chromadb.Collection:
    """Get or create a ChromaDB collection with OpenAI embeddings."""
    client = chromadb.PersistentClient(path=str(chroma_dir))
    embedding_fn = get_embedding_function()

    collection = client.get_or_create_collection(
        name=collection_name,
        embedding_function=embedding_fn,
        metadata={"hnsw:space": "cosine"},
    )
    return collection


def index_chunks(
    chunks: list[dict],
    chroma_dir: Path = CHROMA_DIR,
    collection_name: str = COLLECTION_NAME,
    batch_size: int = 100,
    reset: bool = False,
) -> int:
    """Index chunks into ChromaDB.

    Args:
        chunks: List of chunk dicts with 'id', 'text', and 'metadata' keys
        chroma_dir: Path to ChromaDB storage directory
        collection_name: Name of the ChromaDB collection
        batch_size: Number of chunks to embed per API call
        reset: If True, delete existing collection first

    Returns:
        Number of chunks indexed
    """
    client = chromadb.PersistentClient(path=str(chroma_dir))
    embedding_fn = get_embedding_function()

    if reset:
        try:
            client.delete_collection(collection_name)
            logger.info("Deleted existing collection '%s'", collection_name)
        except ValueError:
            pass

    collection = client.get_or_create_collection(
        name=collection_name,
        embedding_function=embedding_fn,
        metadata={"hnsw:space": "cosine"},
    )

    # Sanitize metadata: ChromaDB only accepts str, int, float, bool
    def sanitize_metadata(meta: dict) -> dict:
        sanitized = {}
        for k, v in meta.items():
            if v is None:
                sanitized[k] = ""
            elif isinstance(v, (str, int, float, bool)):
                sanitized[k] = v
            else:
                sanitized[k] = str(v)
        return sanitized

    total = 0
    for i in range(0, len(chunks), batch_size):
        batch = chunks[i : i + batch_size]

        ids = [c["id"] for c in batch]
        documents = [c["text"] for c in batch]
        metadatas = [sanitize_metadata(c["metadata"]) for c in batch]

        collection.upsert(
            ids=ids,
            documents=documents,
            metadatas=metadatas,
        )

        total += len(batch)
        logger.info("Indexed %d / %d chunks", total, len(chunks))

    logger.info("Indexing complete. Collection has %d documents.", collection.count())
    return total
