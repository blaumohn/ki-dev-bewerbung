"""Eingaben eines Laufs lesen und auf Form prüfen; ohne KI.

Stelle, Lebenslauf-Fassungen und Anschreiben-Bögen samt Bausteinen
stehen im Arbeitsordner. Nur dieses Modul liest sie.
"""

import re
from pathlib import Path

import yaml

from .anschreiben import baustein_pruefen, bogen_pruefen, genannte_bausteine
from .phrases import parse_phrases

STELLE_DATEI = "stelle.md"
LEBENSLAUF_DATEI = "lebenslauf.yaml"
LEBENSLAUF_ORDNER = "lebenslauf"
BOGEN_DATEI = "anschreiben.md"
BOGEN_ORDNER = "anschreiben"
BAUSTEIN_ORDNER = "bausteine"
FLOSKELN_DATEI = "floskeln.txt"
# Ein Sprachordner unter anschreiben/ heißt wie die Sprache, etwa de.
SPRACHE = re.compile(r"[a-z]{2}")
_BAUSTEINNAME = re.compile(r"[a-z0-9_]+")

_FASSUNG = re.compile(r"[\w-]+")


def eingaben_lesen(ordner):
    """Stelle, Lebenslauf-Daten und Anschreiben-Bögen aus ``ordner``.

    Liefert ein Wörterbuch mit ``stelle``, ``lebenslauf``, ``vorlage``,
    ``bausteine`` und ``floskeln``. ``lebenslauf`` sind die Fassungen als
    Liste von (Name, Dateiname, Daten); der Name ist der Vorsatz der
    Verweise. ``vorlage`` sind die Bögen als Text je Name, ``bausteine``
    die Bausteine je Sprache und Name, ``floskeln`` die Floskeln je
    Sprache (leer ohne ``floskeln.txt``); ohne Sprachordner sind beide
    leer.
    Wirft ``ValueError`` mit dem Dateinamen, wenn eine Datei nicht
    lesbar oder das YAML ungültig ist.
    """
    ordner = Path(ordner)
    stelle = text_lesen(ordner / STELLE_DATEI)
    lebenslauf = _fassungen_lesen(ordner)
    boegen, bausteine, floskeln = _boegen_lesen(ordner)
    return {
        "stelle": stelle,
        "lebenslauf": lebenslauf,
        "vorlage": boegen,
        "bausteine": bausteine,
        "floskeln": floskeln,
    }


def text_lesen(pfad, name=None):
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

    Liefert den Text je Bogen sowie Bausteine und Floskeln je Sprache.
    Hat ``anschreiben/`` Sprachordner, heißt ein Bogen ``SPRACHE/NAME``;
    sonst ist der Name der Dateiname ohne Endung, und es gibt weder
    Bausteine noch Floskeln.
    """
    datei, unter = ordner / BOGEN_DATEI, ordner / BOGEN_ORDNER
    if not unter.exists() and not unter.is_symlink():
        text = text_lesen(datei)
        bogen_pruefen(text, BOGEN_DATEI)
        return {"anschreiben": text}, {}, {}
    if datei.exists() or datei.is_symlink():
        raise ValueError(
            f"Es gibt {BOGEN_DATEI} und {BOGEN_ORDNER}/; nur eines geht."
        )
    if unter.is_symlink():
        raise ValueError(f"{BOGEN_ORDNER}/ ist ein symbolischer Link.")
    if not unter.is_dir():
        raise ValueError(f"{BOGEN_ORDNER} ist kein Ordner.")
    _ohne_links(unter, BOGEN_ORDNER)
    sprachen = [
        pfad for pfad in sorted(unter.iterdir())
        if pfad.is_dir() and SPRACHE.fullmatch(pfad.name)
    ]
    _floskeln_ort_pruefen(unter, sprachen)
    if sprachen:
        return _sprachordner_lesen(unter, sprachen)
    pfade = sorted(unter.glob("*.md"))
    if not pfade:
        raise ValueError(
            f"{BOGEN_ORDNER}/ enthält keine Markdown-Datei (*.md)."
        )
    boegen = {}
    for pfad in pfade:
        name = f"{BOGEN_ORDNER}/{pfad.name}"
        _name_pruefen(pfad, name)
        boegen[pfad.stem] = text_lesen(pfad, name)
        bogen_pruefen(boegen[pfad.stem], name)
    return boegen, {}, {}


def _sprachordner_lesen(unter, sprachen):
    """Bögen ``SPRACHE/NAME`` sowie Bausteine und Floskeln je Sprache."""
    for pfad in sorted(unter.iterdir()):
        name = f"{BOGEN_ORDNER}/{pfad.name}"
        if pfad.is_dir() and pfad not in sprachen:
            raise ValueError(
                f"{name}/ ist kein Sprachordner; neben Sprachordnern wie "
                "de/ ist kein anderer Ordner erlaubt."
            )
        if pfad.suffix == ".md" and not pfad.is_dir():
            raise ValueError(
                f"{name}: Neben Sprachordnern liegen Bögen nur in einem "
                "Sprachordner, etwa anschreiben/de/."
            )
    boegen, bausteine, floskeln = {}, {}, {}
    for sprache in sprachen:
        _ohne_links(sprache, f"{BOGEN_ORDNER}/{sprache.name}")
        _nur_markdown(
            sprache, f"{BOGEN_ORDNER}/{sprache.name}", BAUSTEIN_ORDNER,
            FLOSKELN_DATEI,
        )
        eigene = bausteine[sprache.name] = _bausteine_lesen(sprache)
        floskeln[sprache.name] = _floskeln_lesen(sprache)
        pfade = sorted(sprache.glob("*.md"))
        if not pfade:
            raise ValueError(
                f"{BOGEN_ORDNER}/{sprache.name}/ enthält keinen Bogen (*.md)."
            )
        for pfad in pfade:
            name = f"{BOGEN_ORDNER}/{sprache.name}/{pfad.name}"
            _name_pruefen(pfad, name)
            text = text_lesen(pfad, name)
            bogen_pruefen(text, name, bausteine=True)
            for genannt in genannte_bausteine(text):
                if genannt not in eigene:
                    raise ValueError(
                        f"{name}: Baustein {genannt} fehlt in "
                        f"{BOGEN_ORDNER}/{sprache.name}/{BAUSTEIN_ORDNER}/."
                    )
            boegen[f"{sprache.name}/{pfad.stem}"] = text
    return boegen, bausteine, floskeln


def _bausteine_lesen(sprache):
    """Bausteine einer Sprache als Text je Name, geprüft."""
    ordner = sprache / BAUSTEIN_ORDNER
    if not ordner.is_dir():
        return {}
    pfad_von = f"{BOGEN_ORDNER}/{sprache.name}/{BAUSTEIN_ORDNER}"
    _ohne_links(ordner, pfad_von)
    _nur_markdown(ordner, pfad_von)
    bausteine = {}
    for pfad in sorted(ordner.glob("*.md")):
        name = f"{pfad_von}/{pfad.name}"
        if not _BAUSTEINNAME.fullmatch(pfad.stem):
            raise ValueError(
                f"{name}: Der Name eines Bausteins darf nur Kleinbuchstaben, "
                "Ziffern und Unterstrich enthalten."
            )
        text = text_lesen(pfad, name)
        try:
            baustein_pruefen(text)
        except ValueError as fehler:
            raise ValueError(f"{name}: {fehler}") from fehler
        bausteine[pfad.stem] = text
    return bausteine


def _floskeln_lesen(sprache):
    """Die Floskeln einer Sprache; ohne ``floskeln.txt`` eine leere Liste."""
    pfad = sprache / FLOSKELN_DATEI
    if not pfad.exists():
        return []
    name = f"{BOGEN_ORDNER}/{sprache.name}/{FLOSKELN_DATEI}"
    return parse_phrases(text_lesen(pfad, name))


def _floskeln_ort_pruefen(unter, sprachen):
    """``floskeln.txt`` liegt nur direkt in einem Sprachordner."""
    for pfad in sorted(unter.rglob(FLOSKELN_DATEI)):
        if pfad.parent not in sprachen:
            name = pfad.relative_to(unter.parent).as_posix()
            raise ValueError(
                f"{name}: {FLOSKELN_DATEI} gehört nur in einen "
                f"Sprachordner, etwa {BOGEN_ORDNER}/de/{FLOSKELN_DATEI}."
            )


def _nur_markdown(ordner, name, unterordner=None, datei=None):
    """Nur ``*.md``-Dateien, die Datei ``datei`` und höchstens der
    Unterordner ``unterordner``."""
    for pfad in sorted(ordner.iterdir()):
        if pfad.is_dir():
            if pfad.name != unterordner:
                raise ValueError(
                    f"{name}/{pfad.name}/: Hier ist kein Unterordner "
                    "erlaubt" + (
                        f" außer {unterordner}/." if unterordner else "."
                    )
                )
        elif pfad.suffix != ".md" and pfad.name != datei:
            raise ValueError(
                f"{name}/{pfad.name}: Hier sind nur Markdown-Dateien "
                "(*.md) erlaubt."
            )


def _ohne_links(ordner, name):
    for pfad in sorted(ordner.iterdir()):
        if pfad.is_symlink():
            raise ValueError(f"{name}/{pfad.name} ist ein symbolischer Link.")


def _name_pruefen(pfad, name):
    if not _FASSUNG.fullmatch(pfad.stem):
        raise ValueError(
            f"{name}: Der Name darf nur Buchstaben, Ziffern, Binde- "
            "und Unterstrich enthalten."
        )


def _yaml_lesen(pfad, name=None):
    name = name or pfad.name
    text = text_lesen(pfad, name)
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
