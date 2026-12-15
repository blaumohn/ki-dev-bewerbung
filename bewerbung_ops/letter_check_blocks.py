"""Kontextblöcke zur Fragenliste zu Brief und Lebenslauf.

``letter_questions`` gehört zur Übergabe an die Rolle ``letter_checker``,
``letter_notes`` zur Freigabe. Wie ``blocks`` importiert dieses Modul kein
ki_dev.
"""

from .block_teile import befundliste
from .letter_check import read_letter_questions


def letter_questions(_turn):
    """Jede Frage mit ``id``; ``alarm_on`` und ``finding`` bleiben aus.

    Die Rolle soll nicht wissen, welche Antwort der Alarm ist.
    """
    zeilen = ["", "## Fragen zu Brief und Lebenslauf", ""]
    zeilen += [
        f"- {frage['id']}: {frage['question']}"
        for frage in read_letter_questions()
    ]
    return zeilen


def letter_notes(turn):
    """Übrige Alarme der Fragenliste mit Zitat; ohne Alarm nichts."""
    return befundliste(
        "## Übrige Alarme der Fragenliste zum Brief (nach der Korrektur "
        "geblieben)",
        turn.data.get("letter_notes"),
    )
