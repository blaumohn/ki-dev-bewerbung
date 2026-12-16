"""Start ab einer früheren Bewerbung: ``eingabe/previous.json`` prüfen, ablegen.

Die Datei hat die Form der Antworten von Auswahl und Brief (``vorschlag``,
``bogen``, ``lebenslauf``, ``sprache``, ``plaetze``, ``email``) und dazu den
``hinweis`` des Menschen; ``select`` schickt sie zuerst an den Auswähler.
Die Teilschemata der Antworten stehen einmal in ``bewerbung.toml`` und werden von dort gelesen;
hier kommen nur ``bogen`` (ohne Anschreiben gibt es nichts zu überarbeiten)
und ``hinweis`` dazu.
"""

import tomllib
from functools import cache
from pathlib import Path

from .store import hinweise_merken
from .validierung import pruefen

ABLAUFDATEI = Path(__file__).resolve().parent.parent / "bewerbung.toml"

_BOGEN = {
    "type": "string", "minLength": 1,
    "description": "Bogen erwartet; ohne Anschreiben (null) gibt es nichts "
                   "zu überarbeiten",
}

# Wie hinweis in der Antwort der Freigabe.
_HINWEIS = {
    "type": "string", "minLength": 1, "maxLength": 2000, "pattern": r"\S",
    "description": "nicht leerer Text bis 2000 Zeichen erwartet",
}


_ANTWORTFELDER = (
    "vorschlag", "bogen", "lebenslauf", "sprache", "plaetze", "email",
)


def previous_pruefen(daten):
    """``daten`` erfüllen den Vertrag von ``previous.json``.

    Sonst ``ValueError`` mit Feldpfaden, ohne Werte.
    """
    pruefen(_vertrag(), daten)


def load_previous(context):
    """Die frühere Bewerbung als letzte Antwort von Auswahl und Brief ablegen.

    Gibt ``vorschlag``, ``bogen``, ``lebenslauf``, ``sprache``, ``plaetze``
    und ``email`` unverändert weiter; die Ablage prüft sie danach gegen die jetzigen
    Lebenslauf-Daten. Der Hinweis kommt wie bei ``merken`` an
    ``ausgabe/hinweise.yaml``; ``hinweise`` sind alle Hinweise der Datei.
    Das Ereignis ist ``select`` mit ``select`` in der Datei, sonst ``done``.
    """
    previous = context.inputs["previous"]
    gesammelt = hinweise_merken(context.workdir, previous["hinweis"])
    return {
        **{name: previous[name] for name in _ANTWORTFELDER},
        "hinweise": gesammelt,
        "event": "select" if previous.get("select") else "done",
    }


@cache
def _vertrag():
    """Schema der Datei; die Formen der Antworten stammen aus dem Ablauf."""
    ablauf = tomllib.loads(ABLAUFDATEI.read_text("utf-8"))
    schemata = {
        zustand["id"]: zustand["answer_schema"]["properties"]
        for zustand in ablauf["state"] if zustand["id"] in ("auswahl", "brief")
    }
    eigenschaften = {
        "vorschlag": schemata["auswahl"]["vorschlag"],
        "bogen": _BOGEN,
        "lebenslauf": schemata["auswahl"]["lebenslauf"],
        "plaetze": schemata["brief"]["plaetze"],
        "email": schemata["brief"]["email"],
        "hinweis": _HINWEIS,
        "sprache": schemata["auswahl"]["sprache"],
    }
    freiwillig = {
        "select": {"type": "boolean", "description": "true oder false erwartet"},
    }
    return {
        "type": "object", "description": "Objekt erwartet",
        "required": list(eigenschaften), "additionalProperties": False,
        "properties": {**eigenschaften, **freiwillig},
    }
