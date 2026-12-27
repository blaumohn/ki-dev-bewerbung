"""Quelle einer unbelegten Aussage: Ort, Fundstelle und belegter Wert.

Eine Quelle für Freigabe und Befund: ``collect_findings`` bestimmt die
Orte vor der Freigabe (``claim_sources``), der Block der Freigabe und die
Streichbefunde von ``release`` geben sie mit ``source_text`` wieder.
``standing_claims`` hält an der Freigabe offen gebliebene Aussagen, solange
ihr Zitat im Ergebnis steht.
Ohne KI und ohne Dateizugriff; die Brieftexte liest der Aufrufer.
"""

import json

from .quotes import fassung_texts, normalized

BELEGE = "Belege"
ANSCHREIBEN = "Anschreiben"
EMAIL = "E-Mail"
LEBENSLAUF = "Lebenslauf"
NOT_FOUND = "Zitat nicht gefunden"


def claim_sources(claims, vorschlag, fassung, brief):
    """Je offener Aussage ihr Zitat und die Orte, an denen es steht.

    ``brief`` ordnet ``ANSCHREIBEN`` und ``EMAIL`` ihren Text zu; was
    fehlt, gibt es nicht. Leerraum zählt nicht.
    """
    return [
        {"quote": claim["quote"], "orte": _orte(
            claim["quote"], vorschlag["aussagen"], fassung, brief,
        )}
        for claim in claims
    ]


def standing_claims(earlier, current, confirmed, vorschlag, fassung, brief):
    """Die früheren offenen Aussagen, die weiter an die Freigabe gehören.

    Eine Aussage aus ``earlier`` bleibt, wenn ihr Zitat in Anschreiben,
    E-Mail oder Lebenslauf steht; die Belege allein reichen nicht. Sie
    entfällt, wenn der letzte Prüfer (``current``) dasselbe Zitat meldet,
    gleich mit welchem ``target``, oder der Mensch es bestätigt hat
    (``confirmed``). Leerraum zählt nicht.
    """
    answered = {normalized(claim["quote"]) for claim in current}
    answered |= {normalized(text) for text in confirmed}
    sources = claim_sources(earlier, vorschlag, fassung, brief)
    return [
        claim for claim, source in zip(earlier, sources, strict=True)
        if normalized(claim["quote"]) not in answered
        and any(ort["ort"] != BELEGE for ort in source["orte"])
    ]


def _orte(quote, aussagen, fassung, brief):
    """Die Orte in der Reihenfolge Belege, Anschreiben, E-Mail, Lebenslauf."""
    gesucht = normalized(quote)
    orte = [
        {"ort": BELEGE, "beleg": aussage["beleg"], "wert": aussage["wert"]}
        for aussage in aussagen if gesucht in normalized(aussage["text"])
    ]
    orte += [
        {"ort": name} for name in (ANSCHREIBEN, EMAIL)
        if name in brief and gesucht in normalized(brief[name])
    ]
    if any(gesucht in text for text in fassung_texts(fassung)):
        orte.append({"ort": LEBENSLAUF})
    return orte


def source_of(sources, quote):
    """Die Orte zu ``quote`` aus ``claim_sources``; fehlt es, ``KeyError``."""
    for source in sources:
        if source["quote"] == quote:
            return source["orte"]
    raise KeyError("Zur unbelegten Aussage fehlt die Quelle.")


def source_text(orte):
    """Die Quelle als eine Zeile, gleich in Freigabe und Befund.

    Ohne Ort steht dort ``NOT_FOUND``.
    """
    teile = [_ort_text(ort) for ort in orte] or [NOT_FOUND]
    return f"Quelle: {'; '.join(teile)}."


def _ort_text(ort):
    if ort["ort"] != BELEGE:
        return ort["ort"]
    return (
        f"{BELEGE}, Fundstelle {ort['beleg']}, belegter Wert "
        f"„{_wert_text(ort['wert'])}“"
    )


def _wert_text(wert):
    """Ein Text bleibt, sonst die JSON-Schreibweise (``null``, ``3``)."""
    return wert if isinstance(wert, str) else json.dumps(wert)
