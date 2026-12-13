"""Floskeln in gefüllten Plätzen finden; reine Funktionen, ohne KI.

Die Liste einer Sprache steht in ``anschreiben/<sprache>/floskeln.txt``;
``reading`` liest sie, die Brief-Ablage ruft den Vergleich.
"""

import re


def parse_phrases(text):
    """Die Floskeln einer ``floskeln.txt``: eine je Zeile.

    Leerraum am Rand fällt weg. Leere Zeilen und Zeilen mit ``#`` am
    Anfang zählen nicht; eine Floskel steht höchstens einmal in der
    Liste, auch wenn sie sich nur in Schreibweise oder Leerraum
    unterscheidet.
    """
    gesehen, ergebnis = set(), []
    for zeile in text.splitlines():
        phrase = zeile.strip()
        if not phrase or phrase.startswith("#"):
            continue
        schluessel = _normalize(phrase)
        if schluessel not in gesehen:
            gesehen.add(schluessel)
            ergebnis.append(phrase)
    return ergebnis


def phrase_findings(places, phrases):
    """Ein Befund je Platz und Floskel, die im Platz vorkommt.

    ``places`` sind die gefüllten Plätze (Name und Text), ``phrases``
    die Floskeln der Sprache des Bogens. Ein Treffer ignoriert Groß- und
    Kleinschreibung und Leerraum und gilt auch als Teil eines längeren
    Textes, aber nur an Wortgrenzen: „bewerbe“ steckt nicht in „bewerben“.
    """
    suchen = [(phrase, _muster(phrase)) for phrase in phrases]
    befunde = []
    for platz, text in places.items():
        normal = _normalize(text)
        befunde += [
            f"Anschreiben: Platz {platz} enthält die Floskel „{phrase}“. "
            "Ersetze den Satz durch eine konkrete Aussage oder streiche ihn."
            for phrase, muster in suchen
            if muster.search(normal)
        ]
    return befunde


def _normalize(text):
    return " ".join(text.casefold().split())


def _muster(phrase):
    return re.compile(rf"(?<!\w){re.escape(_normalize(phrase))}(?!\w)")
