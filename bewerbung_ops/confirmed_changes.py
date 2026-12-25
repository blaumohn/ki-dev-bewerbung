"""Änderungen der Korrektur für Prüfer und Freigabe; ohne Ein- und Ausgabe.

``letter_changes`` nennt jede Änderung der Korrektur einzeln. Prüfer und
Mensch vergleichen aber den ersten Wortlaut mit dem letzten: Ergänzt eine
zweite Korrektur, was die erste wegließ, fehlt nichts mehr.
Für den Prüfer zählt je geschütztem Satz (bestätigt oder aus einem Hinweis)
``sentences`` der Änderung (``net_changes``): Ein ungeschützter Nachbarsatz
derselben Ersetzung darf sich später ändern. Die Freigabe nennt jede
angewandte Änderung (``merged_changes``).
"""

from .quotes import normalized
from .sentences import sentences


def net_changes(changes, plaetze):
    """Je geändertem geschütztem Satz ``old`` und ``new``, wie er jetzt gilt.

    Änderungen nacheinander an demselben Satz werden eine. Es entfällt,
    was wieder den alten Wortlaut hat oder nicht mehr im Brief steht, etwa
    nach einem neuen Entwurf; bestätigte Texte, die dann fehlen, nennt die
    Freigabe. Zwischen die Sätze eines neuen Wortlauts darf ein anderer
    treten.
    """
    found = []
    for pair in (pair for change in changes for pair in change["sentences"]):
        latest, apart = (pair["old"].split(), pair["new"].split()), []
        for earlier in found:
            joined = _joined(earlier, latest)
            if joined is None:
                apart.append(earlier)
            else:
                latest = joined
        found = [*apart, latest]
    texts = [normalized(text) for text in plaetze.values()]
    return [
        {"old": " ".join(old), "new": " ".join(new)} for old, new in found
        if old != new and _stands(" ".join(new), texts)
    ]


def merged_changes(changes):
    """Jede Änderung aus ``letter_changes``, mehrere an einem Satz als eine.

    Sie nennt den ersten alten und den letzten neuen Wortlaut und die Befunde
    aller Runden. Steht am Ende wieder der alte, entfällt sie.
    """
    found = []
    for latest in changes:
        apart = []
        for earlier in found:
            joined = _merged(earlier, latest)
            if joined is None:
                apart.append(earlier)
            else:
                latest = joined
        found = [*apart, latest]
    return [change for change in found if change["old"] != change["new"]]


def _merged(first, second):
    """Beide Änderungen als eine, sonst ``None``."""
    pairs = [
        (change["old"].split(), change["new"].split())
        for change in (first, second)
    ]
    joined = _joined(*pairs) or _restored(*pairs)
    if joined is None:
        return None
    old, new = joined
    return {
        "old": " ".join(old), "new": " ".join(new),
        "confirmed": first["confirmed"] or second["confirmed"],
        "from_hint": first["from_hint"] or second["from_hint"],
        "findings": list(dict.fromkeys(
            [*first["findings"], *second["findings"]]
        )),
    }


def _restored(first, second):
    """``second`` ohne den Text, den ``first`` strich und sie wieder einsetzt."""
    (gone, first_new), (old, new) = first, second
    if first_new or _position(gone, old) is not None:
        return None
    start = _position(gone, new)
    if start is None:
        return None
    return old, [*new[:start], *new[start + len(gone):]]


def _position(words, others):
    """Wo ``words`` am Stück in ``others`` steht, sonst ``None``."""
    return next((
        start for start in range(len(others) - len(words) + 1)
        if others[start:start + len(words)] == words
    ), None)


def _stands(wording, texts):
    """Steht jeder Satz von ``wording`` in einem der ``texts``?"""
    return all(
        any(sentence in text for text in texts)
        for sentence in sentences(wording)
    )


def _joined(first, second):
    """``first`` und danach ``second`` als eine Änderung, sonst ``None``.

    Beide sind ``(alt, neu)`` als Wortlisten. Sie gehören zusammen, wenn
    sich ``neu`` der ersten und ``alt`` der zweiten überdecken; es gilt die
    längste Überdeckung.
    """
    (first_old, first_new), (second_old, second_new) = first, second
    size, start = max((
        (_overlap(first_new, second_old, start), start)
        for start in range(1 - len(second_old), len(first_new))
    ), default=(0, 0))
    if not size:
        return None
    # Was nur die zweite nennt, war vorher schon so; was nur die erste
    # nennt, bleibt stehen.
    before = second_old[:max(-start, 0)]
    after = second_old[len(first_new) - start:]
    end = start + len(second_old)
    return (
        [*before, *first_old, *after],
        [*first_new[:max(start, 0)], *second_new, *first_new[end:]],
    )


def _overlap(words, others, start):
    """So viele Wörter teilen sich beide, wenn ``others`` bei ``start`` beginnt."""
    left = words[max(start, 0):start + len(others)]
    right = others[max(-start, 0):len(words) - start]
    return len(left) if left == right else 0
