"""XML parsers for Zurich Gemeinderat parliamentary data."""

from __future__ import annotations

import json
import logging
from dataclasses import asdict
from pathlib import Path
from xml.etree import ElementTree as ET

from bs4 import BeautifulSoup

from src.config import ABSTIMMUNGEN_DIR, GESCHAEFTE_DIR, PROCESSED_DIR
from src.models import Ablaufschritt, Abstimmung, Dokument, Geschaeft, Stimmabgabe

logger = logging.getLogger(__name__)


# ---------------------------------------------------------------------------
# Namespace-agnostic XML helpers
# ---------------------------------------------------------------------------

def _find_all(root: ET.Element, local_name: str) -> list[ET.Element]:
    """Find all descendant elements matching a local name, ignoring namespaces."""
    return [el for el in root.iter() if el.tag.split("}")[-1] == local_name]


def _find(element: ET.Element, local_name: str) -> ET.Element | None:
    """Find first descendant element matching a local name (excluding self)."""
    for el in element.iter():
        if el.tag.split("}")[-1] == local_name and el is not element:
            return el
    return None


def _text(element: ET.Element, local_name: str) -> str:
    """Get text content of a named descendant element."""
    el = _find(element, local_name)
    if el is not None and el.text:
        return el.text.strip()
    return ""


def _int_or_none(element: ET.Element, local_name: str) -> int | None:
    """Get integer content of a named descendant element, or None."""
    val = _text(element, local_name)
    if val:
        try:
            return int(val)
        except ValueError:
            return None
    return None


def _html_to_text(html: str) -> str:
    """Convert HTML to plain text."""
    if not html:
        return ""
    soup = BeautifulSoup(html, "html.parser")
    return soup.get_text(separator="\n", strip=True)


# ---------------------------------------------------------------------------
# Geschaeft parser
# ---------------------------------------------------------------------------

def parse_geschaeft(hit: ET.Element) -> Geschaeft:
    """Parse a single Geschaeft Hit element into a Geschaeft model."""
    g = _find(hit, "Geschaeft")
    if g is None:
        g = hit

    guid = g.attrib.get("OBJ_GUID", hit.attrib.get("Guid", ""))

    # Submitters
    erstunterzeichner = ""
    erst_el = _find(g, "Erstunterzeichner")
    if erst_el is not None:
        kontakt = _find(erst_el, "KontaktGremium")
        if kontakt is not None:
            erstunterzeichner = _text(kontakt, "Name")

    mitunterzeichner = []
    mit_el = _find(g, "Mitunterzeichner")
    if mit_el is not None:
        for kontakt in _find_all(mit_el, "KontaktGremium"):
            name = _text(kontakt, "Name")
            if name:
                mitunterzeichner.append(name)

    # Department
    dept = ""
    dept_el = _find(g, "FederfuehrendesDepartement")
    if dept_el is not None:
        dept = _text(dept_el, "Name")

    # Commission
    kommission = ""
    komm_el = _find(g, "VorberatendeKommission")
    if komm_el is not None:
        kommission = _text(komm_el, "Name")

    # Process steps
    ablaufschritte = []
    for aufgabe in _find_all(g, "Aufgabe"):
        dokumente = []
        for doc in _find_all(aufgabe, "Dokument"):
            file_el = _find(doc, "File")
            file_id = file_el.attrib.get("ID", "") if file_el is not None else ""
            rendition = _find(doc, "Rendition")
            ext = rendition.attrib.get("Extension", "") if rendition is not None else ""
            dokumente.append(Dokument(
                guid=doc.attrib.get("OBJ_GUID", ""),
                title=_text(doc, "Titel"),
                file_id=file_id,
                extension=ext,
            ))

        ablaufschritte.append(Ablaufschritt(
            guid=aufgabe.attrib.get("OBJ_GUID", ""),
            name=_text(aufgabe, "AblaufschrittName"),
            datum=_text(aufgabe, "Text"),  # human-readable date inside Datum
            beschlussnummer=_text(aufgabe, "Beschlussnummer"),
            protokolleintrag_html=_text(aufgabe, "ProtokolleintragHTML"),
            dokumente=dokumente,
        ))

    return Geschaeft(
        guid=guid,
        gr_nr=_text(g, "GRNr"),
        titel=_text(g, "Titel"),
        geschaeftsart=_text(g, "Geschaeftsart"),
        status=_text(g, "Geschaeftsstatus"),
        beginn=_text(g, "Text"),  # human-readable date inside Beginn
        departement=dept,
        vorberatende_kommission=kommission,
        erstunterzeichner=erstunterzeichner,
        mitunterzeichner=mitunterzeichner,
        referendum=_text(g, "Referendum"),
        ablaufschritte=ablaufschritte,
        dringlich=_text(g, "Dringlich").lower() == "true",
    )


# ---------------------------------------------------------------------------
# Abstimmung parser
# ---------------------------------------------------------------------------

def parse_abstimmung(hit: ET.Element) -> Abstimmung:
    """Parse a single Abstimmung Hit element into an Abstimmung model."""
    a = _find(hit, "Abstimmung")
    if a is None:
        a = hit

    guid = a.attrib.get("OBJ_GUID", hit.attrib.get("Guid", ""))

    # Individual votes
    stimmabgaben = []
    for s in _find_all(a, "Stimmabgabe"):
        stimmabgaben.append(Stimmabgabe(
            kontakt_guid=_text(s, "KontaktGuid"),
            name=_text(s, "Name"),
            vorname=_text(s, "Vorname"),
            partei=_text(s, "Partei"),
            fraktion=_text(s, "Fraktion"),
            abstimmungsverhalten=_text(s, "Abstimmungsverhalten"),
        ))

    return Abstimmung(
        guid=guid,
        sitzung_guid=_text(a, "SitzungGuid"),
        sitzung_titel=_text(a, "SitzungTitel"),
        sitzung_datum=_text(a, "SitzungDatum"),
        traktandum_guid=_text(a, "TraktandumGuid"),
        traktandum_nr=_text(a, "TraktandumNr"),
        traktandum_titel=_text(a, "TraktandumTitel"),
        geschaeft_guid=_text(a, "GeschaeftGuid"),
        geschaeft_gr_nr=_text(a, "GeschaeftGrNr"),
        geschaeft_titel=_text(a, "GeschaeftTitel"),
        abstimmungstitel=_text(a, "Abstimmungstitel"),
        abstimmungstyp=_text(a, "Abstimmungstyp"),
        nummer=_text(a, "Nummer"),
        anzahl_ja=_int_or_none(a, "Anzahl_Ja"),
        anzahl_nein=_int_or_none(a, "Anzahl_Nein"),
        anzahl_enthaltung=_int_or_none(a, "Anzahl_Enthaltung"),
        anzahl_abwesend=_int_or_none(a, "Anzahl_Abwesend"),
        schlussresultat=_text(a, "Schlussresultat"),
        stimmabgaben=stimmabgaben,
    )


# ---------------------------------------------------------------------------
# Batch parsing
# ---------------------------------------------------------------------------

def parse_all_geschaefte(data_dir: Path = GESCHAEFTE_DIR) -> list[Geschaeft]:
    """Parse all downloaded Geschaeft XML files."""
    all_geschaefte = []
    xml_files = sorted(data_dir.glob("geschaefte_page_*.xml"))

    for xml_file in xml_files:
        root = ET.parse(xml_file).getroot()
        hits = _find_all(root, "Hit")
        for hit in hits:
            try:
                all_geschaefte.append(parse_geschaeft(hit))
            except Exception as e:
                guid = hit.attrib.get("Guid", "unknown")
                logger.warning("Failed to parse Geschaeft %s: %s", guid, e)

    logger.info("Parsed %d Geschaefte from %d files", len(all_geschaefte), len(xml_files))
    return all_geschaefte


def parse_all_abstimmungen(data_dir: Path = ABSTIMMUNGEN_DIR) -> list[Abstimmung]:
    """Parse all downloaded Abstimmung XML files."""
    all_abstimmungen = []
    xml_files = sorted(data_dir.glob("abstimmungen_page_*.xml"))

    for xml_file in xml_files:
        root = ET.parse(xml_file).getroot()
        hits = _find_all(root, "Hit")
        for hit in hits:
            try:
                all_abstimmungen.append(parse_abstimmung(hit))
            except Exception as e:
                guid = hit.attrib.get("Guid", "unknown")
                logger.warning("Failed to parse Abstimmung %s: %s", guid, e)

    logger.info("Parsed %d Abstimmungen from %d files", len(all_abstimmungen), len(xml_files))
    return all_abstimmungen


# ---------------------------------------------------------------------------
# Save to JSON
# ---------------------------------------------------------------------------

def save_parsed_data(
    geschaefte: list[Geschaeft],
    abstimmungen: list[Abstimmung],
    output_dir: Path = PROCESSED_DIR,
) -> None:
    """Save parsed data as JSON files."""
    output_dir.mkdir(parents=True, exist_ok=True)

    geschaefte_path = output_dir / "geschaefte.json"
    geschaefte_path.write_text(
        json.dumps([asdict(g) for g in geschaefte], indent=2, ensure_ascii=False),
        encoding="utf-8",
    )
    logger.info("Saved %d Geschaefte to %s", len(geschaefte), geschaefte_path)

    abstimmungen_path = output_dir / "abstimmungen.json"
    abstimmungen_path.write_text(
        json.dumps([asdict(a) for a in abstimmungen], indent=2, ensure_ascii=False),
        encoding="utf-8",
    )
    logger.info("Saved %d Abstimmungen to %s", len(abstimmungen), abstimmungen_path)

    # Build a lookup: geschaeft_gr_nr -> list of abstimmung summaries
    vote_index: dict[str, list[dict]] = {}
    for a in abstimmungen:
        if not a.geschaeft_gr_nr:
            continue
        summary = {
            "abstimmungstitel": a.abstimmungstitel,
            "sitzung_datum": a.sitzung_datum,
            "anzahl_ja": a.anzahl_ja,
            "anzahl_nein": a.anzahl_nein,
            "anzahl_enthaltung": a.anzahl_enthaltung,
            "schlussresultat": a.schlussresultat,
            "n_stimmabgaben": len(a.stimmabgaben),
        }
        vote_index.setdefault(a.geschaeft_gr_nr, []).append(summary)

    vote_index_path = output_dir / "vote_index.json"
    vote_index_path.write_text(
        json.dumps(vote_index, indent=2, ensure_ascii=False),
        encoding="utf-8",
    )
    logger.info("Saved vote index (%d Geschaefte with votes) to %s", len(vote_index), vote_index_path)
