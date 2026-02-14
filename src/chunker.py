"""Text chunking for Zurich Gemeinderat parliamentary data.

Creates text chunks with metadata suitable for embedding and RAG retrieval.
Two types of chunks:
1. Geschaeft chunks — business item description + protocol text
2. Abstimmung chunks — vote summary with per-person voting breakdown
"""

from __future__ import annotations

import json
import logging
from pathlib import Path

from bs4 import BeautifulSoup

from src.config import DOKUMENTE_DIR, PROCESSED_DIR

logger = logging.getLogger(__name__)

# Target chunk size in characters (~500 tokens * 4 chars/token)
CHUNK_SIZE = 2000
CHUNK_OVERLAP = 200


def _html_to_text(html: str) -> str:
    if not html:
        return ""
    soup = BeautifulSoup(html, "html.parser")
    return soup.get_text(separator="\n", strip=True)


def _extract_pdf_text(file_id: str, dokumente_dir: Path = DOKUMENTE_DIR) -> str:
    """Extract text from a downloaded PDF document."""
    pdf_path = dokumente_dir / f"{file_id}.pdf"
    if not pdf_path.exists():
        # Try .bin extension (older downloads)
        pdf_path = dokumente_dir / f"{file_id}.bin"
        if not pdf_path.exists():
            return ""

    try:
        import pdfplumber

        with pdfplumber.open(pdf_path) as pdf:
            pages = []
            for page in pdf.pages:
                text = page.extract_text()
                if text:
                    pages.append(text)
            return "\n\n".join(pages)
    except Exception as e:
        logger.debug("Failed to extract text from %s: %s", pdf_path.name, e)
        return ""


def _split_text(text: str, chunk_size: int = CHUNK_SIZE, overlap: int = CHUNK_OVERLAP) -> list[str]:
    """Split text into overlapping chunks at paragraph boundaries."""
    if len(text) <= chunk_size:
        return [text] if text.strip() else []

    paragraphs = text.split("\n")
    chunks = []
    current = ""

    for para in paragraphs:
        para = para.strip()
        if not para:
            continue

        if len(current) + len(para) + 1 > chunk_size and current:
            chunks.append(current.strip())
            # Keep overlap from end of current chunk
            if overlap > 0 and len(current) > overlap:
                current = current[-overlap:] + "\n" + para
            else:
                current = para
        else:
            current = current + "\n" + para if current else para

    if current.strip():
        chunks.append(current.strip())

    return chunks


def chunk_geschaefte(
    processed_dir: Path = PROCESSED_DIR,
    include_pdfs: bool = True,
) -> list[dict]:
    """Create text chunks from Geschaeft records.

    Each chunk contains:
    - id: unique chunk identifier
    - text: the chunk text
    - metadata: GRNr, date, type, department, submitter, etc.
    """
    geschaefte_path = processed_dir / "geschaefte.json"
    with open(geschaefte_path, encoding="utf-8") as f:
        geschaefte = json.load(f)

    chunks = []
    for g in geschaefte:
        # Build full text for this Geschaeft
        parts = []
        parts.append(f"Geschäft {g['gr_nr']}: {g['titel']}")
        parts.append(f"Art: {g['geschaeftsart']}")
        parts.append(f"Status: {g['status']}")
        if g["departement"]:
            parts.append(f"Departement: {g['departement']}")
        if g["erstunterzeichner"]:
            parts.append(f"Eingereicht von: {g['erstunterzeichner']}")
        if g["mitunterzeichner"]:
            parts.append(f"Mitunterzeichner: {', '.join(g['mitunterzeichner'])}")
        if g["vorberatende_kommission"]:
            parts.append(f"Kommission: {g['vorberatende_kommission']}")
        if g["referendum"]:
            parts.append(f"Referendum: {g['referendum']}")

        header = "\n".join(parts)

        # Collect protocol text from Ablaufschritte
        protocol_parts = []
        doc_file_ids = []
        for ablauf in g["ablaufschritte"]:
            step_text = ""
            if ablauf["name"]:
                step_text += f"\n--- {ablauf['name']} ({ablauf['datum']}) ---\n"
            if ablauf["protokolleintrag_html"]:
                step_text += _html_to_text(ablauf["protokolleintrag_html"])
            if step_text.strip():
                protocol_parts.append(step_text)

            for doc in ablauf["dokumente"]:
                if doc["file_id"]:
                    doc_file_ids.append(doc["file_id"])

        # Extract PDF text if available
        pdf_text = ""
        if include_pdfs and doc_file_ids:
            pdf_texts = []
            for fid in doc_file_ids:
                t = _extract_pdf_text(fid)
                if t:
                    pdf_texts.append(t)
            if pdf_texts:
                pdf_text = "\n\n".join(pdf_texts)

        # Combine all text
        full_text = header
        if protocol_parts:
            full_text += "\n\n" + "\n".join(protocol_parts)
        if pdf_text:
            full_text += "\n\n--- Dokumenttext ---\n" + pdf_text

        # Metadata for all chunks from this Geschaeft
        metadata = {
            "source": "geschaeft",
            "gr_nr": g["gr_nr"],
            "titel": g["titel"],
            "geschaeftsart": g["geschaeftsart"],
            "status": g["status"],
            "beginn": g["beginn"],
            "departement": g["departement"],
            "erstunterzeichner": g["erstunterzeichner"],
        }

        # Split into chunks
        text_chunks = _split_text(full_text)
        for i, chunk_text in enumerate(text_chunks):
            chunks.append({
                "id": f"geschaeft_{g['gr_nr']}_{i}",
                "text": chunk_text,
                "metadata": {**metadata, "chunk_index": i},
            })

    logger.info("Created %d chunks from %d Geschaefte", len(chunks), len(geschaefte))
    return chunks


def chunk_abstimmungen(processed_dir: Path = PROCESSED_DIR) -> list[dict]:
    """Create text chunks from Abstimmung records.

    Each vote becomes one chunk containing:
    - Vote summary (title, result, counts)
    - Per-person voting breakdown grouped by party
    """
    abstimmungen_path = processed_dir / "abstimmungen.json"
    with open(abstimmungen_path, encoding="utf-8") as f:
        abstimmungen = json.load(f)

    chunks = []
    for a in abstimmungen:
        # Build vote summary text
        parts = []
        parts.append(f"Abstimmung: {a['abstimmungstitel']}")
        parts.append(f"Geschäft: {a['geschaeft_gr_nr']} - {a['geschaeft_titel']}")
        parts.append(f"Sitzung: {a['sitzung_titel']} ({a['sitzung_datum'][:10]})")

        if a["anzahl_ja"] is not None:
            parts.append(f"Ergebnis: Ja={a['anzahl_ja']}, Nein={a['anzahl_nein']}, "
                        f"Enthaltung={a['anzahl_enthaltung'] or 0}, "
                        f"Abwesend={a['anzahl_abwesend'] or 0}")
        parts.append(f"Schlussresultat: {a['schlussresultat']}")

        # Group votes by party
        if a["stimmabgaben"]:
            party_votes: dict[str, dict[str, list[str]]] = {}
            for s in a["stimmabgaben"]:
                party = s["partei"] or "Unbekannt"
                verhalten = s["abstimmungsverhalten"] or "Unbekannt"
                party_votes.setdefault(party, {}).setdefault(verhalten, []).append(
                    f"{s['vorname']} {s['name']}"
                )

            parts.append("\nStimmverhalten nach Partei:")
            for party in sorted(party_votes.keys()):
                votes_by_behavior = party_votes[party]
                behavior_summary = ", ".join(
                    f"{v}: {len(names)}" for v, names in sorted(votes_by_behavior.items())
                )
                parts.append(f"  {party}: {behavior_summary}")

                # List individual names
                for verhalten, names in sorted(votes_by_behavior.items()):
                    for name in names:
                        parts.append(f"    {name} ({party}): {verhalten}")

        full_text = "\n".join(parts)

        metadata = {
            "source": "abstimmung",
            "gr_nr": a["geschaeft_gr_nr"],
            "geschaeft_titel": a["geschaeft_titel"][:200],
            "abstimmungstitel": a["abstimmungstitel"],
            "sitzung_datum": a["sitzung_datum"][:10],
            "schlussresultat": a["schlussresultat"],
            "anzahl_ja": a["anzahl_ja"],
            "anzahl_nein": a["anzahl_nein"],
            "has_individual_votes": len(a["stimmabgaben"]) > 0,
        }

        # Abstimmung chunks can be large (125 individual votes).
        # Split if needed, but try to keep vote data together.
        text_chunks = _split_text(full_text, chunk_size=CHUNK_SIZE * 2)
        for i, chunk_text in enumerate(text_chunks):
            chunks.append({
                "id": f"abstimmung_{a['guid']}_{i}",
                "text": chunk_text,
                "metadata": {**metadata, "chunk_index": i},
            })

    logger.info("Created %d chunks from %d Abstimmungen", len(chunks), len(abstimmungen))
    return chunks


def create_all_chunks(
    processed_dir: Path = PROCESSED_DIR,
    include_pdfs: bool = True,
) -> list[dict]:
    """Create all chunks for the RAG index."""
    geschaeft_chunks = chunk_geschaefte(processed_dir, include_pdfs=include_pdfs)
    abstimmung_chunks = chunk_abstimmungen(processed_dir)

    all_chunks = geschaeft_chunks + abstimmung_chunks
    logger.info(
        "Total chunks: %d (geschaeft=%d, abstimmung=%d)",
        len(all_chunks),
        len(geschaeft_chunks),
        len(abstimmung_chunks),
    )
    return all_chunks
