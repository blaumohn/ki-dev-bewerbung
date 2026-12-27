"""Aussagen im Lauf: Vertrag, lesen und schreiben; ohne KI.

Der Startbefehl legt aus der Ablage zwei Listen an: ``belegt.yaml`` mit den
bestätigten Aussagen, sie gelten als belegt, und ``offen.yaml`` mit den
offenen, sie sind nur Vorschläge für die Vorabfragen. Eine abgelehnte ist in
beiden ungültig. Meldungen nennen Datei und Feldpfad, nie einen Wert.
"""

import os
from pathlib import Path

from .entry_files import read_entries, write_entries
from .objects import CONFIRMED, KINDS, OPEN
from .validierung import pruefen

CLAIMS_FOLDER = "eingabe/aussagen"
CONFIRMED_FILE = f"{CLAIMS_FOLDER}/belegt.yaml"
OPEN_FILE = f"{CLAIMS_FOLDER}/offen.yaml"
_ROOT = "aussagen"

_CLAIM = KINDS["aussage"].schema["properties"]
_SOURCE = KINDS["quelle"].schema["properties"]
_SOURCES = {
    "type": "array", "description": "Liste erwartet",
    "items": {
        "type": "object", "description": "Objekt erwartet",
        "required": ["titel"], "additionalProperties": False,
        "properties": {n: _SOURCE[n] for n in ("titel", "fundstelle", "zitat")},
    },
}


def _schema(status):
    """Liste von Aussagen, alle mit ``status``."""
    return {
        "type": "array", "description": "Liste erwartet",
        "items": {
            "type": "object", "description": "Objekt erwartet",
            "required": ["id", "text", "status", "quellen"],
            "additionalProperties": False,
            "properties": {
                "id": _CLAIM["id"], "text": _CLAIM["text"],
                "status": {"const": status, "description": f"{status} erwartet"},
                "quellen": _SOURCES,
                # Der Name des Projekts, kein Verweis.
                "projekt": _CLAIM["text"], "umfang": _CLAIM["umfang"],
            },
        },
    }


CONFIRMED_SCHEMA, OPEN_SCHEMA = _schema(CONFIRMED), _schema(OPEN)


def write_run_claims(workdir, confirmed, unjudged):
    """Beide Dateien schreiben, auch leere Listen; erst prüfen."""
    pruefen(CONFIRMED_SCHEMA, confirmed, _ROOT)
    pruefen(OPEN_SCHEMA, unjudged, _ROOT)
    write_entries(Path(workdir) / CONFIRMED_FILE, confirmed)
    write_entries(Path(workdir) / OPEN_FILE, unjudged)


def read_confirmed_claims(workdir):
    """Die bestätigten Texte und je Text seine Angaben für die Anzeige.

    Die Angaben sind ``status``, soweit bekannt ``projekt`` und ``umfang``
    und aus der ersten Quelle ``quelle`` (Titel und Fundstelle) und
    ``zitat``. Fehlt die Datei, ist das ein ``ValueError``.
    """
    path = Path(workdir) / CONFIRMED_FILE
    if not os.path.lexists(path):
        raise ValueError(
            f"{CONFIRMED_FILE} fehlt; der Startbefehl schreibt sie immer. Lege "
            "die Bewerbung mit start oder revise neu an."
        )
    claims = read_entries(path, CONFIRMED_SCHEMA, _ROOT, CONFIRMED_FILE)
    return [c["text"] for c in claims], {c["text"]: _details(c) for c in claims}


def read_open_claims(workdir):
    """Die offenen Aussagen; leer in einem Lauf von vor der Ablage."""
    return read_entries(
        Path(workdir) / OPEN_FILE, OPEN_SCHEMA, _ROOT, OPEN_FILE,
    )


def open_claims_list(workdir):
    """``path``, ``name`` und ``chars`` der Datei, ohne offene Aussagen leer."""
    if not read_open_claims(workdir):
        return []
    path = Path(workdir) / OPEN_FILE
    return [{
        "path": OPEN_FILE, "name": path.stem,
        "chars": len(path.read_text("utf-8")),
    }]


def _details(claim):
    details = {
        name: claim[name] for name in ("status", "projekt", "umfang")
        if name in claim
    }
    if claim["quellen"]:
        source = claim["quellen"][0]
        details["quelle"] = source["titel"]
        if "fundstelle" in source:
            details["quelle"] += f" ({source['fundstelle']})"
        if "zitat" in source:
            details["zitat"] = source["zitat"]
    return details
