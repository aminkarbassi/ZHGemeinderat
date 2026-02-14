"""Retriever for Zurich Gemeinderat RAG system.

Searches ChromaDB for relevant chunks and assembles context for the LLM.
"""

from __future__ import annotations

import logging
from pathlib import Path

from src.config import DATA_DIR
from src.indexer import CHROMA_DIR, COLLECTION_NAME, get_collection

logger = logging.getLogger(__name__)


def retrieve(
    query: str,
    n_results: int = 10,
    source_filter: str | None = None,
    chroma_dir: Path = CHROMA_DIR,
    collection_name: str = COLLECTION_NAME,
) -> list[dict]:
    """Retrieve relevant chunks for a query.

    Args:
        query: Natural language search query
        n_results: Number of results to return
        source_filter: Optional filter by source type ('geschaeft' or 'abstimmung')
        chroma_dir: Path to ChromaDB storage
        collection_name: ChromaDB collection name

    Returns:
        List of dicts with 'id', 'text', 'metadata', 'distance' keys
    """
    collection = get_collection(chroma_dir, collection_name)

    where_filter = None
    if source_filter:
        where_filter = {"source": source_filter}

    results = collection.query(
        query_texts=[query],
        n_results=n_results,
        where=where_filter,
        include=["documents", "metadatas", "distances"],
    )

    chunks = []
    if results["ids"] and results["ids"][0]:
        for i, chunk_id in enumerate(results["ids"][0]):
            chunks.append({
                "id": chunk_id,
                "text": results["documents"][0][i],
                "metadata": results["metadatas"][0][i],
                "distance": results["distances"][0][i],
            })

    logger.info("Retrieved %d chunks for query: %s", len(chunks), query[:80])
    return chunks


def build_context(chunks: list[dict], max_context_chars: int = 12000) -> str:
    """Build a context string from retrieved chunks for the LLM.

    Formats chunks with metadata headers and truncates to fit context window.
    """
    parts = []
    total_chars = 0

    for i, chunk in enumerate(chunks):
        meta = chunk["metadata"]
        source = meta.get("source", "")
        gr_nr = meta.get("gr_nr", "")
        datum = meta.get("beginn", "") or meta.get("sitzung_datum", "")

        header = f"[Quelle {i+1}: {source.upper()} {gr_nr}"
        if datum:
            header += f" | {datum}"
        header += "]"

        section = f"{header}\n{chunk['text']}\n"

        if total_chars + len(section) > max_context_chars:
            break

        parts.append(section)
        total_chars += len(section)

    return "\n---\n".join(parts)
