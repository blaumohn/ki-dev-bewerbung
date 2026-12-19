"""Kontextblöcke zu den Vorabfragen an den Menschen.

``earlier_answers`` und ``suggestion_findings`` gehen an den Frage-Aufruf,
``proposed_questions`` und ``pre_answer_findings`` an den Halt,
``pre_answers`` an Schreiber und Korrektor. Wie ``blocks`` importiert
dieses Modul kein ki_dev.
"""

import yaml

from .block_teile import befundliste

NO_REASON = (
    "weggelassen: Nenne im Brief keinen Grund, warum die Bewerbung diesem "
    "Unternehmen oder Bereich gilt."
)
OMITTED = "weggelassen: nimm dazu nichts an."
NO_SUGGESTION = "Kein Vorschlag mit gültiger Fundstelle."


def _indented(text, spaces=4):
    """Jede Zeile eingerückt: Keine wird Überschrift."""
    return [f"{' ' * spaces}{line}" for line in text.splitlines()]


def _value(value):
    if isinstance(value, str):
        return value
    text = yaml.safe_dump(value, allow_unicode=True, sort_keys=False)
    # Einen einzelnen Wert schließt YAML mit der Endmarke "..." ab.
    return text.removesuffix("...\n").rstrip()


def earlier_answers(turn):
    """Antworten früherer Bewerbungen, älteste zuerst."""
    entries = turn.data["earlier_answers"]
    if not entries:
        return []
    lines = ["", "## Frühere Antworten des Menschen"]
    for entry in entries:
        title = entry["title"] or "ohne Titel"
        lines += [
            "", f"{entry['kind']}, Bewerbung: {title}",
            "", "Frage:", "", *_indented(entry["question"]),
            "", "Antwort:", "", *_indented(entry["answer"]),
        ]
    return lines


def suggestion_findings(turn):
    return befundliste(
        "## Befunde zu deinen letzten Vorschlägen",
        turn.data.get("suggestion_findings"),
    )


def proposed_questions(turn):
    """Jede Frage mit Nummer, ihre Vorschläge mit Nummer und Fundstelle."""
    lines = ["", "## Fragen vor dem Schreiben"]
    for number, question in enumerate(turn.data["pre_questions"], 1):
        lines += [
            "", f"Frage {number} ({question['kind']}):",
            "", *_indented(question["text"]),
        ]
        if not question["suggestions"]:
            lines += ["", NO_SUGGESTION]
        for choice, suggestion in enumerate(question["suggestions"], 1):
            lines += [
                "", f"Vorschlag {choice}:",
                "", *_indented(suggestion["text"]),
                "", f"Fundstelle: {suggestion['origin']}",
                "", *_indented(_value(suggestion["value"]), 8),
            ]
    return lines


def pre_answer_findings(turn):
    return befundliste(
        "## Meldung zur letzten Antwort",
        turn.data.get("pre_answer_findings"),
    )


def pre_answers(turn):
    """Die Antworten auf die Vorabfragen; ohne Vorabfragen nichts."""
    entries = turn.data["pre_answers"]
    if not entries:
        return []
    lines = ["", "## Antworten des Menschen vor dem Schreiben"]
    for entry in entries:
        lines += [
            "", f"Frage ({entry['kind']}):",
            "", *_indented(entry["question"]), "",
        ]
        if entry["answer"] is not None:
            lines += ["Antwort:", "", *_indented(entry["answer"])]
        else:
            lines.append(
                NO_REASON if entry["kind"] == "motivation" else OMITTED
            )
    return lines
