"""Arbeitszustand vor der Freigabe: die offenen Funde und die Restliste."""

from .blind_read import read_letter_text
from .claim_sources import ANSCHREIBEN, EMAIL, claim_sources
from .findings import earlier_split, open_entries, open_findings, restliste
from .quotes import fassung_texts, normalized
from .store import brief_texte, restliste_schreiben


def collect_findings(context):
    """Die offenen Funde bilden und mit der Restliste ablegen; ohne KI.

    ``open_findings`` geht an die Freigabe (Form und Reihenfolge:
    ``findings.open_entries``). Dahinter stehen die Funde früherer Runden,
    deren Zitat noch im Brief, in der gebauten Fassung oder in der Stelle
    steht oder die keines haben (``findings.earlier_split``). ``ausgabe/restliste.yaml``
    nennt die offenen mit ``state`` ``open``, die früheren mit
    geändertem Zitat mit ``text_changed`` und jeden an eine Korrektur
    gegebenen Befund mit ``sent_to_correction``, je mit ``origin``. Die Op
    läuft auf jedem Weg zur Freigabe, auch ohne Anschreiben und nach einer
    zweimal abgewiesenen Antwort des Lesers; die Liste ist dann gültig,
    notfalls leer. ``claim_sources`` nennt zu jeder offenen unbelegten
    Aussage ihre Orte (``claim_sources.claim_sources``); Freigabe und
    Streichbefunde zeigen sie gleich.
    """
    daten = context.inputs
    letzte = open_entries(
        daten["letter_alarms"], daten["blind_objections"],
        daten["kept_objections"], daten["blind_notes"],
        daten["decided_objections"],
    )
    stehen, geaendert = _earlier(context, letzte)
    eintraege = [*letzte, *stehen]
    funde = open_findings(eintraege)
    restliste_schreiben(
        context.workdir,
        restliste(eintraege, daten["sent_to_correction"], geaendert),
    )
    return {
        "event": "done", "open_findings": funde,
        "claim_sources": _claim_sources(context),
    }


def _earlier(context, letzte):
    """Frühere Funde teilen; Brief, Fassung und Stelle liest nur, wer welche hat.

    Frühere Funde gibt es nur mit Anschreiben; ohne sie liegt keines vor.
    """
    daten = context.inputs
    if not daten["earlier_findings"]:
        return [], []
    texts = [
        normalized(read_letter_text(context.workdir)),
        *fassung_texts(daten["fassung"]), normalized(daten["stelle"]),
    ]
    return earlier_split(daten["earlier_findings"], letzte, texts)


def _claim_sources(context):
    """Die Orte der offenen Aussagen; den Brief liest nur, wer einen hat."""
    daten = context.inputs
    if not daten["unsupported"]:
        return []
    texte = [] if daten["bogen"] is None else brief_texte(context.workdir)
    return claim_sources(
        daten["unsupported"], daten["vorschlag"], daten["fassung"],
        dict(zip((ANSCHREIBEN, EMAIL), texte)),
    )
