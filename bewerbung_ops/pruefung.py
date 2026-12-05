"""Eingaben lesen, Entwurf prüfen und ablegen; ohne KI.

Ein Entwurf besteht aus dem Vorschlag, dem Anschreiben und der
Lebenslauf-Fassung. Kontaktdaten stehen darin nur als Platzhalter wie
``{{kontakt.telefon}}``.
"""

import re
from pathlib import Path

import yaml

from .anschreiben import bogen_pruefen

STELLE_DATEI = "stelle.md"
LEBENSLAUF_DATEI = "lebenslauf.yaml"
LEBENSLAUF_ORDNER = "lebenslauf"
BOGEN_DATEI = "anschreiben.md"
BOGEN_ORDNER = "anschreiben"
AUSGABE_ORDNER = "ausgabe"
VORSCHLAG_DATEI = "vorschlag.yaml"
ANSCHREIBEN_DATEI = "anschreiben.md"
HINWEISE_DATEI = "hinweise.yaml"
# Der Vermerk aus config.toml; der Startbefehl legt ihn hier ab.
VERMERK_DATEI = "eingabe/vermerk.md"

_FASSUNG = re.compile(r"[\w-]+")
_FEHLT = object()


def eingaben_lesen(ordner):
    """Stelle, Lebenslauf-Daten und Anschreiben-Bögen aus ``ordner``.

    Liefert ein Wörterbuch mit ``stelle``, ``lebenslauf`` und
    ``vorlage``. ``lebenslauf`` sind die Fassungen als Liste von
    (Name, Dateiname, Daten); der Name ist der Vorsatz der Verweise.
    ``vorlage`` sind die Bögen als Text je Name.
    Wirft ``ValueError`` mit dem Dateinamen, wenn eine Datei nicht
    lesbar oder das YAML ungültig ist.
    """
    ordner = Path(ordner)
    return {
        "stelle": _text_lesen(ordner / STELLE_DATEI),
        "lebenslauf": _fassungen_lesen(ordner),
        "vorlage": _boegen_lesen(ordner),
    }


def _beleg_eintrag(dateien, beleg):
    """Eintrag zum Beleg ``datei:pfad`` oder ``None``, wenn er fehlt."""
    datei, doppelpunkt, pfad = beleg.partition(":")
    if not doppelpunkt or datei not in dateien:
        return None
    eintrag = _eintrag(dateien[datei], pfad)
    return None if eintrag is _FEHLT else (eintrag,)


def befunde(vorschlag, lebenslauf):
    """Belege prüfen; eine leere Liste heißt in Ordnung.

    ``lebenslauf`` sind die Daten je Datei; ein Beleg nennt die Datei
    wie ein Verweis, etwa ``lebenslauf:profil.jahre_python``.

    Die Belegprüfung erfasst nur die Aussagen des Vorschlags, nicht den
    freien Text des Anschreibens.
    """
    return _beleg_befunde(vorschlag, lebenslauf)


def schreiben(ordner, vorschlag, anschreiben, lebenslauf):
    """Entwurf unter ``ordner/ausgabe`` ablegen; prüft nicht.

    Ohne Anschreiben (``None``) entfällt ``anschreiben.md``, auch die
    eines früheren Entwurfs.
    """
    ausgabe = Path(ordner) / AUSGABE_ORDNER
    ausgabe.mkdir(parents=True, exist_ok=True)
    for name, inhalt in (
        (VORSCHLAG_DATEI, vorschlag),
        (LEBENSLAUF_DATEI, lebenslauf),
    ):
        daten = yaml.safe_dump(inhalt, allow_unicode=True, sort_keys=False)
        (ausgabe / name).write_text(daten, encoding="utf-8")
    datei = ausgabe / ANSCHREIBEN_DATEI
    if anschreiben is None:
        datei.unlink(missing_ok=True)
    else:
        datei.write_text(anschreiben, encoding="utf-8")


def hinweise_loeschen(ordner):
    """Hinweise eines früheren Laufs entfernen, auch eine Restdatei."""
    datei = Path(ordner) / AUSGABE_ORDNER / HINWEISE_DATEI
    datei.unlink(missing_ok=True)
    _hinweise_neu(datei).unlink(missing_ok=True)


def hinweise_merken(ordner, hinweis):
    """``hinweis`` an ``ausgabe/hinweise.yaml`` anhängen; alle Hinweise.

    Wiederholbar: Ist der letzte Eintrag schon dieser Hinweis, bleibt die
    Datei, wie sie ist. Geschrieben wird atomar über eine temporäre Datei.
    """
    ausgabe = Path(ordner) / AUSGABE_ORDNER
    ausgabe.mkdir(parents=True, exist_ok=True)
    datei = ausgabe / HINWEISE_DATEI
    gesammelt = []
    if datei.exists():
        gesammelt = yaml.safe_load(_text_lesen(datei)) or []
        if not isinstance(gesammelt, list) or not all(
            isinstance(text, str) for text in gesammelt
        ):
            raise ValueError(f"{HINWEISE_DATEI}: keine Liste von Texten")
    if gesammelt[-1:] == [hinweis]:
        return gesammelt
    gesammelt.append(hinweis)
    neu = _hinweise_neu(datei)
    try:
        neu.write_text(
            yaml.safe_dump(gesammelt, allow_unicode=True), encoding="utf-8"
        )
        neu.replace(datei)
    finally:
        # Nach einem Fehler bleibt sonst die halbe Datei liegen.
        neu.unlink(missing_ok=True)
    return gesammelt


def _hinweise_neu(datei):
    """Temporäre Datei neben ``datei`` für das atomare Schreiben."""
    return datei.with_name(f".{datei.name}.neu")


def _text_lesen(pfad, name=None):
    try:
        return pfad.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError) as fehler:
        raise ValueError(
            f"{name or pfad.name} nicht lesbar: {fehler}"
        ) from fehler


def _fassungen_lesen(ordner):
    """Entweder ``lebenslauf.yaml`` oder der Ordner ``lebenslauf/``."""
    datei, unter = ordner / LEBENSLAUF_DATEI, ordner / LEBENSLAUF_ORDNER
    if not unter.exists() and not unter.is_symlink():
        return [("lebenslauf", LEBENSLAUF_DATEI, _yaml_lesen(datei))]
    if datei.exists() or datei.is_symlink():
        raise ValueError(
            f"Es gibt {LEBENSLAUF_DATEI} und {LEBENSLAUF_ORDNER}/; "
            "nur eines geht."
        )
    if unter.is_symlink():
        raise ValueError(
            f"{LEBENSLAUF_ORDNER}/ ist ein symbolischer Link."
        )
    if not unter.is_dir():
        raise ValueError(f"{LEBENSLAUF_ORDNER} ist kein Ordner.")
    for pfad in sorted(unter.iterdir()):
        if pfad.is_symlink():
            raise ValueError(
                f"{LEBENSLAUF_ORDNER}/{pfad.name} ist ein symbolischer Link."
            )
    pfade = sorted(unter.glob("*.yaml"))
    if not pfade:
        raise ValueError(
            f"{LEBENSLAUF_ORDNER}/ enthält keine YAML-Datei (*.yaml)."
        )
    fassungen = []
    for pfad in pfade:
        name = f"{LEBENSLAUF_ORDNER}/{pfad.name}"
        if not _FASSUNG.fullmatch(pfad.stem):
            raise ValueError(
                f"{name}: Der Name darf nur Buchstaben, Ziffern, Binde- "
                "und Unterstrich enthalten."
            )
        fassungen.append((pfad.stem, name, _yaml_lesen(pfad, name)))
    return fassungen


def _boegen_lesen(ordner):
    """Entweder ``anschreiben.md`` oder der Ordner ``anschreiben/``.

    Liefert den Text je Bogen; der Name ist der Dateiname ohne Endung.
    """
    datei, unter = ordner / BOGEN_DATEI, ordner / BOGEN_ORDNER
    if not unter.exists() and not unter.is_symlink():
        text = _text_lesen(datei)
        bogen_pruefen(text, BOGEN_DATEI)
        return {"anschreiben": text}
    if datei.exists() or datei.is_symlink():
        raise ValueError(
            f"Es gibt {BOGEN_DATEI} und {BOGEN_ORDNER}/; nur eines geht."
        )
    if unter.is_symlink():
        raise ValueError(f"{BOGEN_ORDNER}/ ist ein symbolischer Link.")
    if not unter.is_dir():
        raise ValueError(f"{BOGEN_ORDNER} ist kein Ordner.")
    for pfad in sorted(unter.iterdir()):
        if pfad.is_symlink():
            raise ValueError(
                f"{BOGEN_ORDNER}/{pfad.name} ist ein symbolischer Link."
            )
    pfade = sorted(unter.glob("*.md"))
    if not pfade:
        raise ValueError(
            f"{BOGEN_ORDNER}/ enthält keine Markdown-Datei (*.md)."
        )
    boegen = {}
    for pfad in pfade:
        name = f"{BOGEN_ORDNER}/{pfad.name}"
        if not _FASSUNG.fullmatch(pfad.stem):
            raise ValueError(
                f"{name}: Der Name darf nur Buchstaben, Ziffern, Binde- "
                "und Unterstrich enthalten."
            )
        boegen[pfad.stem] = _text_lesen(pfad, name)
        bogen_pruefen(boegen[pfad.stem], name)
    return boegen


def _yaml_lesen(pfad, name=None):
    name = name or pfad.name
    text = _text_lesen(pfad, name)
    try:
        daten = yaml.safe_load(text)
    # ValueError: etwa ein unmögliches Datum wie 2020-13-01.
    except (yaml.YAMLError, ValueError) as fehler:
        raise ValueError(
            f"{name} ist kein gültiges YAML: {fehler}"
        ) from fehler
    if not isinstance(daten, dict):
        # Ungültige Eingabe ist laut Vertrag immer ein ValueError.
        raise ValueError(  # noqa: TRY004
            f"{name} enthält keine YAML-Zuordnung"
        )
    return daten


def _beleg_befunde(vorschlag, lebenslauf):
    aussagen = vorschlag.get("aussagen")
    if not aussagen:
        return ["Der Vorschlag enthält keine Aussage."]
    ergebnis = []
    for aussage in aussagen:
        text, beleg = aussage["text"], aussage["beleg"]
        datei = beleg.partition(":")[0]
        if ":" not in beleg or datei not in lebenslauf:
            ergebnis.append(
                f"Aussage „{text}“: Beleg {beleg} nennt keine Datei der "
                "Lebenslauf-Daten; ein Beleg sieht aus wie "
                "datei:weg.zum.eintrag."
            )
            continue
        eintrag = _beleg_eintrag(lebenslauf, beleg)
        if eintrag is None:
            ergebnis.append(
                f"Aussage „{text}“: Beleg {beleg} fehlt in den "
                "Lebenslauf-Daten."
            )
        elif (eintrag := eintrag[0]) != aussage["wert"]:
            ergebnis.append(
                f"Aussage „{text}“: Beleg {beleg} hat den Wert "
                f"{eintrag!r}, nicht {aussage['wert']!r}."
            )
    return ergebnis


def _eintrag(daten, pfad):
    """Eintrag zum Punktpfad; Listen werden über die Position erreicht."""
    for teil in pfad.split("."):
        if isinstance(daten, dict) and teil in daten:
            daten = daten[teil]
        elif (
            isinstance(daten, list)
            and teil.isdecimal()
            and int(teil) < len(daten)
        ):
            daten = daten[int(teil)]
        else:
            return _FEHLT
    return daten
