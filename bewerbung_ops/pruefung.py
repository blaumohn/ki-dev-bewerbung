"""Eingaben lesen, Entwurf prüfen und ablegen; ohne KI.

Ein Entwurf besteht aus dem Vorschlag, dem Anschreiben und der
Lebenslauf-Fassung. Kontaktdaten stehen darin nur als Platzhalter wie ``{{kontakt.telefon}}``.
"""

import re
from pathlib import Path

import yaml

STELLE_DATEI = "stelle.md"
LEBENSLAUF_DATEI = "lebenslauf.yaml"
VORLAGE_DATEI = "vorlage.md"
AUSGABE_ORDNER = "ausgabe"
VORSCHLAG_DATEI = "vorschlag.yaml"
ANSCHREIBEN_DATEI = "anschreiben.md"

_PLATZHALTER = re.compile(r"\{\{[^{}]*\}\}")
_FEHLT = object()


def eingaben_lesen(ordner):
    """Stelle, Lebenslauf-Daten und Vorlage aus ``ordner`` lesen.

    Liefert ein Wörterbuch mit ``stelle``, ``lebenslauf`` und
    ``vorlage``. Wirft ``ValueError`` mit dem Dateinamen, wenn eine
    Datei nicht lesbar oder das YAML ungültig ist.
    """
    ordner = Path(ordner)
    return {
        "stelle": _text_lesen(ordner / STELLE_DATEI),
        "lebenslauf": _yaml_lesen(ordner / LEBENSLAUF_DATEI),
        "vorlage": _text_lesen(ordner / VORLAGE_DATEI),
    }


def befunde(vorschlag, anschreiben, lebenslauf, vorlage):
    """Belege und Platzhalter prüfen; eine leere Liste heißt in Ordnung.

    Die Belegprüfung erfasst nur die Aussagen des Vorschlags, nicht den
    freien Text des Anschreibens.
    """
    return [
        *_beleg_befunde(vorschlag, lebenslauf),
        *_platzhalter_befunde(anschreiben, vorlage),
    ]


def schreiben(ordner, vorschlag, anschreiben, lebenslauf):
    """Entwurf unter ``ordner/ausgabe`` ablegen; prüft nicht."""
    ausgabe = Path(ordner) / AUSGABE_ORDNER
    ausgabe.mkdir(parents=True, exist_ok=True)
    for name, inhalt in (
        (VORSCHLAG_DATEI, vorschlag),
        (LEBENSLAUF_DATEI, lebenslauf),
    ):
        daten = yaml.safe_dump(inhalt, allow_unicode=True, sort_keys=False)
        (ausgabe / name).write_text(daten, encoding="utf-8")
    (ausgabe / ANSCHREIBEN_DATEI).write_text(anschreiben, encoding="utf-8")


def _text_lesen(pfad):
    try:
        return pfad.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError) as fehler:
        raise ValueError(f"{pfad.name} nicht lesbar: {fehler}") from fehler


def _yaml_lesen(pfad):
    text = _text_lesen(pfad)
    try:
        daten = yaml.safe_load(text)
    # ValueError: etwa ein unmögliches Datum wie 2020-13-01.
    except (yaml.YAMLError, ValueError) as fehler:
        raise ValueError(
            f"{pfad.name} ist kein gültiges YAML: {fehler}"
        ) from fehler
    if not isinstance(daten, dict):
        # Ungültige Eingabe ist laut Vertrag immer ein ValueError.
        raise ValueError(  # noqa: TRY004
            f"{pfad.name} enthält keine YAML-Zuordnung"
        )
    return daten


def _beleg_befunde(vorschlag, lebenslauf):
    aussagen = vorschlag.get("aussagen")
    if not aussagen:
        return ["Der Vorschlag enthält keine Aussage."]
    ergebnis = []
    for aussage in aussagen:
        text, beleg = aussage["text"], aussage["beleg"]
        eintrag = _eintrag(lebenslauf, beleg)
        if eintrag is _FEHLT:
            ergebnis.append(
                f"Aussage „{text}“: Beleg {beleg} fehlt in den "
                "Lebenslauf-Daten."
            )
        elif eintrag != aussage["wert"]:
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


def _platzhalter_befunde(anschreiben, vorlage):
    erwartet = dict.fromkeys(_PLATZHALTER.findall(vorlage))
    vorhanden = dict.fromkeys(_PLATZHALTER.findall(anschreiben))
    fehlend = [
        f"Im Anschreiben fehlt der Platzhalter {name}."
        for name in erwartet
        if name not in vorhanden
    ]
    fremd = [
        f"Das Anschreiben enthält den fremden Platzhalter {name}."
        for name in vorhanden
        if name not in erwartet
    ]
    return fehlend + fremd
