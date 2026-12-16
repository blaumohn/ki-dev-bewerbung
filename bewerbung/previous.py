"""Die frühere Bewerbung für ``revise`` lesen und als ``previous.json`` ablegen.

``laeufe/NUMMER/record.json`` ist ein Format von ki-dev; ki-dev hat dafür
keinen Befehl. Das Lesen steht darum nur hier, mit einer Prüfung der Hülle
und der Felder, die ``previous.json`` braucht. Deren Form prüft
``bewerbung_ops.previous``; sie steht dort einmal.
"""

import json
from dataclasses import dataclass
from pathlib import Path

from bewerbung_ops.previous import previous_pruefen
from bewerbung_ops.sprachen import SPRACHE_SCHEMA
from bewerbung_ops.validierung import pruefen

from .daten import NUMMER, StartFehler
from .laufsprache import sprache_pruefen

# Die fünf Antwortfelder von Auswahl und Brief, wie sie in ``data`` stehen.
FELDER = ("vorschlag", "bogen", "lebenslauf", "plaetze", "email")

_RECORD = {
    "type": "object", "description": "Objekt erwartet",
    "required": ["data"],
    "properties": {
        "data": {
            "type": "object", "description": "Objekt erwartet",
            "required": list(FELDER),
            # Ältere Bewerbungen kennen keine Sprache.
            "properties": {"sprache": SPRACHE_SCHEMA},
        },
    },
}

_BEWERBUNG = {
    "type": "object", "description": "Objekt erwartet",
    "required": ["titel"],
    "properties": {
        "titel": {
            "type": "string", "minLength": 1,
            "description": "nicht leerer Text erwartet",
        },
        "sprache": SPRACHE_SCHEMA,
    },
}


@dataclass(frozen=True)
class FruehereBewerbung:
    """Was ``revise`` aus der früheren Bewerbung übernimmt."""

    nummer: str
    stelle: Path
    titel: str
    sprache: str
    previous: dict


def frueher_lesen(orte, nummer, hinweis, sprache=None, select=False):
    """Stelle, Titel, Sprache und ``previous.json`` der Bewerbung ``nummer``.

    Die Sprache ist ``sprache`` (``--sprache``), sonst die aus
    ``eingabe/bewerbung.json`` der früheren Bewerbung, sonst die aus dem
    Datensatz des Laufs; fehlen alle drei, bricht das Lesen ab. Mit
    ``select`` passt der Auswähler zuerst den Lebenslauf neu an.

    Prüft alles, bevor der Aufrufer etwas anlegt; ein Fehler nennt die
    Datei oder den Feldpfad, nie einen Wert.
    """
    if not hinweis.strip():
        raise StartFehler("--hinweis ist leer")
    if not NUMMER.fullmatch(nummer):
        raise StartFehler(
            f"{nummer}: keine Nummer einer Bewerbung, erwartet wie 0001"
        )
    sprache_pruefen(sprache, orte.sprachen)
    arbeit = orte.bewerbungen / nummer
    if not arbeit.is_dir():
        raise StartFehler(f"Bewerbung {nummer} gibt es nicht: {arbeit} fehlt")
    bewerbung = _bewerbung_lesen(arbeit / "eingabe" / "bewerbung.json")
    daten = _daten_lesen(orte.laeufe / nummer / "record.json")
    sprache = _geltende_sprache(sprache, bewerbung, daten)
    previous = {
        **{name: daten[name] for name in FELDER},
        "hinweis": hinweis, "sprache": sprache,
        **({"select": True} if select else {}),
    }
    try:
        previous_pruefen(previous)
    except ValueError as fehler:
        raise StartFehler(
            f"Bewerbung {nummer} lässt sich nicht überarbeiten: {fehler}"
        ) from fehler
    return FruehereBewerbung(
        nummer, arbeit / "stelle.md", bewerbung["titel"], sprache, previous
    )


def previous_schreiben(previous, ziel):
    """``ziel/eingabe/previous.json``; der Ordner ``eingabe`` ist da."""
    text = json.dumps(previous, ensure_ascii=False, indent=2)
    (ziel / "eingabe" / "previous.json").write_text(f"{text}\n", "utf-8")


def _bewerbung_lesen(pfad):
    """Titel und, wenn vorhanden, Sprache der früheren Bewerbung."""
    inhalt = _json_lesen(pfad)
    _gueltig(pfad, _BEWERBUNG, inhalt)
    return inhalt


def _geltende_sprache(angegeben, bewerbung, daten):
    """``--sprache`` vor der Eingabe der Bewerbung vor dem Datensatz."""
    for quelle in (angegeben, bewerbung.get("sprache"), daten.get("sprache")):
        if quelle is not None:
            return quelle
    raise StartFehler(
        "Die frühere Bewerbung hat keine Sprache; gib sie mit --sprache XX an"
    )


def _daten_lesen(pfad):
    """Das Feld ``data`` des Datensatzes mit den fünf Antwortfeldern."""
    inhalt = _json_lesen(pfad)
    _gueltig(pfad, _RECORD, inhalt)
    return inhalt["data"]


def _gueltig(pfad, schema, inhalt):
    try:
        pruefen(schema, inhalt)
    except ValueError as fehler:
        raise StartFehler(f"{pfad}: {fehler}") from fehler


def _json_lesen(pfad):
    try:
        return json.loads(pfad.read_text("utf-8"))
    except FileNotFoundError as fehler:
        raise StartFehler(f"{pfad} fehlt") from fehler
    except OSError as fehler:
        raise StartFehler(f"{pfad}: {fehler.strerror}") from fehler
    except ValueError as fehler:
        raise StartFehler(f"{pfad} ist kein gültiges JSON: {fehler}") from fehler
