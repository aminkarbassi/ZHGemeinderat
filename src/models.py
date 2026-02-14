"""Data models for Zurich Gemeinderat parliamentary data."""

from __future__ import annotations

from dataclasses import dataclass, field


@dataclass
class Dokument:
    guid: str
    title: str
    file_id: str
    extension: str


@dataclass
class Ablaufschritt:
    guid: str
    name: str
    datum: str
    beschlussnummer: str
    protokolleintrag_html: str
    dokumente: list[Dokument] = field(default_factory=list)


@dataclass
class Geschaeft:
    guid: str
    gr_nr: str
    titel: str
    geschaeftsart: str
    status: str
    beginn: str
    departement: str
    vorberatende_kommission: str
    erstunterzeichner: str
    mitunterzeichner: list[str] = field(default_factory=list)
    referendum: str = ""
    ablaufschritte: list[Ablaufschritt] = field(default_factory=list)
    dringlich: bool = False


@dataclass
class Stimmabgabe:
    kontakt_guid: str
    name: str
    vorname: str
    partei: str
    fraktion: str
    abstimmungsverhalten: str  # Ja, Nein, Enthaltung, Abwesend, etc.


@dataclass
class Abstimmung:
    guid: str
    sitzung_guid: str
    sitzung_titel: str
    sitzung_datum: str
    traktandum_guid: str
    traktandum_nr: str
    traktandum_titel: str
    geschaeft_guid: str
    geschaeft_gr_nr: str
    geschaeft_titel: str
    abstimmungstitel: str
    abstimmungstyp: str
    nummer: str
    anzahl_ja: int | None = None
    anzahl_nein: int | None = None
    anzahl_enthaltung: int | None = None
    anzahl_abwesend: int | None = None
    schlussresultat: str = ""
    stimmabgaben: list[Stimmabgabe] = field(default_factory=list)
