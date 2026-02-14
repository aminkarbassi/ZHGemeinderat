"""Download orchestrator for Zurich Gemeinderat parliamentary data."""

import json
import logging
from pathlib import Path
from xml.etree import ElementTree as ET

from src.api_client import ParisAPIClient
from src.config import (
    ABSTIMMUNGEN_DIR,
    DOKUMENTE_DIR,
    GESCHAEFTE_DIR,
    SITZUNGEN_DIR,
    START_DATE,
)

logger = logging.getLogger(__name__)


def _find_all_ns(root: ET.Element, local_name: str) -> list[ET.Element]:
    """Find all elements matching a local name, ignoring XML namespaces."""
    return [el for el in root.iter() if el.tag.split("}")[-1] == local_name]


def _find_ns(element: ET.Element, local_name: str) -> ET.Element | None:
    """Find first child element matching a local name, ignoring namespaces."""
    for el in element.iter():
        if el.tag.split("}")[-1] == local_name and el is not element:
            return el
    return None


def _get_text(element: ET.Element, local_name: str) -> str:
    """Get text content of a named child element."""
    el = _find_ns(element, local_name)
    if el is not None and el.text:
        return el.text.strip()
    return ""


class Downloader:
    """Orchestrates downloading all parliamentary data from the PARIS API."""

    def __init__(self, client: ParisAPIClient | None = None):
        self.client = client or ParisAPIClient()
        self._ensure_dirs()

    def _ensure_dirs(self) -> None:
        for d in [SITZUNGEN_DIR, GESCHAEFTE_DIR, ABSTIMMUNGEN_DIR, DOKUMENTE_DIR]:
            d.mkdir(parents=True, exist_ok=True)

    # ------------------------------------------------------------------
    # Step 2: Sitzungen (sessions)
    # ------------------------------------------------------------------

    def download_sitzungen(self) -> list[str]:
        """Download all sessions since START_DATE. Returns list of session GUIDs."""
        logger.info("Downloading Sitzungen since %s", START_DATE)
        query = (
            f'sitzungsdatum_start > "{START_DATE}" '
            f"sortBy sitzungsdatum_start/sort.ascending"
        )

        pages = self.client.search_all_raw("sitzung", query)

        guids = []
        for i, page_bytes in enumerate(pages):
            out_path = SITZUNGEN_DIR / f"sitzungen_page_{i + 1}.xml"
            out_path.write_bytes(page_bytes)

            root = ET.fromstring(page_bytes)
            for hit in _find_all_ns(root, "Hit"):
                guid = hit.attrib.get("Guid", "")
                if guid:
                    guids.append(guid)

        # Save GUIDs for later use
        guid_path = SITZUNGEN_DIR / "session_guids.json"
        guid_path.write_text(json.dumps(guids, indent=2))
        logger.info("Downloaded %d sessions, saved %d GUIDs", len(pages), len(guids))
        return guids

    def load_session_guids(self) -> list[str]:
        """Load previously saved session GUIDs."""
        guid_path = SITZUNGEN_DIR / "session_guids.json"
        if guid_path.exists():
            return json.loads(guid_path.read_text())
        return []

    # ------------------------------------------------------------------
    # Step 3: Geschaefte (business items / motions)
    # ------------------------------------------------------------------

    def download_geschaefte(self) -> list[dict]:
        """Download all Geschaefte since START_DATE. Returns list of doc references."""
        logger.info("Downloading Geschaefte since %s", START_DATE)
        query = (
            f'beginn_start > "{START_DATE}" '
            f"sortBy beginn_start/sort.ascending"
        )

        pages = self.client.search_all_raw("geschaeft", query)

        doc_refs = []
        for i, page_bytes in enumerate(pages):
            out_path = GESCHAEFTE_DIR / f"geschaefte_page_{i + 1}.xml"
            out_path.write_bytes(page_bytes)

            root = ET.fromstring(page_bytes)
            doc_refs.extend(self._extract_document_refs(root))

        # Save document references
        doc_ref_path = GESCHAEFTE_DIR / "document_refs.json"
        doc_ref_path.write_text(json.dumps(doc_refs, indent=2))
        logger.info(
            "Downloaded %d pages of Geschaefte, found %d document refs",
            len(pages),
            len(doc_refs),
        )
        return doc_refs

    def _extract_document_refs(self, root: ET.Element) -> list[dict]:
        """Extract document file IDs and metadata from Geschaeft XML."""
        refs = []
        for hit in _find_all_ns(root, "Hit"):
            geschaeft = _find_ns(hit, "Geschaeft")
            if geschaeft is None:
                continue

            gr_nr = _get_text(geschaeft, "GRNr") or "unknown"

            for doc in _find_all_ns(geschaeft, "Dokument"):
                # File ID is in the File element's ID attribute
                file_el = _find_ns(doc, "File")
                file_id = file_el.attrib.get("ID", "") if file_el is not None else ""
                title = _get_text(doc, "Titel")

                if file_id:
                    refs.append({
                        "file_id": file_id,
                        "title": title,
                        "geschaeft_gr_nr": gr_nr,
                    })
        return refs

    def load_document_refs(self) -> list[dict]:
        """Load previously saved document references."""
        doc_ref_path = GESCHAEFTE_DIR / "document_refs.json"
        if doc_ref_path.exists():
            return json.loads(doc_ref_path.read_text())
        return []

    # ------------------------------------------------------------------
    # Step 4: Abstimmungen (votes) via session GUIDs
    # ------------------------------------------------------------------

    def download_abstimmungen(self, session_guids: list[str] | None = None) -> int:
        """Download all Abstimmungen. Returns total vote count.

        Fetches all votes using seq > 0 (the API has ~2000 records total).
        The session_guids parameter is accepted for API compatibility but not used;
        we filter by session date in post-processing instead.
        """
        logger.info("Downloading all Abstimmungen")
        query = "seq > 0"

        pages = self.client.search_all_raw("abstimmung", query)

        total_votes = 0
        for i, page_bytes in enumerate(pages):
            out_path = ABSTIMMUNGEN_DIR / f"abstimmungen_page_{i + 1}.xml"
            out_path.write_bytes(page_bytes)

            root = ET.fromstring(page_bytes)
            n_hits = len(_find_all_ns(root, "Hit"))
            total_votes += n_hits

        logger.info("Downloaded %d total vote records across %d pages", total_votes, len(pages))
        return total_votes

    # ------------------------------------------------------------------
    # Step 5: Documents (PDFs)
    # ------------------------------------------------------------------

    def download_documents(self, doc_refs: list[dict] | None = None, max_docs: int | None = None) -> int:
        """Download PDF documents. Returns count of downloaded documents."""
        if doc_refs is None:
            doc_refs = self.load_document_refs()

        if not doc_refs:
            logger.warning("No document refs found. Run download_geschaefte first.")
            return 0

        if max_docs is not None:
            doc_refs = doc_refs[:max_docs]

        logger.info("Downloading %d documents", len(doc_refs))

        # Track downloaded docs (resume support)
        done_path = DOKUMENTE_DIR / "downloaded_docs.json"
        done_ids = set()
        if done_path.exists():
            done_ids = set(json.loads(done_path.read_text()))

        count = 0
        for ref in doc_refs:
            file_id = ref["file_id"]
            if file_id in done_ids:
                continue

            content = self.client.download_document(file_id)
            if content is None:
                continue

            # Determine file extension from content (may have leading whitespace)
            ext = ".pdf" if b"%PDF" in content[:16] else ".bin"
            out_path = DOKUMENTE_DIR / f"{file_id}{ext}"
            out_path.write_bytes(content)

            done_ids.add(file_id)
            count += 1

            if count % 50 == 0:
                done_path.write_text(json.dumps(sorted(done_ids), indent=2))
                logger.info("Downloaded %d / %d documents", count, len(doc_refs))

        done_path.write_text(json.dumps(sorted(done_ids), indent=2))
        logger.info("Downloaded %d documents total", count)
        return count

    # ------------------------------------------------------------------
    # Full pipeline
    # ------------------------------------------------------------------

    def download_all(self, skip_documents: bool = False) -> dict:
        """Run the complete download pipeline.

        Args:
            skip_documents: If True, skip PDF document downloads (they can be large)

        Returns:
            Summary dict with counts
        """
        summary = {}

        # Step 2: Sessions
        guids = self.download_sitzungen()
        summary["sessions"] = len(guids)

        # Step 3: Business items
        doc_refs = self.download_geschaefte()
        summary["geschaefte_doc_refs"] = len(doc_refs)

        # Step 4: Votes
        vote_count = self.download_abstimmungen(guids)
        summary["votes"] = vote_count

        # Step 5: Documents
        if not skip_documents:
            doc_count = self.download_documents(doc_refs)
            summary["documents"] = doc_count
        else:
            summary["documents"] = "skipped"

        logger.info("Download complete: %s", summary)
        return summary
