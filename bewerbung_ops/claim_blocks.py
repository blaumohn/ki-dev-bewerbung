"""Kontextblöcke der Freigabe zu unbelegten Aussagen."""

from .block_teile import befundliste

CLAIM_PLACES = {
    "brief": "Anschreiben oder E-Mail", "auswahl": "Belege oder Lebenslauf",
}

CLAIM_RULES = """\
Der Prüfer hat Angaben über dich gefunden, die weder die Lebenslauf-Daten
noch die Belege tragen. Stimmt eine, nenne ihre Nummer in confirmed, etwa
{"event": "freigeben", "confirmed": [1, 3]}. Bei freigeben ist confirmed
Pflicht; [] bestätigt nichts.

ACHTUNG: Nennst du bei freigeben nicht alle Nummern, endet der Lauf noch
nicht: Die nicht genannten Aussagen werden gestrichen, Programm und KI
prüfen neu, und der Lauf hält wieder hier.

Bei aendern und brief_aendern ist confirmed freiwillig: Genannte Nummern
gelten als bestätigt, die übrigen bleiben offen, ohne Streichung. Bestätigte
Angaben gelten als belegt, und das Paket legt sie im Datenordner unter
confirmed/ ab. Jede Nummer ist eine ganze Zahl ab 1 und steht höchstens
einmal."""


def unsupported_claims(turn):
    """Die offenen Aussagen nummeriert, ihr Zitat eingerückt.

    Eingerückt wird jede Zeile des Zitats: Keine wird Überschrift.
    """
    claims = turn.data.get("unsupported")
    if not claims:
        return []
    lines = ["", "## Unbelegte Aussagen", "", CLAIM_RULES]
    for number, claim in enumerate(claims, 1):
        lines += ["", f"{number}. {CLAIM_PLACES[claim['target']]}:", ""]
        lines += [f"    {line}" for line in claim["quote"].splitlines()]
    return [*lines, ""]


def confirmation_findings(turn):
    found = befundliste(
        "## Meldung zur letzten Antwort",
        turn.data.get("confirmation_findings"),
    )
    return [*found, ""] if found else []
