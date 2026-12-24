"""Lebenslauf-Auswahl prüfen und bauen; ohne KI.

Die Lebenslauf-Daten sind eine oder mehrere Fassungen, je Datei eine.
Die Auswahl wählt eine Grundlage und nennt Verweise wie
``web:stationen.1``; der Vorsatz ist der Dateiname ohne Endung. Wortlaut
und Werte kommen aus den Daten. Nur freie Plätze, also Werte ganz in
spitzen Klammern, füllt er mit eigenem Text. Änderungen mit Beleg
(``resume_changes``) ersetzen einzelne Texte oder ergänzen einen Eintrag.

Die Fassung hat genau eine Sprache: Von einer Sprachkarte kommt der Text
der Sprache der Bewerbung hinein, sonst der unter ``default``, sonst eine
geprüfte Übersetzung.

Ein Element darf nur in eine Liste am gleichen Weg: Der Weg ohne Vorsatz
ist gleich, und an jeder Position haben die beiden umgebenden Elemente
dieselben Einzelwerte (Text, Zahl, Ja/Nein, leer; ohne freie Plätze).
"""

import re

from .lang_map import is_lang_map, lookup
from .verweise import aufloesen, verweis_text

_FREIER_PLATZ = re.compile(r"\s*<[^<>]+>\s*")


def eindeutig_pruefen(daten, datei, dateiname):
    """``ValueError``, wenn ein Verweis zwei Stellen meinen kann.

    Das geht nur mit Schlüsseln, die selbst einen Punkt enthalten.
    """
    gesehen = set()
    for weg, _ in _ziele(daten, ()):
        verweis = verweis_text(datei, weg)
        if verweis in gesehen:
            raise ValueError(
                f"{dateiname}: Der Verweis {verweis} ist nicht "
                "eindeutig. Benenne den Schlüssel mit Punkt um."
            )
        gesehen.add(verweis)


def auswahl_befunde(dateien, basis, auswahl, frei, sprache):
    """Grundlage, Auswahl und freie Texte prüfen; leer heißt in Ordnung."""
    if basis not in dateien:
        bekannt = ", ".join(dateien)
        befund = (
            f"Grundlage: {basis} ist keine Datei der Lebenslauf-Daten "
            f"(bekannt: {bekannt})."
        )
        return [befund]
    gueltig, ergebnis, verworfen = _auswahl_pruefen(dateien, auswahl)
    bau = _Bau(dateien, gueltig, lambda _: "", sprache)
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
        verweis_text(datei, (*weg, *teil))
        for datei, weg, wert in verworfen
        for teil, inhalt in _ziele(wert, ())
        if _ist_freier_platz(inhalt)
    }
    return [*ergebnis, *_frei_befunde(bau.plaetze, frei, ausgenommen)]


def bauen(dateien, basis, auswahl, frei, sprache):
    """Fassung bauen; setzt eine Auswahl ohne Befund voraus."""
    return bauen_mit_werten(dateien, basis, auswahl, frei, sprache)[0]


def bauen_mit_werten(
    dateien, basis, auswahl, frei, sprache, changes=None, uebersetzt=None
):
    """Fassung und je Einzelwert der Fassung sein Verweis in der Quelle.

    Der Wert eines freien Platzes ist sein Text aus ``frei``. Von einer
    Sprachkarte der Fassung gilt jeder Schlüssel als Wert: Ein Beleg darf
    auf jede Sprache zeigen. Einer Karte ohne Text in ``sprache`` gibt
    ``uebersetzt`` (Verweis der Karte: Text) wie einem freien Platz ihren
    Text. ``changes`` sind geprüfte Änderungen
    (``resume_changes.Changes``). Setzt eine Auswahl ohne Befund voraus;
    fehlt ein Text in ``sprache`` auch dort, ``ValueError`` mit allen
    Verweisen.
    """
    gueltig, _, _ = _auswahl_pruefen(dateien, auswahl)
    bau = _Bau(
        dateien, gueltig, lambda verweis: frei[verweis], sprache, changes,
        uebersetzt or {},
    )
    fassung = bau.wert(basis, dateien[basis], ())
    if bau.unuebersetzt:
        raise ValueError(
            f"Lebenslauf: Kein Text in der Sprache {sprache} und kein "
            f"default bei {', '.join(bau.unuebersetzt)}, auch keine "
            "Übersetzung."
        )
    return fassung, bau.werte


def karten_ohne_sprache(dateien, basis, auswahl, sprache):
    """Sprachkarten der Fassung ohne Text in ``sprache`` und ohne default.

    Verweis der Karte: Karte, in der Reihenfolge der Fassung. Setzt eine
    Auswahl ohne Befund voraus.
    """
    gueltig, _, _ = _auswahl_pruefen(dateien, auswahl)
    bau = _Bau(dateien, gueltig, lambda _: "", sprache)
    bau.wert(basis, dateien[basis], ())
    return bau.unuebersetzt


def fassung_ziele(dateien, basis, auswahl, sprache):
    """(Texte je Verweis, Verweise der Listen) der Fassung ohne Änderungen.

    Setzt eine Auswahl ohne Befund voraus. Freie Plätze fehlen in den
    Texten; von einer Sprachkarte zählt nur der Text der Fassung.
    """
    gueltig, _, _ = _auswahl_pruefen(dateien, auswahl)
    bau = _Bau(dateien, gueltig, lambda _: "", sprache)
    bau.wert(basis, dateien[basis], ())
    frei = set(bau.plaetze)
    return {k: v for k, v in bau.texte.items() if k not in frei}, bau.listen


class _Bau:
    """Baut eine Fassung und merkt sich erreichte Listen und Plätze."""

    def __init__(
        self, dateien, auswahl, fuellen, sprache, changes=None, uebersetzt=None
    ):
        self.dateien = dateien
        self.uebersetzt = uebersetzt or {}
        self.auswahl = auswahl
        self.fuellen = fuellen
        self.sprache = sprache
        self.changes = changes
        self.listen = set()
        self.plaetze = []
        self.werte = {}
        self.texte = {}
        self.unuebersetzt = {}

    def wert(self, datei, wert, weg):
        """``weg`` ist der Weg in der Quelldatei ``datei``."""
        if is_lang_map(wert):
            return self._sprachkarte(datei, wert, weg)
        if isinstance(wert, dict):
            return {
                k: self.wert(datei, v, (*weg, k)) for k, v in wert.items()
            }
        if isinstance(wert, list):
            name = verweis_text(datei, weg)
            self.listen.add(name)
            elemente = self.auswahl.get(name)
            if elemente is None:
                elemente = [
                    (datei, (*weg, i), w) for i, w in enumerate(wert)
                ]
            fertig = [self.wert(d, w, wg) for d, wg, w in elemente]
            if self.changes is not None:
                self.changes.insert(name, fertig)
            return fertig
        verweis = verweis_text(datei, weg)
        if _ist_freier_platz(wert):
            self.plaetze.append(verweis)
            wert = self.fuellen(verweis)
        elif self.changes is not None:
            wert = self.changes.text(verweis, wert)
        self.werte[verweis] = self.texte[verweis] = wert
        return wert

    def _sprachkarte(self, datei, karte, weg):
        """Der Text der Sprache; jeder andere Schlüssel bleibt Beleg."""
        treffer = lookup(karte, self.sprache)
        gewaehlt = None if treffer is None else treffer[0]
        for schluessel, text in karte.items():
            if schluessel != gewaehlt and not _ist_freier_platz(text):
                self.werte[verweis_text(datei, (*weg, schluessel))] = text
        verweis = verweis_text(datei, weg)
        if treffer is None and verweis in self.uebersetzt:
            text = self.uebersetzt[verweis]
            self.werte[verweis] = self.texte[verweis] = text
            return text
        if treffer is None:
            self.unuebersetzt[verweis] = karte
            return ""
        return self.wert(datei, treffer[1], (*weg, gewaehlt))


def _auswahl_pruefen(dateien, auswahl):
    """Gültige Elemente je Liste, Befunde und verworfene Doppel."""
    gueltig, ergebnis, verworfen = {}, [], []
    for name, verweise in auswahl.items():
        liste = aufloesen(dateien, name)
        if liste is None or not isinstance(liste[2], list):
            ergebnis.append(
                f"Auswahl: {name} ist keine Liste der Lebenslauf-Daten."
            )
            continue
        elemente, befunde, doppelte = _liste_pruefen(
            dateien, name, liste, verweise
        )
        gueltig[name] = elemente
        ergebnis += befunde
        verworfen += doppelte
    return gueltig, ergebnis, verworfen


def _liste_pruefen(dateien, name, liste, verweise):
    """Gültige Elemente einer Liste, Befunde und verworfene Doppel."""
    elemente, befunde, verworfen, gesehen = [], [], [], {}
    for verweis in dict.fromkeys(verweise):
        befund, element = _element_pruefen(dateien, liste, verweis)
        wertdoppel = False
        if befund is None:
            befund, wertdoppel = _doppel_pruefen(
                name, verweis, verweise.count(verweis), element, gesehen
            )
        if wertdoppel:
            verworfen.append(element)
        if befund is None:
            elemente.append(element)
        else:
            befunde.append(f"Auswahl: {befund}.")
    return elemente, befunde, verworfen


def _doppel_pruefen(name, verweis, anzahl, element, gesehen):
    """(Befund oder ``None``, ob ein Wertdoppel) zu einem gültigen Element.

    Wörtliche Wiederholung verwirft das Element ganz. Ein Wertdoppel hat
    denselben Wert wie ein früheres Element; das erste Vorkommen gewinnt.
    ``gesehen`` ordnet Werte dem Verweis ihres ersten Vorkommens zu.
    """
    if anzahl > 1:
        return f"{verweis} steht doppelt in {name}", False
    schluessel = _kennung(*element)
    if schluessel in gesehen:
        return (
            f"{verweis} ist doppelt: Es hat denselben Wert "
            f"wie {gesehen[schluessel]} in {name}"
        ), True
    gesehen[schluessel] = verweis
    return None, False


def _element_pruefen(dateien, liste, verweis):
    """Befund oder ``None`` und das Element als (Datei, Weg, Wert)."""
    name = verweis_text(liste[0], liste[1])
    element = aufloesen(dateien, verweis)
    if element is None or not _ist_position(element[1]):
        return f"{verweis} ist kein Element von {name}", None
    datei, weg = element[0], element[1][:-1]
    if _gestalt(weg) != _gestalt(liste[1]):
        return f"{verweis} liegt nicht am Weg von {name}", None
    if _anderes_element(dateien, (datei, weg), liste[:2]):
        return (
            f"{verweis} stammt aus einem anderen Element als {name}; "
            "die Einzelwerte der Elemente darum sind verschieden"
        ), None
    return None, element


def _ist_position(weg):
    """Ob ein Weg mit einer Listenposition endet."""
    return bool(weg) and isinstance(weg[-1], int)


def _anderes_element(dateien, ziel, liste):
    """Ob ein Element auf dem Weg ``ziel`` einem anderen als dem auf dem
    Weg ``liste`` entstammt; beide haben dieselbe Gestalt."""
    for stelle, teil in enumerate(ziel[1]):
        if not isinstance(teil, int):
            continue
        hier = _kennung_bis(dateien, ziel, stelle)
        dort = _kennung_bis(dateien, liste, stelle)
        if hier != dort:
            return True
    return False


def _kennung_bis(dateien, ziel, stelle):
    datei, weg = ziel
    teilweg = weg[: stelle + 1]
    return _kennung(datei, teilweg, _wert(dateien[datei], teilweg))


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


def _ist_freier_platz(wert):
    return isinstance(wert, str) and bool(_FREIER_PLATZ.fullmatch(wert))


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
        elif mangel := text_mangel(text):
            ergebnis.append(f"Freier Text: {verweis} {mangel}.")
    return ergebnis


def text_mangel(text):
    """Was an einem freien Text nicht geht, sonst ``None``."""
    if not text.strip():
        return "ist leer"
    if "{{" in text or "}}" in text:
        return "enthält doppelte geschweifte Klammern"
    if _ist_freier_platz(text):
        return "steht noch ganz in spitzen Klammern"
    return None
