"""Abgelehntes in der früheren Bewerbung bei ``revise``; ohne KI.

Eine abgelehnte Antwort auf eine Vorabfrage gilt nicht mehr. Brief, E-Mail,
Vorschlag und Lebenslauf bleiben, wie sie waren; steht dort ein abgelehnter
Wortlaut, nennt ihn ``rejected_claims`` den Rollen als nicht zu übernehmen.
"""

from .rejected import Wording
from .text_values import text_values

# Feld von previous.json → sein Name für den Menschen.
_PLACES = {
    "plaetze": "Brief", "email": "E-Mail", "vorschlag": "Vorschlag",
    "lebenslauf": "Lebenslauf",
}


def mark_rejected(previous, own_answers, answers, rejected):
    """``previous`` für den neuen Lauf, Fundorte und entfallene Antworten.

    ``own_answers`` sind die unter der Nummer der früheren Bewerbung
    abgelegten Antworten, ``answers`` alle. Ein Fundort ist Kennung und Ort,
    eine entfallene Antwort Kennung und Frage.
    """
    marked, dropped = dict(previous), []
    if "pre_answers" in previous:
        marked["pre_answers"], reworded, dropped = _without_rejected(
            previous["pre_answers"], own_answers, answers, rejected,
        )
        rejected = rejected.with_former(reworded)
    places, texts = [], []
    for name, label in _PLACES.items():
        found = rejected.wordings_in(text_values(previous[name]))
        places += dict.fromkeys((w.claim_id, label) for w in found)
        texts += [w.text for w in found]
    if texts:
        marked["rejected_claims"] = list(dict.fromkeys(texts))
    return marked, places, dropped


def _without_rejected(pre_answers, own_answers, answers, rejected):
    """Die Antworten, die Wortlaute der entfallenen und deren Fragen.

    Eine entfallene Antwort ist danach ``None``, ihr Eintrag bleibt ohne
    frühere Wortlaute.
    """
    kept, wordings, dropped = [], [], []
    for entry in pre_answers:
        claim_ids = _rejected_claims(entry, own_answers, answers, rejected)
        if claim_ids:
            wordings += [Wording(i, entry["answer"]) for i in claim_ids]
            dropped += [(i, entry["question"]) for i in claim_ids]
            entry = {**entry, "answer": None, "confirmed": False}
            entry.pop("former_wordings", None)
        kept.append(entry)
    return kept, wordings, dropped


def _rejected_claims(entry, own_answers, answers, rejected):
    """Die abgelehnten Aussagen, denen die Antwort folgt.

    Hat eine Korrektur die Antwort umformuliert, steht der Wortlaut ihrer
    Aussage nur noch unter ``antworten/``, zu derselben Art und Frage. Nach
    einem ``revise`` liegt er dort unter einer älteren Nummer; dann zählen
    alle Dateien. Welche die richtige ist, steht nirgends: Die Antwort
    entfällt nur, wenn jeder Treffer abgelehnt ist.
    """
    if entry["answer"] is None:
        return []
    direct = rejected.claims_of(entry["answer"])
    if direct:
        return direct
    stored = _claim_texts(entry, own_answers) or _claim_texts(entry, answers)
    found = [rejected.claims_of(text) for text in stored]
    if not all(found):
        return []
    return list(dict.fromkeys(i for claim_ids in found for i in claim_ids))


def _claim_texts(entry, answers):
    """Der Text der Aussage je Antwort auf dieselbe Frage."""
    return [
        stored.get("wording", stored["answer"]) for stored in answers
        if (stored["kind"], stored["question"]) == (entry["kind"], entry["question"])
    ]
