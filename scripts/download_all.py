#!/usr/bin/env python3
"""Script to download all Zurich Gemeinderat parliamentary data."""

import argparse
import logging
import sys

# Add project root to path
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent.parent))

from src.downloader import Downloader


def main():
    parser = argparse.ArgumentParser(
        description="Download Zurich Gemeinderat parliamentary data from the PARIS API"
    )
    parser.add_argument(
        "--skip-documents",
        action="store_true",
        help="Skip downloading PDF documents (can be large)",
    )
    parser.add_argument(
        "--step",
        choices=["sitzungen", "geschaefte", "abstimmungen", "dokumente", "all"],
        default="all",
        help="Run only a specific download step (default: all)",
    )
    parser.add_argument(
        "--max-docs",
        type=int,
        default=None,
        help="Limit number of documents to download",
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

    downloader = Downloader()

    if args.step == "all":
        summary = downloader.download_all(skip_documents=args.skip_documents)
        print(f"\nDownload summary: {summary}")
    elif args.step == "sitzungen":
        guids = downloader.download_sitzungen()
        print(f"\nDownloaded {len(guids)} sessions")
    elif args.step == "geschaefte":
        doc_refs = downloader.download_geschaefte()
        print(f"\nDownloaded Geschaefte, found {len(doc_refs)} document refs")
    elif args.step == "abstimmungen":
        count = downloader.download_abstimmungen()
        print(f"\nDownloaded {count} vote records")
    elif args.step == "dokumente":
        count = downloader.download_documents(max_docs=args.max_docs)
        print(f"\nDownloaded {count} documents")


if __name__ == "__main__":
    main()
