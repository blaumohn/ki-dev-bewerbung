"""Eingaben eines Laufs lesen und auf Form prüfen; ohne KI.

Stelle, Lebenslauf-Fassungen und Anschreiben-Bögen samt Bausteinen
stehen im Arbeitsordner, die Leitlinien des Pakets unter
``templates/bewerbung/``. Nur dieses Modul liest sie.
"""

import re
from pathlib import Path

import yaml

from .anschreiben import baustein_pruefen, bogen_pruefen, genannte_bausteine
from .decided import decided_points
from .objects import KINDS
from .phrases import parse_phrases
from .sprachen import SPRACHE

STELLE_DATEI = "stelle.md"
LEBENSLAUF_DATEI = "lebenslauf.yaml"
LEBENSLAUF_ORDNER = "lebenslauf"
BOGEN_DATEI = "anschreiben.md"
BOGEN_ORDNER = "anschreiben"
BAUSTEIN_ORDNER = "bausteine"
FLOSKELN_DATEI = "floskeln.txt"
DECIDED_FILE = "entschieden.yaml"
# Die Rollen mit eigenen Leitlinien; der Korrektor nutzt die des Schreibers.
LEITLINIEN_ROLLEN = ("schreiber", "auswaehler")
PAKETWURZEL = Path(__file__).resolve().parent.parent
_VORLAGEN = "templates/bewerbung"
_BAUSTEINNAME = re.compile(r"[a-z0-9_]+")

_FASSUNG = re.compile(r"[\w-]+")


def _leitlinien_datei(rolle):
    """Name der Datei im Sprachordner des Datenordners."""
    return f"leitlinien-{rolle}.md"


_LEITLINIEN_DATEIEN = tuple(map(_leitlinien_datei, LEITLINIEN_ROLLEN))


def eingaben_lesen(ordner):
    """Stelle, Lebenslauf-Daten und Anschreiben-Bögen aus ``ordner``.

    Liefert ein Wörterbuch mit ``stelle``, ``lebenslauf``, ``vorlage``,
    ``bausteine``, ``floskeln``, ``leitlinien``, ``decided_points`` und
    ``dateien``. ``decided_points`` sind die entschiedenen Punkte des Pakets
    und aus ``anschreiben/entschieden.yaml``.
    ``leitlinien`` hat je Rolle den Text des Pakets (``paket``) und die
    Texte des Datenordners je Sprache (``sprachen``, leer ohne Datei).
    ``lebenslauf`` sind die
    Fassungen als Liste von (Name, Dateiname, Daten); der Name ist der
    Vorsatz der Verweise. ``vorlage`` sind die Bögen als Text je Name,
    ``bausteine`` die Bausteine je Sprache und Name, ``floskeln`` die
    Floskeln je Sprache (leer ohne ``floskeln.txt``); ohne Sprachordner
    sind beide leer. ``dateien`` listet Fassungen (``resumes``) und
    Bögen (``letters``) in der Reihenfolge des Lesens, je Datei mit
    ``path`` (relativ zum Arbeitsordner), ``name`` (Vorsatz der Fassung,
    Name des Bogens wie in der Antwort ``bogen``) und ``chars`` (Zahl
    der Zeichen des Dateitextes).
    Wirft ``ValueError`` mit dem Dateinamen, wenn eine Datei nicht
    lesbar (auch eine fehlende Leitlinien-Datei des Pakets) oder das YAML
    ungültig ist.
    """
    ordner = Path(ordner)
    stelle = text_lesen(ordner / STELLE_DATEI)
    lebenslauf, fassungen = _fassungen_lesen(ordner)
    boegen, bausteine, floskeln, bogendateien = boegen_lesen(ordner)
    return {
        "stelle": stelle,
        "lebenslauf": lebenslauf,
        "vorlage": boegen,
        "bausteine": bausteine,
        "floskeln": floskeln,
        "decided_points": _read_decided(ordner),
        # bausteine hat je Sprachordner einen Eintrag.
        "leitlinien": _leitlinien_lesen(ordner, list(bausteine)),
        "dateien": {"resumes": fassungen, "letters": bogendateien},
    }


def _read_decided(ordner):
    name = f"{BOGEN_ORDNER}/{DECIDED_FILE}"
    pfad = ordner / name
    text = text_lesen(pfad, name) if pfad.exists() else None
    return decided_points(text, name)


def text_lesen(pfad, name=None):
    try:
        return pfad.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError) as fehler:
        raise ValueError(
            f"{name or pfad.name} nicht lesbar: {fehler}"
        ) from fehler


def _fassungen_lesen(ordner):
    """Entweder ``lebenslauf.yaml`` oder der Ordner ``lebenslauf/``.

    Liefert die Fassungen als (Name, Dateiname, Daten) und je Fassung
    den Eintrag der Dateiliste.
    """
    datei, unter = ordner / LEBENSLAUF_DATEI, ordner / LEBENSLAUF_ORDNER
    if not unter.exists() and not unter.is_symlink():
        daten, text = _yaml_lesen(datei)
        eintrag = _eintrag(LEBENSLAUF_DATEI, "lebenslauf", text)
        return [("lebenslauf", LEBENSLAUF_DATEI, daten)], [eintrag]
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
    fassungen, eintraege = [], []
    for pfad in pfade:
        name = f"{LEBENSLAUF_ORDNER}/{pfad.name}"
        if not _FASSUNG.fullmatch(pfad.stem):
            raise ValueError(
                f"{name}: Der Name darf nur Buchstaben, Ziffern, Binde- "
                "und Unterstrich enthalten."
            )
        if pfad.stem in KINDS:
            raise ValueError(
                f"{name}: Eine Fassung darf nicht {pfad.stem} heißen; so "
                f"beginnt ein Verweis auf ein Objekt ({pfad.stem}:ID). "
                "Benenne die Datei um."
            )
        daten, text = _yaml_lesen(pfad, name)
        fassungen.append((pfad.stem, name, daten))
        eintraege.append(_eintrag(name, pfad.stem, text))
    return fassungen, eintraege


def boegen_lesen(ordner):
    """Entweder ``anschreiben.md`` oder der Ordner ``anschreiben/``.

    Liefert den Text je Bogen, Bausteine und Floskeln je Sprache und je
    Bogen den Eintrag der Dateiliste.
    Hat ``anschreiben/`` Sprachordner, heißt ein Bogen ``SPRACHE/NAME``;
    sonst ist der Name der Dateiname ohne Endung, und es gibt weder
    Bausteine noch Floskeln.
    """
    datei, unter = ordner / BOGEN_DATEI, ordner / BOGEN_ORDNER
    if not unter.exists() and not unter.is_symlink():
        text = text_lesen(datei)
        bogen_pruefen(text, BOGEN_DATEI)
        eintrag = _eintrag(BOGEN_DATEI, "anschreiben", text)
        return {"anschreiben": text}, {}, {}, [eintrag]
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
    _ort_pruefen(unter, sprachen, FLOSKELN_DATEI)
    for datei in _LEITLINIEN_DATEIEN:
        _ort_pruefen(unter, sprachen, datei)
    if sprachen:
        return _sprachordner_lesen(unter, sprachen)
    pfade = sorted(unter.glob("*.md"))
    if not pfade:
        raise ValueError(
            f"{BOGEN_ORDNER}/ enthält keine Markdown-Datei (*.md)."
        )
    boegen, eintraege = {}, []
    for pfad in pfade:
        name = f"{BOGEN_ORDNER}/{pfad.name}"
        _name_pruefen(pfad, name)
        boegen[pfad.stem] = text_lesen(pfad, name)
        bogen_pruefen(boegen[pfad.stem], name)
        eintraege.append(_eintrag(name, pfad.stem, boegen[pfad.stem]))
    return boegen, {}, {}, eintraege


def _sprachordner_lesen(unter, sprachen):
    """Bögen ``SPRACHE/NAME``, Bausteine und Floskeln je Sprache und die
    Einträge der Dateiliste je Bogen."""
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
    boegen, bausteine, floskeln, eintraege = {}, {}, {}, []
    for sprache in sprachen:
        _ohne_links(sprache, f"{BOGEN_ORDNER}/{sprache.name}")
        _nur_markdown(
            sprache, f"{BOGEN_ORDNER}/{sprache.name}", BAUSTEIN_ORDNER,
            FLOSKELN_DATEI,
        )
        eigene = bausteine[sprache.name] = _bausteine_lesen(sprache)
        floskeln[sprache.name] = _floskeln_lesen(sprache)
        pfade = sorted(
            pfad for pfad in sprache.glob("*.md")
            if pfad.name not in _LEITLINIEN_DATEIEN
        )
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
            bogen = f"{sprache.name}/{pfad.stem}"
            boegen[bogen] = text
            eintraege.append(_eintrag(name, bogen, text))
    return boegen, bausteine, floskeln, eintraege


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


def _ort_pruefen(unter, sprachen, datei):
    """``datei`` liegt nur direkt in einem Sprachordner."""
    for pfad in sorted(unter.rglob(datei)):
        if pfad.parent not in sprachen:
            name = pfad.relative_to(unter.parent).as_posix()
            raise ValueError(
                f"{name}: {datei} gehört nur in einen "
                f"Sprachordner, etwa {BOGEN_ORDNER}/de/{datei}."
            )


def _leitlinien_lesen(ordner, sprachen):
    """Je Rolle der Text des Pakets und die Texte je Sprachordner.

    ``sprachen`` sind die Namen der Sprachordner; ohne sie gibt es nur
    die Leitlinien des Pakets.
    """
    leitlinien = {}
    for rolle in LEITLINIEN_ROLLEN:
        paket = f"{_VORLAGEN}/leitlinien-{rolle}.txt"
        datei = _leitlinien_datei(rolle)
        eigene = {}
        for sprache in sprachen:
            name = f"{BOGEN_ORDNER}/{sprache}/{datei}"
            pfad = ordner / name
            if pfad.exists():
                eigene[sprache] = text_lesen(pfad, name)
        leitlinien[rolle] = {
            "paket": text_lesen(PAKETWURZEL / paket, paket),
            "sprachen": eigene,
        }
    return leitlinien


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


def _eintrag(pfad, name, text):
    """Eintrag der Dateiliste; die Länge des schon gelesenen Textes."""
    return {"path": pfad, "name": name, "chars": len(text)}


def _yaml_lesen(pfad, name=None):
    """Die YAML-Zuordnung der Datei und ihr Text."""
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
    return daten, text
