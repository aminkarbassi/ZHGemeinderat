#!/usr/bin/env python3
"""Script to chunk and index all parsed data into ChromaDB."""

import argparse
import logging
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))

from src.chunker import create_all_chunks
from src.indexer import index_chunks


def main():
    parser = argparse.ArgumentParser(
        description="Chunk and index Zurich Gemeinderat data into ChromaDB"
    )
    parser.add_argument(
        "--no-pdfs",
        action="store_true",
        help="Skip PDF text extraction (faster, uses only protocol text)",
    )
    parser.add_argument(
        "--reset",
        action="store_true",
        help="Delete existing index and rebuild from scratch",
    )
    parser.add_argument(
        "--batch-size",
        type=int,
        default=100,
        help="Embedding batch size (default: 100)",
    )
    parser.add_argument(
        "--verbose", "-v",
        action="store_true",
        help="Enable debug logging",
    )
    args = parser.parse_args()

    logging.basicConfig(
        level=logging.DEBUG if args.verbose else logging.INFO,
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
    )

    print("Creating chunks...")
    chunks = create_all_chunks(include_pdfs=not args.no_pdfs)

    print(f"\nTotal chunks: {len(chunks)}")
    geschaeft_chunks = [c for c in chunks if c["metadata"]["source"] == "geschaeft"]
    abstimmung_chunks = [c for c in chunks if c["metadata"]["source"] == "abstimmung"]
    print(f"  Geschaeft chunks: {len(geschaeft_chunks)}")
    print(f"  Abstimmung chunks: {len(abstimmung_chunks)}")

    # Show sample chunks
    if geschaeft_chunks:
        print(f"\nSample Geschaeft chunk ({len(geschaeft_chunks[0]['text'])} chars):")
        print(geschaeft_chunks[0]["text"][:200] + "...")

    if abstimmung_chunks:
        print(f"\nSample Abstimmung chunk ({len(abstimmung_chunks[0]['text'])} chars):")
        print(abstimmung_chunks[0]["text"][:200] + "...")

    print(f"\nIndexing {len(chunks)} chunks into ChromaDB...")
    count = index_chunks(chunks, batch_size=args.batch_size, reset=args.reset)
    print(f"\nDone! Indexed {count} chunks.")


if __name__ == "__main__":
    main()
