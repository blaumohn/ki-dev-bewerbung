"""Kontextblöcke zu den Fragen des Schreibers an den Menschen.

``questions`` und ``answer_findings`` gehören zur Rückfrage an den
Menschen, ``answered_questions`` und ``question_findings`` zur Übergabe
an den Schreiber. Wie ``blocks`` importiert dieses Modul kein ki_dev.
"""

from .block_teile import befundliste
from .questions import MAX_QUESTIONS

NICHT_BEANTWORTET = "nicht beantwortet: nimm nichts an"


def _eingerueckt(text):
    """Jede Zeile eingerückt: Keine wird Überschrift."""
    return [f"    {zeile}" for zeile in text.splitlines()]


def _antwort(antwort):
    if antwort is None:
        return [NICHT_BEANTWORTET]
    return ["Antwort:", "", *_eingerueckt(antwort)]


def questions(turn):
    """Jede Frage des Schreibers nummeriert, wörtlich eingerückt."""
    zeilen = ["", "## Fragen des Schreibers"]
    for nummer, frage in enumerate(turn.data["questions"], 1):
        zeilen += ["", f"{nummer}.", "", *_eingerueckt(frage["text"])]
    return zeilen


def answer_findings(turn):
    return befundliste(
        "## Meldung zur letzten Antwort", turn.data.get("answer_findings")
    )


def question_findings(turn):
    return befundliste(
        "## Befund zu deinen Fragen", turn.data.get("question_findings")
    )


def answered_questions(turn):
    """Bisherige Fragen mit Antwort und die Zahl der noch freien Fragen."""
    zeilen = ["", "## Fragen an den Menschen in diesem Lauf"]
    for nummer, eintrag in enumerate(turn.data["answered_questions"], 1):
        zeilen += [
            "", f"Frage {nummer}:", "", *_eingerueckt(eintrag["question"]),
            "", *_antwort(eintrag["answer"]),
        ]
    frei = max(MAX_QUESTIONS - turn.data["questions_asked"], 0)
    zeilen += ["", f"Noch freie Fragen in diesem Lauf: {frei}."]
    return zeilen
