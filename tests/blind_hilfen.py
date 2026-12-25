"""Hilfen der Tests zum Leser ohne Vorwissen: Antworten und Rollentext."""

import re
from pathlib import Path

from bewerbung_ops.blind_read import read_blind_questions

VORLAGEN = Path(__file__).resolve().parent.parent / "templates" / "bewerbung"

BLIND_TEXT = (VORLAGEN / "blind-read.txt").read_text("utf-8")


def _einwand(text, quote="", decided=None, kind="doubt"):
    return {"text": text, "quote": quote, "kind": kind, "decided": decided}


def _blind_read(zitate=None, einwaende=(), **texte):
    """Antwort des Lesers: je Frage ein Text und die Zitate aus ``zitate``
    (id → Liste), ohne Angabe keine; ``einwaende`` aus ``_einwand``."""
    zitate = zitate or {}
    antworten = [
        {
            "id": frage["id"],
            "text": texte.get(frage["id"], "Eindruck."),
            "quotes": list(zitate.get(frage["id"], [])),
        }
        for frage in read_blind_questions()
    ]
    return {
        "event": "done", "blind_answers": antworten,
        "objections": list(einwaende),
    }


# Genug Antworten für jeden Durchgang eines Tests, in dem niemand auf den
# Leser ohne Vorwissen achtet.
OHNE_EINDRUCK = (_blind_read(),) * 6


def freigabe_meldung(fall):
    """Die letzte Meldung der Freigabe, wie der Mensch sie liest."""
    dateien = [
        p for p in (fall.laufordner / "inbox").glob("*.md")
        if "Antworte mit genau einem JSON-Objekt" in p.read_text("utf-8")
        and "freigeben" in p.read_text("utf-8")
    ]
    letzte = max(dateien, key=lambda p: int(re.search(r":(\d+)-", p.name)[1]))
    return letzte.read_text("utf-8")


def offene_funde(fall):
    """Der Teil der letzten Meldung ab den offenen Funden, sonst leer.

    Davor stehen die Änderungen der Korrektur mit ihren Befunden.
    """
    return freigabe_meldung(fall).partition("## Offene Funde")[2]
