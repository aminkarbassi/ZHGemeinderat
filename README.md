# Gemeinderat Zürich — Parliamentary RAG System

A Retrieval-Augmented Generation (RAG) system for searching and querying Zurich City Council (Gemeinderat) parliamentary data — including motions, votings, and individual council member votes — since May 2022.

Built on the [PARIS API](https://www.gemeinderat-zuerich.ch/api/) (Parlamentsinformationssystem) of the City of Zurich.

## Features

- **Full-text search** across 2,400+ council business items (Geschäfte) — motions, postulates, questions, directives
- **Vote lookup** for 2,000+ roll-call votes, including per-person breakdown by name and party
- **RAG-powered Q&A** — ask natural language questions in German or English
- **Streamlit web UI** with example questions, source citations, and vote detail drill-down
- **Evaluation pipeline** with retrieval metrics and LLM-as-judge answer scoring

## Data

| Source | Records | Description |
|--------|---------|-------------|
| Geschäfte | ~2,400 | Council business items (postulates, motions, directives, etc.) |
| Abstimmungen | ~2,000 | Roll-call votes with per-person results (125 members) |
| Sitzungen | ~180 | Council sessions since May 2022 |
| Dokumente | ~10,000 | PDF documents linked to business items |

## Quickstart

### 1. Install

```bash
python -m venv .venv
source .venv/bin/activate
pip install -e ".[ui]"
```

### 2. Download data

```bash
# Download sessions, business items, and votes (takes ~5 min)
python scripts/download_all.py --skip-documents

# Parse XML into structured JSON
python scripts/parse_all.py

# Optionally download PDF documents (10K+ files, takes hours)
python scripts/download_all.py --step dokumente --max-docs 500
```

### 3. Index into vector store

```bash
export OPENAI_API_KEY='sk-...'
python scripts/index_all.py --reset
```

### 4. Run the app

```bash
streamlit run app.py
```

### 5. Evaluate

```bash
# Retrieval quality only (no LLM cost)
python scripts/evaluate.py

# Full evaluation with LLM-as-judge
python scripts/evaluate.py --with-answers
```

## Project Structure

```
├── app.py                  # Streamlit web UI
├── pyproject.toml
├── src/
│   ├── config.py           # API URLs, paths, settings
│   ├── api_client.py       # PARIS API client with pagination
│   ├── downloader.py       # Data download orchestrator (resumable)
│   ├── parser.py           # XML → structured JSON
│   ├── models.py           # Dataclasses (Geschaeft, Abstimmung, Stimmabgabe)
│   ├── chunker.py          # Text chunking for RAG
│   ├── indexer.py          # ChromaDB + OpenAI embeddings
│   ├── retriever.py        # Vector search + context assembly
│   ├── rag.py              # End-to-end RAG pipeline (GPT-4o)
│   └── evaluator.py        # Retrieval + answer evaluation
├── scripts/
│   ├── download_all.py     # CLI: download from PARIS API
│   ├── parse_all.py        # CLI: parse raw XML
│   ├── index_all.py        # CLI: chunk, embed, index
│   └── evaluate.py         # CLI: run evaluation
└── data/                   # Created at runtime, not in git
    ├── raw/                # XML + PDFs from API
    ├── processed/          # Structured JSON
    └── chroma_db/          # Vector store
```

## Architecture

```
PARIS API ──► download ──► raw XML/PDF
                              │
                         parse (XML→JSON)
                              │
                         chunk (text splitting)
                              │
                         embed (OpenAI text-embedding-3-small)
                              │
                         index (ChromaDB)
                              │
User question ──► retrieve (vector search) ──► GPT-4o ──► answer with citations
```

## Example Questions

- *Wie hat die SP bei der Abstimmung über Energiekostenzulagen abgestimmt?*
- *Welche Postulate zum Thema Velo wurden eingereicht?*
- *Wer hat gegen die Veloförderung gestimmt?*
- *Was sind die neuesten Weisungen des Hochbaudepartements?*

## Tech Stack

- **Data source:** PARIS API (CQL queries, XML responses)
- **Embeddings:** OpenAI `text-embedding-3-small`
- **Vector store:** ChromaDB (persistent, local)
- **LLM:** GPT-4o (answer generation)
- **UI:** Streamlit
- **PDF extraction:** pdfplumber

## License

Data is publicly available via the [City of Zurich Open Data](https://data.stadt-zuerich.ch/dataset/parlamentsdienste_paris_api) initiative.
