"""Übersicht der Bewerbungen: was wartet, was es kostet, was jetzt zu tun ist.

Den Stand liest ``ki-dev status``; hier steht keine eigene Auswertung der
Laufdaten.
"""

import json
import shlex

from .daten import StartFehler
from .start import ABLAUF, Programme

FINISHED = "finished"
WAITING = "awaiting_input"


def overview(orte):
    """Zeilen je offene Bewerbung, wartende zuerst, dann die Summe.

    Ein nicht lesbarer Lauf steht mit seiner Meldung in der Liste; die
    übrigen bleiben sichtbar.
    """
    programme = Programme.finden()
    waiting, other, finished, cost = [], [], 0, 0.0
    for nummer in orte.nummern(orte.laeufe):
        try:
            status = run_status(programme, orte, nummer)
        except StartFehler as fehler:
            other += ["", f"{nummer} nicht lesbar: {fehler}"]
            continue
        cost += status["usage"]["cost_usd"]
        if status["status"] == FINISHED:
            finished += 1
        elif status["status"] == WAITING:
            waiting += _waiting_lines(programme, orte, nummer, status)
        else:
            reason = status["reason"] or "ohne Grund"
            other += ["", _head(orte, nummer, status), f"  Grund: {reason}"]
    total = f"Fertig: {finished}. Kosten aller Läufe: {cost:.2f} USD."
    return [*(waiting or ["", "Keine Bewerbung wartet auf dich."]),
            *other, "", total]


def run_status(programme, orte, nummer):
    """Die Ausgabe von ``ki-dev status`` zum Lauf ``nummer``."""
    text = programme.rufe(
        "ki-dev", "-f", str(ABLAUF), "status", nummer,
        "--runs-dir", str(orte.laeufe),
    )
    try:
        return json.loads(text)
    except ValueError as fehler:
        raise StartFehler("ki-dev status gibt kein JSON aus") from fehler


def _head(orte, nummer, status):
    kind = "wartet" if status["status"] == WAITING else status["status"]
    cost = status["usage"]["cost_usd"]
    return (
        f"{nummer} {kind}: {status['state']} · {cost:.2f} USD · "
        f"{_title(orte, nummer)}"
    )


def _title(orte, nummer):
    path = orte.bewerbungen / nummer / "eingabe" / "bewerbung.json"
    try:
        return json.loads(path.read_text("utf-8"))["titel"]
    except (OSError, ValueError, KeyError, TypeError):
        return "(Titel nicht lesbar)"


def _waiting_lines(programme, orte, nummer, status):
    answers = status.get("answers") or []
    command = shlex.join([
        programme.pfade["ki-dev"], "-f", str(ABLAUF), "resume", nummer,
        "--runs-dir", str(orte.laeufe), "--answer",
    ])
    return [
        "", _head(orte, nummer, status),
        f"  Ergebnis: {orte.bewerbungen / nummer / 'ausgabe'}",
        f"  Antworten: {', '.join(answers)}",
        f"  Befehl: {command} '{{\"event\": \"…\"}}'",
    ]
