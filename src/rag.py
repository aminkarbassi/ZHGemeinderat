"""End-to-end RAG pipeline for Zurich Gemeinderat parliamentary data."""

from __future__ import annotations

import logging
import os

from openai import OpenAI

from src.retriever import build_context, retrieve

logger = logging.getLogger(__name__)

SYSTEM_PROMPT = """\
Du bist ein Experte für die Zürcher Gemeindepolitik. Du beantwortest Fragen \
über Geschäfte, Abstimmungen und Vorstösse des Gemeinderats der Stadt Zürich \
basierend auf den bereitgestellten Quellen.

Regeln:
- Antworte auf Deutsch, es sei denn, die Frage ist auf Englisch gestellt.
- Stütze dich ausschliesslich auf die bereitgestellten Quellen.
- Nenne immer die Geschäftsnummer (GR-Nr.) und das Datum, wenn verfügbar.
- Wenn nach Abstimmungsverhalten gefragt wird, liste die Personen mit Partei \
  und Stimmverhalten auf.
- Wenn die Quellen keine Antwort liefern, sage das ehrlich.
- Fasse die Antwort prägnant zusammen, mit Quellenverweisen am Ende.
"""


def ask(
    question: str,
    n_results: int = 10,
    source_filter: str | None = None,
    model: str = "gpt-4o",
    max_context_chars: int = 12000,
) -> dict:
    """Ask a question and get a RAG-powered answer.

    Args:
        question: Natural language question about Zurich Gemeinderat
        n_results: Number of chunks to retrieve
        source_filter: Optional filter ('geschaeft' or 'abstimmung')
        model: OpenAI model to use for answer generation
        max_context_chars: Maximum context size to pass to LLM

    Returns:
        Dict with 'answer', 'sources', and 'chunks' keys
    """
    api_key = os.environ.get("OPENAI_API_KEY")
    if not api_key:
        raise ValueError("OPENAI_API_KEY environment variable is required.")

    # Retrieve relevant chunks
    chunks = retrieve(question, n_results=n_results, source_filter=source_filter)

    if not chunks:
        return {
            "answer": "Keine relevanten Quellen gefunden.",
            "sources": [],
            "chunks": [],
        }

    # Build context
    context = build_context(chunks, max_context_chars=max_context_chars)

    # Generate answer
    client = OpenAI(api_key=api_key)
    response = client.chat.completions.create(
        model=model,
        messages=[
            {"role": "system", "content": SYSTEM_PROMPT},
            {
                "role": "user",
                "content": f"Quellen:\n\n{context}\n\n---\n\nFrage: {question}",
            },
        ],
        temperature=0.1,
        max_tokens=2000,
    )

    answer = response.choices[0].message.content

    # Extract source references
    sources = []
    seen = set()
    for chunk in chunks:
        gr_nr = chunk["metadata"].get("gr_nr", "")
        if gr_nr and gr_nr not in seen:
            seen.add(gr_nr)
            sources.append({
                "gr_nr": gr_nr,
                "titel": chunk["metadata"].get("titel", "")
                         or chunk["metadata"].get("geschaeft_titel", ""),
                "source_type": chunk["metadata"].get("source", ""),
                "datum": chunk["metadata"].get("beginn", "")
                         or chunk["metadata"].get("sitzung_datum", ""),
            })

    logger.info("Generated answer for: %s", question[:80])
    return {
        "answer": answer,
        "sources": sources,
        "chunks": chunks,
    }
