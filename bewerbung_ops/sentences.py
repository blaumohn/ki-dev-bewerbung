"""Einen Text in Sätze teilen; ohne Ein- und Ausgabe."""

import re

from .quotes import normalized

# Wörter, nach deren Punkt kein Satz endet (ohne Punkt, klein geschrieben).
_ABBREVIATIONS = frozenset({
    "bzw", "ca", "dr", "etc", "evtl", "ggf", "inkl", "max", "min", "nr",
    "prof", "sog", "usw", "vgl", "zb", "zzgl", "eg", "ie", "vs", "mr", "mrs",
    "ms", "st", "jr", "sr", "abs", "abt", "bspw", "hr", "fr", "tel", "co",
})
SENTENCE_ENDS = (".", "!", "?")
_NO_END = re.compile(r"(?:\w|\d{1,2})", re.UNICODE)


def sentences(text):
    """Die Sätze eines Texts, Leerraum vereinheitlicht, ohne leere.

    Ein Satz endet an einem Wort mit ``.``, ``!`` oder ``?`` am Ende, auf
    das Leerraum folgt. Ein Punkt nach einem einzelnen Buchstaben
    („z. B.“), nach einer Zahl mit ein oder zwei Ziffern („3. Platz“, aber
    nicht „seit 2019.“), in einem Wort mit Punkt im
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
