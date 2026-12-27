"""Kontextblöcke zu den Vorabfragen an den Menschen.

``earlier_answers`` und ``suggestion_findings`` gehen an den Frage-Aufruf,
``proposed_questions`` an den Halt, ``answers_to_tune`` und
``wording_findings`` an die Abstimmung, ``wording_proposals`` an deren Halt,
``pre_answer_findings`` an beide Halte und ``pre_answers`` an Schreiber und
Korrektor. Wie ``blocks`` importiert
dieses Modul kein ki_dev.
"""

import yaml

from .block_teile import FORMER_WORDING, befundliste
from .block_teile import indented as _indented
from .concerns import open_hit_lines, short_concern_lines
from .quotes import normalized
from .reworded_answers import is_demoted
from .wording_reads import short_reading_lines
from .wordings import missing_text

NO_REASON = (
    "weggelassen: Nenne im Brief keinen Grund, warum die Bewerbung diesem "
    "Unternehmen oder Bereich gilt."
)
OMITTED = "weggelassen: nimm dazu nichts an."
NO_SUGGESTION = "Kein Vorschlag mit gültiger Fundstelle."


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
        if "wording" in entry:
            lines += [
                "", "Bestätigte Fassung:", "", *_indented(entry["wording"]),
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


def answers_to_tune(turn):
    """Jede Frage mit Vorschlägen und der Antwort des Menschen."""
    lines = ["", "## Fragen und Antworten des Menschen"]
    pairs = zip(
        turn.data["pre_questions"], turn.data["pre_drafts"], strict=True
    )
    for number, (question, draft) in enumerate(pairs, 1):
        lines += [
            "", f"Frage {number} ({question['kind']}):",
            "", *_indented(question["text"]),
        ]
        for suggestion in question["suggestions"]:
            lines += [
                "", f"Vorschlag, Fundstelle {suggestion['origin']}:",
                "", *_indented(suggestion["text"]),
            ]
        if draft["answer"] is None:
            lines += ["", "Weggelassen; keine Abstimmung."]
            continue
        lines += ["", _answer_label(draft), "", *_indented(draft["answer"])]
        if "concern" in draft:
            lines += ["", CONCERN_LABEL, "", *_indented(draft["concern"])]
    return lines


CONCERN_LABEL = (
    "Einwand des Menschen gegen diesen Vorschlag (Vorgabe an die Fassung, "
    "keine Aussage über die Person):"
)


def _answer_label(draft):
    if draft["own"]:
        return "Eigener Text des Menschen, abzustimmen:"
    if "concern" in draft:
        return "Gewählter Vorschlag, mit Einwand abzustimmen:"
    return "Gewählter Vorschlag; keine Abstimmung:"


def wording_findings(turn):
    return befundliste(
        "## Befunde zu deiner letzten Antwort",
        turn.data.get("wording_findings"),
    )


def wording_proposals(turn):
    """Je Antwort kurz beide Fassungen; das Übrige steht in der Datei.

    Zu einem Einwand steht vor den Fassungen, wie der Ablauf ihn verstanden
    hat, und an einer Fassung, wenn sie ihn nicht behebt. Läufe von vor der
    Einwandprüfung haben kein ``concern_hits``.
    Jede Angabe ist eine Zeile mit Namen davor: Keine wird Überschrift.
    """
    rest = (
        "Frage, deine Antwort, Absichten und vollständige Lesungen: "
        f"{turn.data['wording_file']}"
    )
    hits = turn.data.get("concern_hits") or []
    lines = ["", "## Abstimmung deiner Antworten", "", rest]
    for wording in turn.data["pre_wordings"]:
        draft = turn.data["pre_drafts"][wording["number"] - 1]
        lines += [
            "", f"Frage {wording['number']} ({draft['kind']})",
            f"Es fehlt: {normalized(missing_text(wording))}",
            *short_concern_lines(wording, draft),
        ]
        for number, version in enumerate(wording["versions"], 1):
            lines += [
                "", f"Fassung {number}: {normalized(version['wording'])}",
                f"Anzeige: „{normalized(version['job_quote'])}“",
                *open_hit_lines(version["id"], hits),
                *short_reading_lines(
                    version["id"], turn.data["text_readings"]
                ),
            ]
    return lines


def pre_answer_findings(turn):
    return befundliste(
        "## Meldung zur letzten Antwort",
        turn.data.get("pre_answer_findings"),
    )


CONFIRMED_LABEL = "Antwort:"
FACTS_LABEL = "Angabe (kein bestätigter Wortlaut):"
DEMOTED_LABEL = (
    "Angabe: Nur die Tatsachen gelten, der Wortlaut wird nicht übernommen:"
)


def pre_answers(turn):
    """Die Antworten auf die Vorabfragen; ohne Vorabfragen nichts.

    Mit der Nummer nennt der Schreiber eine Antwort in ``reworded``. Unter
    einer Antwort steht jeder frühere Wortlaut als nicht zu übernehmen.
    """
    entries = turn.data["pre_answers"]
    if not entries:
        return []
    lines = ["", "## Antworten des Menschen vor dem Schreiben"]
    for number, entry in enumerate(entries, 1):
        lines += [
            "", f"Frage {number} ({entry['kind']}):",
            "", *_indented(entry["question"]), "",
        ]
        if entry["answer"] is not None:
            lines += [_wording_label(entry), "", *_indented(entry["answer"])]
        else:
            lines.append(
                NO_REASON if entry["kind"] == "motivation" else OMITTED
            )
        for text in entry.get("former_wordings", []):
            lines += ["", f"{FORMER_WORDING}:", "", *_indented(text)]
    return lines


def _wording_label(entry):
    if entry["confirmed"]:
        return CONFIRMED_LABEL
    return DEMOTED_LABEL if is_demoted(entry) else FACTS_LABEL
