"""Arbeitszustand vor der Freigabe: die offenen Funde und die Restliste."""

from .blind_read import read_letter_text
from .claim_sources import ANSCHREIBEN, EMAIL, claim_sources, standing_claims
from .confirmed_text import confirmed_texts, missing_confirmed
from .findings import (
    earlier_split,
    item_entries,
    open_entries,
    open_findings,
    restliste,
)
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
    notfalls leer. ``unsupported`` nennt die unbelegten Aussagen des
    letzten Prüfers, dahinter die an einer Freigabe offen gebliebenen aus
    ``earlier_claims``, deren Zitat noch im Ergebnis steht
    (``claim_sources.standing_claims``). ``claim_sources`` nennt zu jeder
    ihre Orte (``claim_sources.claim_sources``); Freigabe und
    Streichbefunde zeigen sie gleich.

    Vor allen anderen stehen die Funde zu bestätigtem Text
    (``protected_findings``). ``missing_confirmed`` nennt je bestätigtem
    Text aus ``pre_answers``, der nicht wörtlich im Anschreiben steht,
    Frage und Text; ohne Anschreiben ist die Liste leer.
    """
    daten = context.inputs
    letzte = [
        *item_entries(daten["protected_findings"]),
        *open_entries(
            daten["letter_alarms"], daten["blind_objections"],
            daten["kept_objections"], daten["blind_notes"],
            daten["decided_objections"],
        ),
    ]
    stehen, geaendert = _earlier(context, letzte)
    eintraege = [*letzte, *stehen]
    funde = open_findings(eintraege)
    restliste_schreiben(
        context.workdir,
        restliste(eintraege, daten["sent_to_correction"], geaendert),
    )
    aussagen, orte = _open_claims(context)
    return {
        "event": "done", "open_findings": funde,
        "unsupported": aussagen, "claim_sources": orte,
        "missing_confirmed": _missing_confirmed(context),
    }


def _missing_confirmed(context):
    """Bestätigte Texte, die nicht im Anschreiben stehen; ohne Bogen keine.

    Das Anschreiben liest nur, wer bestätigten Text hat.
    """
    daten = context.inputs
    if daten["bogen"] is None or not confirmed_texts(daten["pre_answers"]):
        return []
    return missing_confirmed(
        daten["pre_answers"], read_letter_text(context.workdir)
    )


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


def _open_claims(context):
    """Die offenen Aussagen und ihre Orte; den Brief liest nur, wer einen hat."""
    daten = context.inputs
    gemeldet, frueher = daten["unsupported"], daten["earlier_claims"]
    if not gemeldet and not frueher:
        return [], []
    texte = [] if daten["bogen"] is None else brief_texte(context.workdir)
    ergebnis = (
        daten["vorschlag"], daten["fassung"],
        dict(zip((ANSCHREIBEN, EMAIL), texte)),
    )
    offen = [*gemeldet, *standing_claims(
        frueher, gemeldet, daten["confirmed_claims"], *ergebnis,
    )]
    return offen, claim_sources(offen, *ergebnis)
