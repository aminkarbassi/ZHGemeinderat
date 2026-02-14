#!/usr/bin/env python3
"""Script to evaluate the RAG system."""

import argparse
import logging
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))

from src.evaluator import run_evaluation


def main():
    parser = argparse.ArgumentParser(description="Evaluate the Gemeinderat RAG system")
    parser.add_argument(
        "--with-answers",
        action="store_true",
        help="Also evaluate answer quality (requires OpenAI API, costs money)",
    )
    parser.add_argument(
        "--model",
        default="gpt-4o",
        help="Model for answer generation and judging (default: gpt-4o)",
    )
    parser.add_argument(
        "--verbose", "-v",
        action="store_true",
    )
    args = parser.parse_args()

    logging.basicConfig(
        level=logging.DEBUG if args.verbose else logging.INFO,
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
    )

    run_evaluation(eval_answers=args.with_answers, model=args.model)


if __name__ == "__main__":
    main()
