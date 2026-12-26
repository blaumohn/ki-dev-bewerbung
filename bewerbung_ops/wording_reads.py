"""Zwei Lesungen einzelner Texte durch Leser ohne Vorwissen; ohne KI.

Dieses Modul kennt nur Texte mit Kennung (``texts_to_read``: ``id`` und
``text``), nicht, woher sie kommen; die Stelle zeigt der Block ``stelle``.
Die Rolle ``blind_reader`` liest sie zweimal, je in frischer Sitzung;
``check_readings`` prüft jede Lesung und sammelt sie in ``text_readings``.
Die Lesungen sind Auskunft für den Menschen, kein Tor. Wie ``blocks``
importiert dieses Modul kein ki_dev.
"""

from .block_teile import befundliste, indented
from .quotes import normalized

READINGS = 2

READ_ON = {True: "weiterlesen", False: "weglegen"}
BOTH_READ_ON = "Beide lesen weiter"
BOTH_PUT_AWAY = "Beide legen weg"
DISAGREE = "Uneinig"


def check_readings(context):
    """Eine Lesung annehmen oder abweisen.

    Jede Kennung muss genau einmal vorkommen und jedes Zitat wörtlich
    (Leerraum vereinheitlicht) im Text seiner Kennung stehen. Sonst ist das
    Ereignis beim ersten Mal je Lesung ``rejected``, und der Leser antwortet
    einmal erneut; beim zweiten Mal bricht der Lauf mit ``ValueError`` ab.
    Eine gültige Lesung kommt an ``text_readings``: ``read_again``, solange
    eine fehlt, sonst ``done``.
    """
    data = context.inputs
    accepted = data["text_readings"]
    problems = reading_problems(data["texts_to_read"], data["readings"])
    if problems and data["reading_rejections"] == 0:
        return {
            "event": "rejected", "text_readings": accepted,
            "reading_findings": problems, "reading_rejections": 1,
        }
    if problems:
        raise ValueError(
            f"Lesung {len(accepted) + 1} zweimal unbrauchbar: "
            f"{' '.join(problems)}"
        )
    accepted = [*accepted, data["readings"]]
    return {
        "event": "done" if len(accepted) == READINGS else "read_again",
        "text_readings": accepted,
        "reading_findings": [], "reading_rejections": 0,
    }


def reading_problems(texts, readings):
    """Je Verstoß eine Meldung mit Feldpfad oder Kennung, ohne Zitat."""
    by_id = {text["id"]: normalized(text["text"]) for text in texts}
    problems = []
    for number, reading in enumerate(readings):
        if reading["id"] not in by_id:
            problems.append(f"readings.{number}.id: unbekannte Kennung.")
        elif not _quoted(reading["quote"], by_id[reading["id"]]):
            problems.append(
                f"readings.{number}.quote: steht nicht wörtlich in "
                f"{reading['id']}."
            )
    for text_id in by_id:
        count = sum(reading["id"] == text_id for reading in readings)
        if count != 1:
            problems.append(
                f"Kennung {text_id}: {count}-mal gelesen statt genau einmal."
            )
    return problems


def _quoted(quote, text):
    """Ein leeres Zitat steht nirgends."""
    needle = normalized(quote)
    return bool(needle) and needle in text


def texts_to_read(turn):
    """Jeder Text mit seiner Kennung, für den Leser."""
    lines = ["", "## Texte"]
    for text in turn.data["texts_to_read"]:
        lines += ["", f"{text['id']}:", "", *indented(text["text"])]
    return lines


def reading_findings(turn):
    return befundliste(
        "## Befunde zu deiner letzten Antwort",
        turn.data.get("reading_findings"),
    )


def reading_lines(text_id, text_readings):
    """Beide Lesungen eines Textes und ob sie übereinstimmen."""
    readings = [
        next(r for r in reading if r["id"] == text_id)
        for reading in text_readings
    ]
    lines = []
    for number, reading in enumerate(readings, 1):
        lines += [
            "", f"Lesung {number}: {READ_ON[reading['read_on']]}",
            "", "Schluss:", "", *indented(reading["conclusion"]),
            "", "Zweck:", "", *indented(reading["purpose"]),
            "", "Ausschlaggebende Stelle:", "", *indented(reading["quote"]),
        ]
    return [*lines, "", agreement(readings)]


def agreement(readings):
    """Eine Zeile: Lesen beide weiter, legen beide weg oder keins davon?"""
    votes = {reading["read_on"] for reading in readings}
    if len(votes) > 1:
        return DISAGREE
    return BOTH_READ_ON if votes == {True} else BOTH_PUT_AWAY
