"""Kontextblöcke zu den Vorabfragen an den Menschen.

``earlier_answers`` und ``suggestion_findings`` gehen an den Frage-Aufruf,
``proposed_questions`` an den Halt, ``answers_to_tune`` und
``wording_findings`` an die Abstimmung, ``wording_proposals`` an deren Halt,
``pre_answer_findings`` an beide Halte und ``pre_answers`` an Schreiber und
Korrektor. Wie ``blocks`` importiert
dieses Modul kein ki_dev.
"""

from pathlib import Path

from .block_teile import FORMER_WORDING, befundliste, value_text
from .block_teile import indented as _indented
from .concerns import open_hit_lines, short_concern_lines
from .quotes import normalized
from .replaced_claims import agreed_lines
from .reworded_answers import is_demoted
from .stock_files import answers_line
from .wording_reads import short_reading_lines
from .wordings import missing_text

NO_REASON = (
    "weggelassen: Nenne im Brief keinen Grund, warum die Bewerbung diesem "
    "Unternehmen oder Bereich gilt."
)
OMITTED = "weggelassen: nimm dazu nichts an."
NO_SUGGESTION = "Kein Vorschlag mit gültiger Fundstelle."


EARLIER_RULES = """\
Sie stehen in den YAML-Dateien des folgenden Ordners; spätere Dateinamen sind
neuer. Felder je Eintrag: kind (motivation, evidence oder objection),
question, answer, title (Titel der Bewerbung oder null) und, wenn der Mensch
eine Fassung bestätigt hat, wording; wording geht answer vor. Suche dort nach
kind und Begriffen der Stelle und lies jeden Treffer ganz; ein Text kann über
mehrere Zeilen gehen. Als source nennst du answer oder wording im vollen
Wortlaut."""


def earlier_answers(turn):
    """Verweis auf die Antworten früherer Bewerbungen; ohne welche nichts.

    Ihr Wortlaut steht nur im Ordner (``stock_files``). Fehlt dort eine
    Antwort der Laufdaten, hält ein ``ValueError`` den Lauf vor dem Aufruf.
    """
    entries = turn.data["earlier_answers"]
    if not entries:
        return []
    return [
        "", "## Frühere Antworten des Menschen", "", EARLIER_RULES,
        "", answers_line(Path.cwd(), entries),
    ]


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
                "", *_indented(value_text(suggestion["value"]), 8),
            ]
    return lines


def answers_to_tune(turn):
    """Jede Frage mit Vorschlägen und der Antwort des Menschen.

    Hat der Mensch Angaben abgelöst, fehlen die Vorschläge zu jeder Frage:
    Auch ein nicht gewählter könnte den alten Wert nennen.
    """
    replaced = turn.data["replaced_claims"]
    lines = ["", "## Fragen und Antworten des Menschen"]
    pairs = zip(
        turn.data["pre_questions"], turn.data["pre_drafts"], strict=True
    )
    for number, (question, draft) in enumerate(pairs, 1):
        lines += [
            "", f"Frage {number} ({question['kind']}):",
            "", *_indented(question["text"]),
        ]
        if not replaced:
            lines += _suggestion_lines(question["suggestions"])
        agreed = agreed_lines(number, replaced, ", abzustimmen")
        lines += agreed
        if draft["answer"] is None:
            lines += ["", "Weggelassen; keine Abstimmung."]
            continue
        if not agreed:
            lines += [
                "", _answer_label(draft), "", *_indented(draft["answer"]),
            ]
        if "concern" in draft:
            label = REPLACED_CONCERN_LABEL if agreed else CONCERN_LABEL
            lines += ["", label, "", *_indented(draft["concern"])]
    return lines


def _suggestion_lines(suggestions):
    lines = []
    for suggestion in suggestions:
        lines += [
            "", f"Vorschlag, Fundstelle {suggestion['origin']}:",
            "", *_indented(suggestion["text"]),
        ]
    return lines


CONCERN_LABEL = (
    "Einwand des Menschen gegen diesen Vorschlag (Vorgabe an die Fassung, "
    "keine Aussage über die Person):"
)
REPLACED_CONCERN_LABEL = (
    "Einwand des Menschen gegen die abgelöste Angabe (Vorgabe an die Fassung, "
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
