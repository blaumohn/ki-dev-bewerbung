"""Bestätigter Text im Brief: Treffer, Schutz und Fehlende; ohne Ein-/Ausgabe.

Bestätigter Text sind die Einträge in ``pre_answers`` mit ``confirmed``:
eine bestätigte Fassung zu eigenem Text oder ein gewählter Vorschlag. Freie
Antworten ohne bestätigte Fassung sind Angaben, kein Wortlaut für den Brief.
Verglichen wird satzweise mit vereinheitlichtem Leerraum (``normalized``).
Einwände und Alarme zu bestätigtem Text gehen nicht in die Korrektur; eine
Ersetzung, die einen bestätigten Satz ändert oder entfernt, wird nicht
angewandt. Beides steht als Fund an der Freigabe (``protected_findings``).
"""

import re

from .quotes import normalized

CONFIRMED_KIND = "confirmed"
CONFIRMED_MARK = " (vom Bewerber bestätigt)"
CORRECTION = "korrektur"

# Wörter, nach deren Punkt kein Satz endet (ohne Punkt, klein geschrieben).
_ABBREVIATIONS = frozenset({
    "bzw", "ca", "dr", "etc", "evtl", "ggf", "inkl", "max", "min", "nr",
    "prof", "sog", "usw", "vgl", "zb", "zzgl", "eg", "ie", "vs", "mr", "mrs",
    "ms", "st", "jr", "sr", "abs", "abt", "bspw", "hr", "fr", "tel", "co",
})
_NO_END = re.compile(r"(?:\w|\d+)", re.UNICODE)


def confirmed_texts(pre_answers):
    """Die bestätigten Texte aus ``pre_answers``, Leerraum vereinheitlicht."""
    return [
        normalized(entry["answer"]) for entry in pre_answers
        if entry["confirmed"]
    ]


def sentences(text):
    """Die Sätze eines Texts, Leerraum vereinheitlicht, ohne leere.

    Ein Satz endet an einem Wort mit ``.``, ``!`` oder ``?`` am Ende, auf
    das Leerraum folgt. Ein Punkt nach einem einzelnen Buchstaben
    („z. B.“), nach einer Zahl („3. Platz“), in einem Wort mit Punkt im
    Wort („u.a.“, „i.d.R.“) oder nach einer bekannten Abkürzung („Dr.“,
    „bzw.“) beendet keinen Satz.
    """
    found, current = [], []
    for word in normalized(text).split(" "):
        if not word:
            continue
        current.append(word)
        if _ends_sentence(word):
            found.append(" ".join(current))
            current = []
    if current:
        found.append(" ".join(current))
    return found


def _ends_sentence(word):
    """Beendet ``word`` einen Satz?"""
    if word.endswith(("!", "?")):
        return True
    if not word.endswith("."):
        return False
    stem = word.rstrip(".").lstrip("(„\"'")
    # Ein Punkt im Wort („u.a.“, „i.d.R.“) macht es zur Abkürzung.
    if _NO_END.fullmatch(stem) or "." in stem:
        return False
    return stem.replace(".", "").lower() not in _ABBREVIATIONS


def hits_confirmed(quote, texts):
    """Trifft ``quote`` einen der bestätigten ``texts``?

    Ein Zitat trifft einen Text, wenn es in ihm steht oder einen seiner
    Sätze enthält. Ein leeres Zitat trifft nie.
    """
    needle = normalized(quote)
    return bool(needle) and any(
        needle in text or any(s in needle for s in sentences(text))
        for text in texts
    )


def protected_item(origin, text, quote):
    """Ein Fund zu bestätigtem Text, wie ``protected_findings`` ihn ablegt."""
    return {
        "kind": CONFIRMED_KIND, "origin": origin,
        "text": f"{text}{CONFIRMED_MARK}", "quotes": [quote],
    }


def with_protected(earlier, items):
    """Die neuen Funde hinter die früheren; ein gleicher kommt nicht doppelt."""
    return [*earlier, *(item for item in items if item not in earlier)]


def guard_replacements(plaetze, ersetzungen, texts):
    """``(erlaubt, gesperrt)``: Ersetzungen, die bestätigte Sätze lassen.

    Die Ersetzungen werden der Reihe nach angewandt. Eine, nach der ein
    bestätigter Satz, der vorher in einem Platz stand, in keinem mehr
    steht, ist gesperrt und wird übersprungen; ihr Fund nennt die
    verlorenen Sätze. Jedes ``alt`` steht genau einmal in den Plätzen;
    das prüft ``corrections.ersetzen`` vorher.
    """
    protected = [s for text in texts for s in sentences(text)]
    allowed, blocked, current = [], [], dict(plaetze)
    for number, ersetzung in enumerate(ersetzungen, 1):
        candidate = _replaced(current, ersetzung)
        lost = [
            s for s in protected
            if _contains(current, s) and not _contains(candidate, s)
        ]
        if lost:
            blocked.append(_blocked_item(number, ersetzung, lost))
        else:
            allowed.append(ersetzung)
            current = candidate
    return allowed, blocked


def missing_confirmed(pre_answers, letter):
    """Je bestätigtem Text, der nicht wörtlich im Brief steht, Frage und Text."""
    text = normalized(letter)
    return [
        {"question": entry["question"], "text": entry["answer"]}
        for entry in pre_answers
        if entry["confirmed"] and normalized(entry["answer"]) not in text
    ]


def _replaced(plaetze, ersetzung):
    alt, neu = ersetzung["alt"], ersetzung["neu"]
    return {
        name: text.replace(alt, neu, 1) if alt in text else text
        for name, text in plaetze.items()
    }


def _contains(plaetze, sentence):
    return any(sentence in normalized(text) for text in plaetze.values())


def _blocked_item(number, ersetzung, lost):
    text = (
        f"Ersetzung {number} ist nicht angewandt: Sie ändert oder entfernt "
        f"einen bestätigten Satz. alt: {normalized(ersetzung['alt'])} "
        f"neu: {normalized(ersetzung['neu']) or '(leer)'}"
    )
    return {
        "kind": CONFIRMED_KIND, "origin": CORRECTION,
        "text": f"{text}{CONFIRMED_MARK}", "quotes": lost,
    }
