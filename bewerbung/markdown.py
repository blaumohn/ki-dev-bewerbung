"""Lebenslauf-YAML als Markdown; allgemein über den Aufbau, ohne Schema.

Schlüssel der obersten Ebene werden Überschriften, tiefere Zuordnungen
Unterüberschriften oder Zeilen ``Schlüssel: Wert``, Listen Punkte.
Ja/Nein-Felder fallen weg. Eine Zuordnung nur aus ``default`` und
Sprachkürzeln (de, en, de-at) ist ein mehrsprachiger Wert: es gilt die
Sprache, sonst ``default``, sonst der einzige Wert.
"""

import re

import yaml

SPRACHKUERZEL = re.compile(r"[a-z]{2}(-[a-z]{2})?")
VORGABE = "default"
# Zeichen, die Markdown sonst als Auszeichnung oder HTML liest.
AUSZEICHNUNG = re.compile(r"([\\`*<\[\]])")


def datei_lesen(pfad):
    """Inhalt der Datei als Zuordnung; TypeError, wenn sie keine ist."""
    with open(pfad, encoding="utf-8") as datei:
        daten = yaml.safe_load(datei)
    if not isinstance(daten, dict):
        raise TypeError("oberste Ebene ist keine Zuordnung")
    return daten


def markdown(daten, sprache=None):
    """Markdown-Text der Zuordnung ``daten`` in der Sprache ``sprache``."""
    sprache = None if sprache is None else sprache.lower()
    return "\n\n".join(_bloecke(daten, 1, sprache)) + "\n"


def mehrsprachig(wert):
    """Ob ``wert`` eine Zuordnung nur aus default und Sprachkürzeln ist."""
    return (
        isinstance(wert, dict) and bool(wert)
        and all(
            isinstance(s, str)
            and (s == VORGABE or SPRACHKUERZEL.fullmatch(s.lower()))
            for s in wert
        )
    )


def aufloesen(wert, sprache):
    """Wert der Sprache, sonst default, sonst der einzige Wert; sonst
    bleibt die Zuordnung, wie sie ist."""
    if not mehrsprachig(wert):
        return wert
    nach_kuerzel = {s.lower(): w for s, w in wert.items()}
    for schluessel in (sprache, VORGABE):
        if schluessel in nach_kuerzel:
            return nach_kuerzel[schluessel]
    if len(wert) == 1:
        return next(iter(wert.values()))
    return wert


def _eintraege(zuordnung, sprache):
    """Schlüssel und aufgelöste Werte ohne Ja/Nein-Felder."""
    for schluessel, wert in zuordnung.items():
        wert = aufloesen(wert, sprache)
        if not isinstance(wert, bool):
            yield _text(schluessel), wert


def _bloecke(zuordnung, ebene, sprache):
    bloecke = []
    for schluessel, wert in _eintraege(zuordnung, sprache):
        if isinstance(wert, dict):
            bloecke.append(_ueberschrift(schluessel, ebene))
            bloecke += _bloecke(wert, ebene + 1, sprache)
        elif isinstance(wert, list):
            bloecke.append(_ueberschrift(schluessel, ebene))
            punkte = _punkte(wert, sprache)
            if punkte:
                bloecke.append("\n".join(punkte))
        elif ebene == 1:
            bloecke.append(_ueberschrift(schluessel, ebene))
            bloecke.append(_text(wert))
        else:
            bloecke.append(f"{schluessel}: {_text(wert)}")
    return bloecke


def _ueberschrift(text, ebene):
    if ebene > 6:
        return f"**{text}**"
    return f"{'#' * ebene} {text}"


def _punkte(wert, sprache):
    """Zeilen der Punkte einer Liste oder einer Zuordnung in einer Liste."""
    if isinstance(wert, dict):
        zeilen = []
        for schluessel, unter in _eintraege(wert, sprache):
            if isinstance(unter, (dict, list)):
                zeilen.append(f"- {schluessel}:")
                zeilen += _eingerueckt(_punkte(unter, sprache))
            else:
                zeilen += _punkt(f"{schluessel}: {_text(unter)}")
        return zeilen
    zeilen = []
    for eintrag in wert:
        eintrag = aufloesen(eintrag, sprache)
        if isinstance(eintrag, bool):
            continue
        if isinstance(eintrag, list):
            zeilen += ["-", *_eingerueckt(_punkte(eintrag, sprache))]
        elif isinstance(eintrag, dict):
            zeilen += _punkt_aus_zuordnung(eintrag, sprache)
        else:
            zeilen += _punkt(_text(eintrag))
    return zeilen


def _punkt_aus_zuordnung(zuordnung, sprache):
    """Ein Punkt: einfache Werte in einer Zeile, Listen und Zuordnungen
    darunter eingerückt."""
    einfach, verschachtelt = [], {}
    for schluessel, wert in _eintraege(zuordnung, sprache):
        if isinstance(wert, (dict, list)):
            verschachtelt[schluessel] = wert
        else:
            einfach.append(f"{schluessel}: {_text(wert)}")
    unter = _eingerueckt(_punkte(verschachtelt, sprache))
    if not einfach:
        return ["-", *unter]
    return [*_punkt("; ".join(einfach)), *unter]


def _punkt(text):
    erste, *weitere = text.split("\n")
    return [f"- {erste}", *_eingerueckt(weitere)]


def _eingerueckt(zeilen):
    return [f"  {zeile}" if zeile else "" for zeile in zeilen]


def _text(wert):
    if wert is None:
        return ""
    return AUSZEICHNUNG.sub(r"\\\1", str(wert))
