"""Lesegrenze für den Bestand, auf den eine Übergabe nur verweist; ohne KI.

Bestätigte Aussagen und frühere Antworten wachsen mit jeder Bewerbung. Sie
liegen im Arbeitsordner, und eine Übergabe nennt je Bestand eine Zeile mit
Pfad, Anzahl und Zeichenzahl. Vorher wird geprüft, dass dort steht, was die
Laufdaten kennen; sonst suchte eine Rolle vergeblich. Meldungen nennen den
Pfad, nie einen Wert. Wie die Blockmodule importiert dieses Modul kein ki_dev.
"""

import os
from pathlib import Path

from .entry_files import list_entry_files
from .pre_questions import read_answers_dir
from .run_claims import CONFIRMED_FILE, read_confirmed_claims

ANSWERS_FOLDER = "eingabe/antworten"


def confirmed_line(workdir, texts):
    """Verweis auf die bestätigten Aussagen; jeder der ``texts`` steht dort."""
    stored, _ = read_confirmed_claims(workdir)
    _check_complete(texts, stored, CONFIRMED_FILE)
    chars = _chars(Path(workdir) / CONFIRMED_FILE)
    return f"- {CONFIRMED_FILE} ({len(stored)} Angaben, {chars} Zeichen)"


def answers_line(workdir, entries):
    """Verweis auf die früheren Antworten; jeder der ``entries`` steht dort."""
    folder = Path(workdir) / ANSWERS_FOLDER
    if not os.path.lexists(folder):
        raise ValueError(f"{ANSWERS_FOLDER}/ fehlt; dort liegen frühere Antworten.")
    stored = read_answers_dir(folder, ANSWERS_FOLDER)
    _check_complete(entries, stored, f"{ANSWERS_FOLDER}/")
    files = list_entry_files(folder, ANSWERS_FOLDER)
    chars = sum(_chars(path) for path in files)
    return (
        f"- {ANSWERS_FOLDER}/ ({len(stored)} Antworten in {len(files)} Dateien, "
        f"{chars} Zeichen)"
    )


def _check_complete(expected, stored, label):
    missing = sum(entry not in stored for entry in expected)
    if missing:
        raise ValueError(
            f"{label}: {missing} von {len(expected)} Einträgen der Laufdaten "
            "fehlen dort."
        )


def _chars(path):
    return len(path.read_text("utf-8"))
