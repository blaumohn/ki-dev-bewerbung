"""Kontextblöcke zum Leser ohne Vorwissen.

``blind_letter``, ``blind_questions``, ``decided_points`` und
``blind_findings`` gehören zur Übergabe an die Rolle ``blind_reader``,
``blind_notes``, ``blind_objections`` und ``kept_objections`` zur Freigabe.
Wie ``blocks`` importiert dieses Modul kein ki_dev.
"""

from pathlib import Path

from .blind_read import read_blind_questions, read_letter_text
from .block_teile import befundliste

NOTES_HEADING = "## Eindruck eines Lesers ohne Vorwissen"
NOTES_REMARK = (
    "Das sind Eindrücke eines Lesers, der Stelle, Anschreiben und Lebenslauf "
    "zum ersten Mal sieht. Sie sind keine Befunde: Niemand hat sie geprüft, "
    "und sie lösen keine Korrektur aus. Was davon stimmt, gibst du mit "
    "brief_aendern an den Schreiber."
)
NOTICE_HEADING = "## Eindruck eines Lesers ohne Vorwissen: keine Eindrücke"
NOTICE_REMARK = (
    "Die Antworten des Lesers waren zweimal unbrauchbar; es gibt keine "
    "Eindrücke. Das hat keine Korrektur ausgelöst. Meldung zur letzten "
    "Antwort:"
)
QUOTE_NOT_FOUND = "Zitat nicht gefunden"
OBJECTIONS_HEADING = "## Offene Einwände des HR-Lesers"
KEPT_HEADING = "## Einwände, die die Korrektur stehen lässt"


def blind_letter(_turn):
    """Das zusammengesetzte Anschreiben wie an der Freigabe.

    Die Übergabe wird im Arbeitsordner gerendert (wie ``freigabe_markdown``),
    dort liegt ``ausgabe/anschreiben.md``.
    """
    return ["", "## Anschreiben", "", read_letter_text(Path.cwd())]


def blind_questions(_turn):
    """Jede offene Frage mit ``id``."""
    zeilen = ["", "## Fragen", ""]
    zeilen += [
        f"- {frage['id']}: {frage['question']}"
        for frage in read_blind_questions()
    ]
    return zeilen


def decided_points(turn):
    """Jeder entschiedene Punkt mit ``id``."""
    zeilen = ["", "## Dazu ist entschieden", ""]
    for point in turn.data["decided_points"]:
        first, *rest = point["text"].strip().splitlines()
        zeilen += [f"- {point['id']}: {first}", *(f"    {r}" for r in rest)]
    return zeilen


def blind_objections(turn):
    """Die offenen Einwände wörtlich, jede Zeile eingerückt."""
    objections = turn.data.get("blind_objections")
    if not objections:
        return []
    zeilen = ["", OBJECTIONS_HEADING]
    for objection in objections:
        zeilen += ["", *(f"    {z}" for z in objection["text"].splitlines())]
        if objection["quote"].strip():
            quote = objection["quote"].splitlines()
            zeilen += [f"    Zitat: {quote[0]}"]
            zeilen += [f"    {z}" for z in quote[1:]]
    return zeilen


def kept_objections(turn):
    """Einwände, die die Korrektur stehen lässt, je mit Grund."""
    kept = turn.data.get("kept_objections")
    if not kept:
        return []
    zeilen = ["", KEPT_HEADING]
    for entry in kept:
        zeilen += ["", *(f"    {z}" for z in entry["finding"].splitlines())]
        reason = entry["reason"].splitlines()
        zeilen += [f"    Grund: {reason[0]}"]
        zeilen += [f"    {z}" for z in reason[1:]]
    return zeilen


def blind_findings(turn):
    """Meldung zur abgewiesenen letzten Antwort."""
    return befundliste(
        "## Meldung zur letzten Antwort", turn.data.get("blind_findings")
    )


def blind_notes(turn):
    """Die Eindrücke je Frage mit Zitaten; ohne Eindrücke nichts.

    Jede Zeile des Lesers ist eingerückt: Keine wird Überschrift.
    """
    notes = turn.data.get("blind_notes")
    if not notes:
        return []
    zeilen = ["", NOTES_HEADING, "", NOTES_REMARK]
    for note in notes:
        zeilen += ["", f"- {note['id']}: {note['question']}", ""]
        zeilen += [f"    {zeile}" for zeile in note["text"].splitlines()]
        for quote in note["quotes"]:
            zeilen += ["", *_quote_lines(quote)]
    return zeilen


def blind_notice(turn):
    """Die Meldung, wenn auch die zweite Antwort abgewiesen wurde.

    Nur ohne Eindrücke und mit Meldung; sonst nichts.
    """
    findings = turn.data.get("blind_findings")
    if turn.data.get("blind_notes") or not findings:
        return []
    return [
        "", NOTICE_HEADING, "", NOTICE_REMARK, "",
        *(f"- {befund}" for befund in findings),
    ]


def _quote_lines(quote):
    lines = [f"    {zeile}" for zeile in quote["quote"].splitlines()]
    lines[0] = f"    Zitat: {lines[0].lstrip()}"
    if not quote["found"]:
        lines.append(f"    ({QUOTE_NOT_FOUND})")
    return lines
