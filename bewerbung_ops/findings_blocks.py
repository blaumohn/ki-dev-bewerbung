"""Kontextblöcke zur Freigabe: fehlende bestätigte Texte, offene Funde ab 1.

Wie ``blocks`` importiert dieses Modul kein ki_dev.
"""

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
    "sie nicht wörtlich."
)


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
