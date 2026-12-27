"""Kontextblöcke: Änderungen am Wortlaut, fehlende Texte, offene Funde.

``confirmed_changes`` geht an den Prüfer, alle anderen an die Freigabe.

Wie ``blocks`` importiert dieses Modul kein ki_dev.
"""

from .confirmed_changes import merged_changes, net_changes
from .confirmed_text import hints_of_run, protection_mark
from .reworded_answers import is_demoted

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
    "Das sind alle Ersetzungen der Korrektur; mehrere an einem Satz stehen "
    "als eine da, mit dem ersten alten und dem letzten neuen Wortlaut. Bei "
    "„vom Bewerber bestätigt“ hattest du den alten Wortlaut bestätigt, bei "
    "„aus deinem Hinweis“ stand er in einem deiner Hinweise; in diesem Lauf "
    "trat der neue an seine Stelle. Deine abgelegten Antworten und Hinweise behalten "
    "den alten."
)

REWORDED_HEADING = "## Bestätigte Antworten mit neuem Wortlaut"
REWORDED_REMARK = (
    "Diese Antworten hattest du bestätigt; nach deinem Hinweis oder durch "
    "eine Korrektur ist ihr Wortlaut geändert. Geschützt ist jetzt der "
    "jetzige, neue Sätze darin hat die KI geschrieben. Die früheren sind für "
    "Schreiber und Korrektor als nicht zu übernehmen vermerkt."
)
DEMOTED = (
    "Kein Satz dieser Antwort steht noch im Brief: Sie ist nur noch Angabe. "
    "Ihre Tatsachen gelten, ihr Wortlaut nicht."
)

CONFIRMED_CHANGES_HEADING = "## Geänderte bestätigte oder vorgegebene Sätze"
CONFIRMED_CHANGES_RULES = """\
Den alten Wortlaut hat der Mensch bestätigt oder in einem Hinweis vorgegeben,
eine Korrektur hat ihn durch den neuen ersetzt. Ein Hinweis ist kein Beleg.
Vergleiche beide: Jede Tatsache und jeder Grund aus dem
alten muss auch im neuen stehen, anders formuliert oder gekürzt genügt.
Fehlt eine Aussage, ist das ein Befund mit ziel brief: Nenne, was fehlt,
und zitiere den neuen Wortlaut wörtlich in „…“, sonst darf die Korrektur
ihn nicht ändern. Ausnahme: Widerspricht die fehlende Aussage der gebauten
Fassung oder hat der Mensch sie nicht bestätigt, ist ihr Fehlen kein Befund."""


def confirmed_changes(turn):
    """Alter und neuer Wortlaut der geänderten geschützten Sätze.

    Mehrere Änderungen an einem Satz stehen als eine da; nur was im Brief
    noch gilt (``net_changes``). Ohne Änderung oder Anschreiben fehlt der
    Abschnitt.
    """
    changes = turn.data.get("letter_changes")
    if turn.data["bogen"] is None or not changes:
        return []
    standing = net_changes(changes, turn.data["plaetze"])
    if not standing:
        return []
    zeilen = ["", CONFIRMED_CHANGES_HEADING, "", CONFIRMED_CHANGES_RULES]
    for number, change in enumerate(standing, 1):
        zeilen += [
            "", f"Änderung {number}:",
            "Alt:", *_indented(change["old"]),
            "Neu:", *_indented(change["new"]),
        ]
    return zeilen


def letter_changes(turn):
    """Je Änderung der Korrektur alter und neuer Wortlaut und der Befund dazu.

    Mehrere Änderungen an einem Satz stehen als eine da (``merged_changes``).
    Ohne Änderung fehlt der Abschnitt.
    """
    changes = merged_changes(turn.data.get("letter_changes") or [])
    if not changes:
        return []
    zeilen = ["", CHANGES_HEADING, "", CHANGES_REMARK]
    for number, change in enumerate(changes, 1):
        mark = protection_mark(change["confirmed"], change["from_hint"])
        zeilen += [
            "", f"Änderung {number}{mark}:",
            "Alt:", *_indented(change["old"]),
            "Neu:", *_indented(change["new"] or "(gestrichen)"),
        ]
        for finding in change["findings"]:
            zeilen += ["Befund:", *_indented(finding)]
    return zeilen


def reworded_answers(turn):
    """Nach einem Hinweis je geänderter Antwort alter und neuer Wortlaut.

    Ohne Hinweis im Lauf oder zur früheren Bewerbung fehlt der Abschnitt; die
    Änderungen der Korrektur nennt dann ``letter_changes``.
    """
    entries = [
        entry for entry in turn.data.get("pre_answers") or []
        if entry.get("former_wordings") and entry["answer"] is not None
    ]
    if not entries or not hints_of_run(turn.data):
        return []
    zeilen = ["", REWORDED_HEADING, "", REWORDED_REMARK]
    for entry in entries:
        zeilen += ["", "Frage:", *_indented(entry["question"])]
        for text in entry["former_wordings"]:
            zeilen += ["Früherer Wortlaut:", *_indented(text)]
        zeilen += [DEMOTED] if is_demoted(entry) else [
            "Jetziger Wortlaut:", *_indented(entry["answer"]),
        ]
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
