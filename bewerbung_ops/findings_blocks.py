"""Kontextblöcke zur Freigabe: Änderungen der Korrektur, fehlende Texte, Funde.

Wie ``blocks`` importiert dieses Modul kein ki_dev.
"""

from .confirmed_text import CONFIRMED_MARK

HEADING = "## Offene Funde"
REMARK = (
    "Das sind alle Funde der prüfenden Rollen, die der Brief nicht aufnimmt "
    "oder die keine Korrektur ausgelöst haben. Niemand hat sie geprüft. Die "
    "Nummern gelten nur für diese Liste; confirmed und rejected meinen "
    "weiter nur die unbelegten Aussagen."
)


MISSING_HEADING = "## Bestätigte Texte, die nicht im Brief stehen"
MISSING_REMARK = (
    "Diese Antworten hast du vor dem Schreiben bestätigt; der Brief enthält "
    "sie nicht wörtlich. Hat die Korrektur einen Satz geändert, steht hier "
    "sein neuer Wortlaut."
)

CHANGES_HEADING = "## Von der Korrektur geänderte Sätze"
CHANGES_REMARK = (
    "Die Korrektur hat diese Sätze nach einem Befund umformuliert. Bei "
    "„vom Bewerber bestätigt“ hattest du den alten Wortlaut bestätigt; in "
    "diesem Lauf gilt jetzt der neue. Deine abgelegten Antworten behalten den "
    "alten."
)


def letter_changes(turn):
    """Je Änderung der Korrektur alter und neuer Wortlaut und der Befund dazu.

    Ohne Änderung fehlt der Abschnitt.
    """
    changes = turn.data.get("letter_changes")
    if not changes:
        return []
    zeilen = ["", CHANGES_HEADING, "", CHANGES_REMARK]
    for number, change in enumerate(changes, 1):
        mark = CONFIRMED_MARK if change["confirmed"] else ""
        zeilen += [
            "", f"Änderung {number}{mark}:",
            "Alt:", *_indented(change["old"]),
            "Neu:", *_indented(change["new"] or "(gestrichen)"),
        ]
        for finding in change["findings"]:
            zeilen += ["Befund:", *_indented(finding)]
    return zeilen


def missing_confirmed(turn):
    """Je bestätigtem Text, der nicht im Brief steht, Frage und Wortlaut.

    Stehen alle im Brief, fehlt der Abschnitt.
    """
    missing = turn.data.get("missing_confirmed")
    if not missing:
        return []
    zeilen = ["", MISSING_HEADING, "", MISSING_REMARK]
    for entry in missing:
        zeilen += [
            "", "Frage:", *_indented(entry["question"]),
            "Wortlaut:", *_indented(entry["text"]),
        ]
    return zeilen


def open_findings(turn):
    """Jeder Fund mit Nummer, Text und Zitaten; Text von Rollen eingerückt.

    Die Liste steht auch ohne Fund (leer) nicht im Text.
    """
    findings = turn.data.get("open_findings")
    if not findings:
        return []
    zeilen = ["", HEADING, "", REMARK]
    for number, finding in enumerate(findings, 1):
        zeilen += ["", f"Fund {number}:", *_indented(finding["text"])]
        for ref in finding["refs"]:
            lines = _indented(ref["value"])
            zeilen += [f"    Zitat: {lines[0].lstrip()}", *lines[1:]]
    return zeilen


def _indented(text):
    return [f"    {zeile}" for zeile in text.splitlines()]
