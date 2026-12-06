"""Lebenslauf-Auswahl prüfen und bauen; ohne KI.

Die Lebenslauf-Daten sind eine oder mehrere Fassungen, je Datei eine.
Die Auswahl wählt eine Grundlage und nennt Verweise wie
``web:stationen.1``; der Vorsatz ist der Dateiname ohne Endung. Wortlaut
und Werte kommen aus den Daten. Nur freie Plätze, also Werte ganz in
spitzen Klammern, füllt er mit eigenem Text.

Ein Element darf nur in eine Liste am gleichen Weg: Der Weg ohne Vorsatz
ist gleich, und an jeder Position haben die beiden umgebenden Elemente
dieselben Einzelwerte (Text, Zahl, Ja/Nein, leer; ohne freie Plätze).
"""

import re

_FREIER_PLATZ = re.compile(r"\s*<[^<>]+>\s*")


def mit_verweisen(daten, datei):
    """Daten zum Anzeigen: Jede Liste wird zu Verweis und Element."""
    return _mit_verweisen(daten, datei, ())


def eindeutig_pruefen(daten, datei, dateiname):
    """``ValueError``, wenn ein Verweis zwei Stellen meinen kann.

    Das geht nur mit Schlüsseln, die selbst einen Punkt enthalten.
    """
    gesehen = set()
    for weg, _ in _ziele(daten, ()):
        verweis = _verweis(datei, weg)
        if verweis in gesehen:
            raise ValueError(
                f"{dateiname}: Der Verweis {verweis} ist nicht "
                "eindeutig. Benenne den Schlüssel mit Punkt um."
            )
        gesehen.add(verweis)


def auswahl_befunde(dateien, basis, auswahl, frei):
    """Grundlage, Auswahl und freie Texte prüfen; leer heißt in Ordnung."""
    if basis not in dateien:
        bekannt = ", ".join(dateien)
        befund = (
            f"Grundlage: {basis} ist keine Datei der Lebenslauf-Daten "
            f"(bekannt: {bekannt})."
        )
        return [befund]
    gueltig, ergebnis, verworfen = _auswahl_pruefen(dateien, auswahl)
    bau = _Bau(dateien, gueltig, lambda _: "")
    bau.wert(basis, dateien[basis], ())
    for name in auswahl:
        if name in gueltig and name not in bau.listen:
            ergebnis.append(
                f"Auswahl: {name} ist keine Liste der gebauten Fassung, "
                f"also weder der Grundlage {basis} außerhalb von Elementen "
                "noch eines gewählten Elements."
            )
    # Nach einem verworfenen doppelten Element kein Folgebefund zu den
    # freien Plätzen darin.
    ausgenommen = {
        _verweis(datei, (*weg, *teil))
        for datei, weg, wert in verworfen
        for teil, inhalt in _ziele(wert, ())
        if _ist_freier_platz(inhalt)
    }
    return [*ergebnis, *_frei_befunde(bau.plaetze, frei, ausgenommen)]


def bauen(dateien, basis, auswahl, frei):
    """Fassung bauen; setzt eine Auswahl ohne Befund voraus."""
    return bauen_mit_werten(dateien, basis, auswahl, frei)[0]


def bauen_mit_werten(dateien, basis, auswahl, frei):
    """Fassung und je Einzelwert der Fassung sein Verweis in der Quelle.

    Der Wert eines freien Platzes ist sein Text aus ``frei``. Setzt eine
    Auswahl ohne Befund voraus.
    """
    gueltig, _, _ = _auswahl_pruefen(dateien, auswahl)
    bau = _Bau(dateien, gueltig, lambda verweis: frei[verweis])
    return bau.wert(basis, dateien[basis], ()), bau.werte


class _Bau:
    """Baut eine Fassung und merkt sich erreichte Listen und Plätze."""

    def __init__(self, dateien, auswahl, fuellen):
        self.dateien = dateien
        self.auswahl = auswahl
        self.fuellen = fuellen
        self.listen = set()
        self.plaetze = []
        self.werte = {}

    def wert(self, datei, wert, weg):
        """``weg`` ist der Weg in der Quelldatei ``datei``."""
        if isinstance(wert, dict):
            return {
                k: self.wert(datei, v, (*weg, k)) for k, v in wert.items()
            }
        if isinstance(wert, list):
            name = _verweis(datei, weg)
            self.listen.add(name)
            elemente = self.auswahl.get(name)
            if elemente is None:
                elemente = [
                    (datei, (*weg, i), w) for i, w in enumerate(wert)
                ]
            return [self.wert(d, w, wg) for d, wg, w in elemente]
        if _ist_freier_platz(wert):
            verweis = _verweis(datei, weg)
            self.plaetze.append(verweis)
            wert = self.fuellen(verweis)
        self.werte[_verweis(datei, weg)] = wert
        return wert


def _auswahl_pruefen(dateien, auswahl):
    """Gültige Elemente je Liste, Befunde und verworfene Doppel."""
    gueltig, ergebnis, verworfen = {}, [], []
    for name, verweise in auswahl.items():
        liste = _aufloesen(dateien, name)
        if liste is None or not isinstance(liste[2], list):
            ergebnis.append(
                f"Auswahl: {name} ist keine Liste der Lebenslauf-Daten."
            )
            continue
        elemente, gesehen = [], {}
        for verweis in dict.fromkeys(verweise):
            befund, element = _element_pruefen(dateien, liste, verweis)
            if befund is None and verweise.count(verweis) > 1:
                befund = f"{verweis} steht doppelt in {name}"
            if befund is None:
                schluessel = _kennung(*element)
                if schluessel in gesehen:
                    befund = (
                        f"{verweis} ist doppelt: Es hat denselben Wert "
                        f"wie {gesehen[schluessel]} in {name}"
                    )
                    verworfen.append(element)
                gesehen.setdefault(schluessel, verweis)
            if befund is None:
                elemente.append(element)
            else:
                ergebnis.append(f"Auswahl: {befund}.")
        gueltig[name] = elemente
    return gueltig, ergebnis, verworfen


def _element_pruefen(dateien, liste, verweis):
    """Befund oder ``None`` und das Element als (Datei, Weg, Wert)."""
    name = _verweis(liste[0], liste[1])
    element = _aufloesen(dateien, verweis)
    if element is None or not element[1] or not isinstance(
        element[1][-1], int
    ):
        return f"{verweis} ist kein Element von {name}", None
    datei, weg = element[0], element[1][:-1]
    if _gestalt(weg) != _gestalt(liste[1]):
        return f"{verweis} liegt nicht am Weg von {name}", None
    for stelle, teil in enumerate(weg):
        hier, dort = weg[: stelle + 1], liste[1][: stelle + 1]
        if isinstance(teil, int) and _kennung(
            datei, hier, _wert(dateien[datei], hier)
        ) != _kennung(liste[0], dort, _wert(dateien[liste[0]], dort)):
            return (
                f"{verweis} stammt aus einem anderen Element als {name}; "
                "die Einzelwerte der Elemente darum sind verschieden"
            ), None
    return None, element


def _aufloesen(dateien, verweis):
    """(Datei, Weg, Wert) zum Verweis oder ``None``.

    Im Weg sind Listenpositionen Zahlen; ein Verweis nennt sie ohne
    führende Null.
    """
    datei, doppelpunkt, pfad = verweis.partition(":")
    if not doppelpunkt or datei not in dateien:
        return None
    wert, weg = dateien[datei], []
    for teil in pfad.split(".") if pfad else ():
        if isinstance(wert, dict) and teil in wert:
            wert = wert[teil]
            weg.append(teil)
        elif (
            isinstance(wert, list)
            and teil.isdecimal()
            and teil == str(int(teil))
            and int(teil) < len(wert)
        ):
            wert = wert[int(teil)]
            weg.append(int(teil))
        else:
            return None
    return datei, tuple(weg), wert


def _wert(daten, weg):
    for teil in weg:
        daten = daten[teil]
    return daten


def _gestalt(weg):
    """Weg ohne Listenpositionen."""
    return tuple(None if isinstance(t, int) else t for t in weg)


def _kennung(datei, weg, wert):
    """Was ein Element gleich einem anderen macht.

    Das sind seine Einzelwerte. Ein Element ohne Einzelwerte gleicht nur
    sich selbst, also dem Element mit demselben Verweis.
    """
    return _einzelwerte(wert) or ("verweis", datei, weg)


def _einzelwerte(wert):
    """Was zwei Elemente gleich macht: ihre Einzelwerte, typgenau.

    Für ein Element, das selbst ein Einzelwert ist, ist es der Wert.
    Freie Plätze zählen nicht.
    """
    if isinstance(wert, dict):
        teile = wert.items()
    elif isinstance(wert, list):
        teile = enumerate(wert)
    else:
        return _typgenau(wert)
    return frozenset(
        (k, _typgenau(v))
        for k, v in teile
        if not isinstance(v, (dict, list)) and not _ist_freier_platz(v)
    )


def _typgenau(wert):
    # Sonst gälte True als gleich 1.
    return type(wert).__name__, wert


def _verweis(datei, weg):
    return f"{datei}:{'.'.join(map(str, weg))}"


def _ist_freier_platz(wert):
    return isinstance(wert, str) and bool(_FREIER_PLATZ.fullmatch(wert))


def _mit_verweisen(wert, datei, weg):
    if isinstance(wert, dict):
        return {
            k: _mit_verweisen(v, datei, (*weg, k)) for k, v in wert.items()
        }
    # Eine leere Liste hat kein Element zu zeigen und bleibt Liste.
    if isinstance(wert, list) and wert:
        return {
            _verweis(datei, (*weg, i)): _mit_verweisen(v, datei, (*weg, i))
            for i, v in enumerate(wert)
        }
    return wert


def _ziele(wert, weg):
    """Alle Listen, Elemente und freien Plätze mit ihrem Weg."""
    if isinstance(wert, dict):
        for schluessel, inhalt in wert.items():
            yield from _ziele(inhalt, (*weg, schluessel))
    elif isinstance(wert, list):
        yield weg, wert
        for position, inhalt in enumerate(wert):
            yield from _ziele(inhalt, (*weg, position))
    elif _ist_freier_platz(wert):
        yield weg, wert


def _frei_befunde(plaetze, frei, ausgenommen):
    ergebnis = [
        f"Freier Text: {verweis} ist nicht gefüllt."
        for verweis in plaetze
        if verweis not in frei
    ]
    for verweis, text in frei.items():
        if verweis in ausgenommen and verweis not in plaetze:
            continue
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
