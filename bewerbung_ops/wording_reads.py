"""Zwei Lesungen einzelner Texte durch Leser ohne Vorwissen; ohne KI.

Dieses Modul kennt nur Texte mit Kennung (``texts_to_read``: ``id`` und
``text``), nicht, woher sie kommen; die Stelle zeigt der Block ``stelle``.
Die Rolle ``blind_reader`` liest sie zweimal, je in frischer Sitzung;
``check_readings`` prüft jede Lesung und sammelt sie in ``text_readings``.
Die Lesungen sind Auskunft für den Menschen, kein Tor. Wie ``blocks``
importiert dieses Modul kein ki_dev.
"""

from .block_teile import befundliste, indented
from .quotes import normalized, quoted_in

READINGS = 2

READ_ON = {True: "weiterlesen", False: "weglegen"}
BOTH_READ_ON = "Beide lesen weiter"
BOTH_PUT_AWAY = "Beide legen weg"
DISAGREE = "Uneinig"
ALL_CLEAR = "nichts"


def check_readings(context):
    """Eine Lesung annehmen oder abweisen.

    Jede Kennung muss genau einmal vorkommen und jedes Zitat (``quote`` und
    jedes in ``unclear``) wörtlich (Leerraum vereinheitlicht) im Text seiner
    Kennung stehen. Sonst ist das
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
    by_id = {text["id"]: text["text"] for text in texts}
    problems = []
    for number, reading in enumerate(readings):
        if reading["id"] not in by_id:
            problems.append(f"readings.{number}.id: unbekannte Kennung.")
            continue
        problems += [
            f"readings.{number}.{field}: steht nicht wörtlich in "
            f"{reading['id']}."
            for field, quote in _quotes(reading)
            if not quoted_in(quote, by_id[reading["id"]])
        ]
    for text_id in by_id:
        count = sum(reading["id"] == text_id for reading in readings)
        if count != 1:
            problems.append(
                f"Kennung {text_id}: {count}-mal gelesen statt genau einmal."
            )
    return problems


def _quotes(reading):
    """Jedes Zitat einer Lesung mit seinem Feldpfad."""
    yield "quote", reading["quote"]
    for number, quote in enumerate(reading["unclear"]):
        yield f"unclear.{number}", quote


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


def short_reading_lines(text_id, text_readings):
    """Je Leser eine Zeile, Unklares ohne Doppelte, die Übereinstimmung."""
    readings = readings_of(text_id, text_readings)
    lines = [
        f"Leser {number}: {READ_ON[reading['read_on']]}. "
        f"{normalized(reading['conclusion'])}"
        for number, reading in enumerate(readings, 1)
    ]
    # Ein dict behält die Reihenfolge der ersten Nennung.
    unclear = dict.fromkeys(
        normalized(quote) for reading in readings
        for quote in reading["unclear"]
    )
    if unclear:
        quotes = ", ".join(f"„{quote}“" for quote in unclear)
        lines.append(f"Nicht einzuordnen: {quotes}")
    return [*lines, agreement(readings)]


def reading_lines(text_id, text_readings):
    """Beide Lesungen eines Textes vollständig und ob sie übereinstimmen."""
    readings = readings_of(text_id, text_readings)
    lines = []
    for number, reading in enumerate(readings, 1):
        lines += [
            "", f"Lesung {number}: {READ_ON[reading['read_on']]}",
            "", "Schluss:", "", *indented(reading["conclusion"]),
            "", "Zweck:", "", *indented(reading["purpose"]),
            "", "Ausschlaggebende Stelle:", "", *indented(reading["quote"]),
            "", "Nicht einzuordnen:", "",
            *indented("\n".join(reading["unclear"]) or ALL_CLEAR),
        ]
    return [*lines, "", agreement(readings)]


def readings_of(text_id, text_readings):
    """Zu einem Text der Eintrag jeder Lesung, in ihrer Reihenfolge."""
    return [
        next(r for r in reading if r["id"] == text_id)
        for reading in text_readings
    ]


def agreement(readings):
    """Eine Zeile: Lesen beide weiter, legen beide weg oder keins davon?"""
    votes = {reading["read_on"] for reading in readings}
    if len(votes) > 1:
        return DISAGREE
    return BOTH_READ_ON if votes == {True} else BOTH_PUT_AWAY
