"""Kontextblöcke zu unbelegten und bestätigten Aussagen."""

from pathlib import Path

from .block_teile import FORMER_WORDING, befundliste
from .claim_sources import source_of, source_text
from .confirmed_entries import DETAIL_FIELDS, SCOPES
from .objects import STATUS_LABELS
from .quotes import normalized
from .reworded_answers import former_texts
from .stock_files import confirmed_line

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

_SCOPE_MEANINGS = "\n".join(f"- {name}: {SCOPES[name]}" for name in SCOPES)

STOCK_RULES = f"""\
Die Angaben der folgenden Datei gehören zu diesem Abschnitt und gelten als
belegt. Felder je Eintrag: text (die Angabe), status, quellen (titel, dazu
fundstelle und zitat, der Wortlaut dort) und, soweit bekannt, projekt und
umfang. Suche dort mit Begriffen der Stelle und deiner Aufgabe und lies jeden
Treffer ganz; ein Text kann über mehrere Zeilen gehen. Suche dort, bevor du
etwas als unbelegt meldest oder erfragst. Was in dieser Übergabe als früherer
Wortlaut vermerkt ist, übernimmst du auch von dort nicht. Nenne eine Angabe
nur in ihrem Umfang:
{_SCOPE_MEANINGS}"""

DETAIL_RULES = (
    "Unter einer Angabe stehen, soweit bekannt, Status, Projekt, Umfang, "
    "Quelle (Fundstelle) und Zitat (Wortlaut dort). Nenne sie nur in diesem Umfang."
)

DETAIL_LABELS = {
    "status": "Status", "projekt": "Projekt", "umfang": "Umfang", "quelle": "Quelle",
    "zitat": "Zitat",
}


def human_claims(turn):
    """Bestätigte Angaben, danach die abgelehnten der früheren Bewerbung."""
    return [*confirmed_claims(turn), *_rejected_claims(turn)]


def confirmed_claims(turn):
    """Angaben, die der Mensch bestätigt hat: Verweis und Wortlaut.

    Der Bestand aus der Ablage (Texte mit ``status`` in
    ``confirmed_details``) wächst mit jeder Bewerbung; für ihn steht nur der
    Verweis auf seine Datei (``stock_files``). Fehlt dort etwas, hält ein
    ``ValueError`` den Lauf vor dem Aufruf. Im Wortlaut steht, was zum Lauf
    gehört: im Lauf Bestätigtes, Angaben aus Läufen von vor der Ablage und
    ein früherer Wortlaut einer Antwort.
    """
    claims = turn.data["confirmed_claims"]
    if not claims:
        return []
    details = turn.data["confirmed_details"]
    former = _former_wordings(turn)
    stock = [text for text in claims if "status" in details.get(text, {})]
    written = [
        text for text in claims
        if text not in stock or normalized(text) in former
    ]
    return [
        "", CONFIRMED_HEADING, *_stock_lines(stock),
        *_written_claims(written, details, former),
    ]


def _stock_lines(stock):
    """Leseregel und Verweis auf die Datei; ohne Bestand nichts."""
    if not stock:
        return []
    return ["", STOCK_RULES, "", confirmed_line(Path.cwd(), stock)]


def _written_claims(claims, details, former):
    """Jede Angabe eingerückt, darunter ihre Zusatzfelder.

    Wer den Brief schreibt, sieht an einem früheren Wortlaut (``former``)
    den Vermerk, ihn nicht zu übernehmen; belegt bleibt die Angabe.
    """
    lines = []
    if any(text in details for text in claims):
        lines += ["", DETAIL_RULES]
    for text in claims:
        lines += ["", *(f"    {line}" for line in text.splitlines())]
        if normalized(text) in former:
            lines.append(f"      {FORMER_WORDING}")
        if text in details:
            lines += _detail_lines(details[text])
    return lines


# Die Zustände, in denen eine Rolle Sätze des Briefs schreibt.
LETTER_STATES = ("brief", "ueberarbeitung", "nachbesserung")


def _former_wordings(turn):
    if turn.state not in LETTER_STATES:
        return set()
    return former_texts(turn.data.get("pre_answers") or [])


def _detail_lines(detail):
    """Die Zusatzfelder einer Angabe, tiefer eingerückt als ihr Text."""
    lines = []
    for field in ("status", *DETAIL_FIELDS):
        if field not in detail:
            continue
        value = detail[field]
        if field == "umfang":
            value = f"{value} ({SCOPES[value]})"
        elif field == "status":
            value = STATUS_LABELS[value]
        first, *rest = value.splitlines()
        lines.append(f"      {DETAIL_LABELS[field]}: {first}")
        lines += [f"        {line}" for line in rest]
    return lines


# Die Zustände von Auswähler und Schreiber.
REJECTED_STATES = (
    "auswahl", "pre_questions", "concern_sort", "wording", "brief",
    "ueberarbeitung",
)

REJECTED_RULES = """\
Der Mensch hat diese Aussagen abgelehnt. Sie stehen noch in der früheren
Bewerbung, aus der dieser Lauf Auswahl, Brief und E-Mail übernimmt. Übernimm
sie nicht in deine Antwort, auch nicht umformuliert, und stütze nichts darauf."""


def _rejected_claims(turn):
    """Abgelehnte Wortlaute aus ``previous``, jeder eingerückt.

    Nur ``revise`` füllt ``rejected_claims`` (``rejected_previous``).
    """
    texts = (turn.data.get("previous") or {}).get("rejected_claims")
    if not texts or turn.state not in REJECTED_STATES:
        return []
    lines = ["", "## Abgelehnte Aussagen; nicht übernehmen", "", REJECTED_RULES]
    for text in texts:
        lines += ["", *(f"    {line}" for line in text.splitlines())]
    return lines
