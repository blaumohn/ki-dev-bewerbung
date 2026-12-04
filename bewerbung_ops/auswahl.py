"""Lebenslauf-Auswahl prüfen und bauen; ohne KI.

Der Entwerfer nennt Verweise wie ``lebenslauf:stationen.1``. Wortlaut
und Werte kommen aus den Lebenslauf-Daten. Nur freie Plätze, also Werte
ganz in spitzen Klammern, füllt er mit eigenem Text.
"""

import re

_DATEI = "lebenslauf"
_FREIER_PLATZ = re.compile(r"\s*<[^<>]+>\s*")


def mit_verweisen(daten):
    """Daten zum Anzeigen: Jede Liste wird zu Verweis und Element."""
    return _mit_verweisen(daten, ())


def eindeutig_pruefen(daten):
    """``ValueError``, wenn ein Verweis zwei Stellen meinen kann.

    Das geht nur mit Schlüsseln, die selbst einen Punkt enthalten.
    """
    gesehen = set()
    for verweis, _ in _ziele(daten, ()):
        if verweis in gesehen:
            raise ValueError(
                f"{_DATEI}.yaml: Der Verweis {verweis} ist nicht "
                "eindeutig. Benenne den Schlüssel mit Punkt um."
            )
        gesehen.add(verweis)


def auswahl_befunde(daten, auswahl, frei):
    """Auswahl und freie Texte prüfen; leere Liste heißt in Ordnung."""
    return [
        *_verweis_befunde(daten, auswahl),
        *_frei_befunde(daten, auswahl, frei),
    ]


def bauen(daten, auswahl, frei):
    """Fassung der Daten bauen; setzt eine Auswahl ohne Befund voraus."""
    return _bauen(daten, (), auswahl, lambda verweis: frei[verweis])


def _verweis(weg):
    return f"{_DATEI}:{'.'.join(weg)}"


def _elemente(liste, weg):
    """Verweis jedes Elements mit seinem Weg und Wert."""
    ergebnis = {}
    for position, wert in enumerate(liste):
        element = (*weg, str(position))
        ergebnis[_verweis(element)] = (element, wert)
    return ergebnis


def _ist_freier_platz(wert):
    return isinstance(wert, str) and bool(_FREIER_PLATZ.fullmatch(wert))


def _mit_verweisen(wert, weg):
    if isinstance(wert, dict):
        return {k: _mit_verweisen(v, (*weg, k)) for k, v in wert.items()}
    # Eine leere Liste hat kein Element zu zeigen und bleibt Liste.
    if isinstance(wert, list) and wert:
        return {
            verweis: _mit_verweisen(element, teil)
            for verweis, (teil, element) in _elemente(wert, weg).items()
        }
    return wert


def _ziele(wert, weg):
    """Alle Listen und freien Plätze der Daten mit ihrem Verweis."""
    if isinstance(wert, dict):
        for schluessel, inhalt in wert.items():
            yield from _ziele(inhalt, (*weg, schluessel))
    elif isinstance(wert, list):
        yield _verweis(weg), wert
        for teil, inhalt in _elemente(wert, weg).values():
            yield from _ziele(inhalt, teil)
    elif _ist_freier_platz(wert):
        yield _verweis(weg), wert


def _bauen(wert, weg, auswahl, fuellen):
    if isinstance(wert, dict):
        return {
            k: _bauen(v, (*weg, k), auswahl, fuellen)
            for k, v in wert.items()
        }
    if isinstance(wert, list):
        elemente = _elemente(wert, weg)
        # Fremde und doppelte Verweise sind eigene Befunde.
        gewaehlt = dict.fromkeys(auswahl.get(_verweis(weg), elemente))
        return [
            _bauen(elemente[v][1], elemente[v][0], auswahl, fuellen)
            for v in gewaehlt
            if v in elemente
        ]
    if _ist_freier_platz(wert):
        return fuellen(_verweis(weg))
    return wert


def _verweis_befunde(daten, auswahl):
    listen = {
        verweis: wert
        for verweis, wert in _ziele(daten, ())
        if isinstance(wert, list)
    }
    ergebnis = []
    for name, verweise in auswahl.items():
        if name not in listen:
            ergebnis.append(
                f"Auswahl: {name} ist keine Liste der Lebenslauf-Daten."
            )
            continue
        erlaubt = {
            f"{name}.{position}" for position in range(len(listen[name]))
        }
        for verweis in dict.fromkeys(verweise):
            if verweis not in erlaubt:
                ergebnis.append(
                    f"Auswahl: {verweis} ist kein Element von {name}."
                )
            elif verweise.count(verweis) > 1:
                ergebnis.append(
                    f"Auswahl: {verweis} steht doppelt in {name}."
                )
    return ergebnis


def _frei_befunde(daten, auswahl, frei):
    plaetze = []
    _bauen(daten, (), auswahl, plaetze.append)
    ergebnis = [
        f"Freier Text: {verweis} ist nicht gefüllt."
        for verweis in plaetze
        if verweis not in frei
    ]
    for verweis, text in frei.items():
        if verweis not in plaetze:
            ergebnis.append(
                f"Freier Text: {verweis} ist kein freier Platz der "
                "gebauten Fassung."
            )
        elif mangel := _mangel(text):
            ergebnis.append(f"Freier Text: {verweis} {mangel}.")
    return ergebnis


def _mangel(text):
    if not text.strip():
        return "ist leer"
    if "{{" in text or "}}" in text:
        return "enthält doppelte geschweifte Klammern"
    if _ist_freier_platz(text):
        return "steht noch ganz in spitzen Klammern"
    return None
