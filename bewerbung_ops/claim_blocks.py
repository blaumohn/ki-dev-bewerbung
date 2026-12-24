"""Kontextblöcke zu unbelegten und bestätigten Aussagen."""

from .block_teile import befundliste
from .claim_sources import source_of, source_text
from .confirmed_entries import DETAIL_FIELDS, SCOPES

CLAIM_PLACES = {
    "brief": "Anschreiben oder E-Mail", "auswahl": "Belege oder Lebenslauf",
}

CLAIM_RULES = """\
Der Prüfer hat Angaben über dich gefunden, die weder die Lebenslauf-Daten
noch die Belege tragen. Unter jeder steht ihre Quelle: der Ort (Belege,
Anschreiben, E-Mail, Lebenslauf), bei Belegen die Fundstelle und der
belegte Wert. Bei freigeben beantwortest du jede Aussage: Ihre Nummer steht
in confirmed, wenn sie stimmt, oder in rejected, wenn sie nicht stimmt,
etwa {"event": "freigeben", "confirmed": [1, 3], "rejected": [2]}. Jede
Nummer steht in genau einer der beiden Listen; [] nennt keine.

ACHTUNG: Fehlt bei freigeben eine Nummer oder steht sie doppelt oder in
beiden Listen, gilt die Antwort als unklar: Nichts wird abgelegt oder
gestrichen, und der Lauf hält mit einer Meldung wieder hier. Nicht genannt
heißt nicht nein. Nennt rejected eine Aussage, endet der Lauf noch nicht:
Sie wird gestrichen, Programm und KI prüfen neu, und der Lauf hält wieder
hier. Wer streicht, sieht dieselbe Quelle wie du.

Bei aendern und brief_aendern ist confirmed freiwillig: Genannte Nummern
gelten als bestätigt, die übrigen bleiben offen, ohne Streichung; rejected
gilt dort als unklar. Bestätigte Angaben gelten als belegt, und das Paket
legt sie im Datenordner unter confirmed/ ab. Jede Nummer ist eine ganze
Zahl ab 1."""


def unsupported_claims(turn):
    """Die offenen Aussagen nummeriert, ihr Zitat und ihre Quelle eingerückt.

    Eingerückt wird jede Zeile des Zitats: Keine wird Überschrift. Die
    Quelle kommt aus ``claim_sources`` (``claim_sources.source_text``), wie
    in den Streichbefunden von ``release``.
    """
    claims = turn.data.get("unsupported")
    if not claims:
        return []
    sources = turn.data["claim_sources"]
    lines = ["", "## Unbelegte Aussagen", "", CLAIM_RULES]
    for number, claim in enumerate(claims, 1):
        lines += ["", f"{number}. {CLAIM_PLACES[claim['target']]}:", ""]
        lines += _quote_and_source(
            claim["quote"], source_of(sources, claim["quote"]),
        )
    return [*lines, ""]


STRUCK_RULES = """\
Der Mensch hat diese Aussagen an der Freigabe nicht bestätigt; sie sind
gestrichen. Unter jeder steht ihre Quelle, wie der Mensch sie gesehen hat.
Prüfe, dass Brief und Belege nicht mehr sagen als der belegte Wert: Steht
eine Aussage noch da oder sagt ein Satz mehr als dieser Wert, melde einen
Befund an die Rolle, die ihn geschrieben hat (ziel), nicht als unsupported.
Ohne belegten Wert darf nichts davon stehen bleiben."""


def struck_claims(turn):
    """Die zuletzt gestrichenen Aussagen für den Prüfer, mit Quelle.

    ``release`` legt sie mit den Orten aus ``claim_sources`` ab; Zitat und
    Quelle stehen hier wie in der Freigabe.
    """
    struck = turn.data.get("struck_claims")
    if not struck:
        return []
    lines = ["", "## Vom Menschen nicht bestätigte Aussagen", "", STRUCK_RULES]
    for number, claim in enumerate(struck, 1):
        lines += ["", f"{number}. Nicht bestätigt:", ""]
        lines += _quote_and_source(claim["quote"], claim["orte"])
    return [*lines, ""]


def _quote_and_source(quote, orte):
    """Zitat Zeile für Zeile eingerückt, darunter die Quelle."""
    lines = [f"    {line}" for line in quote.splitlines()]
    return [*lines, "", f"    {source_text(orte)}"]


def confirmation_findings(turn):
    found = befundliste(
        "## Meldung zur letzten Antwort",
        turn.data.get("confirmation_findings"),
    )
    return [*found, ""] if found else []


CONFIRMED_HEADING = "## Vom Menschen bestätigte Angaben; sie gelten als belegt"

DETAIL_RULES = (
    "Unter einer Angabe stehen, soweit bekannt, Projekt, Umfang, Quelle "
    "(Fundstelle) und Zitat (Wortlaut dort). Nenne sie nur in diesem Umfang."
)

DETAIL_LABELS = {
    "projekt": "Projekt", "umfang": "Umfang", "quelle": "Quelle",
    "zitat": "Zitat",
}


def confirmed_claims(turn):
    """Angaben, die der Mensch bestätigt hat, jede eingerückt.

    Unter einem Text stehen seine Zusatzfelder aus ``confirmed_details``;
    ohne welche sieht der Abschnitt aus wie nur mit Texten.
    """
    claims = turn.data["confirmed_claims"]
    details = turn.data["confirmed_details"]
    if not claims:
        return []
    lines = ["", CONFIRMED_HEADING, ""]
    if any(text in details for text in claims):
        lines += [DETAIL_RULES, ""]
    for text in claims:
        lines += [f"    {line}" for line in text.splitlines()]
        if text in details:
            lines += _detail_lines(details[text])
        lines.append("")
    return lines[:-1]


def _detail_lines(detail):
    """Die Zusatzfelder einer Angabe, tiefer eingerückt als ihr Text."""
    lines = []
    for field in DETAIL_FIELDS:
        if field not in detail:
            continue
        value = detail[field]
        if field == "umfang":
            value = f"{value} ({SCOPES[value]})"
        first, *rest = value.splitlines()
        lines.append(f"      {DETAIL_LABELS[field]}: {first}")
        lines += [f"        {line}" for line in rest]
    return lines
