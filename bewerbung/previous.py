"""Die frühere Bewerbung für ``revise`` lesen und als ``previous.json`` ablegen.

``laeufe/NUMMER/record.json`` ist ein Format von ki-dev; ki-dev hat dafür
keinen Befehl. Das Lesen steht darum nur hier, mit einer Prüfung der Hülle
und der Felder, die ``previous.json`` braucht. Deren Form prüft
``bewerbung_ops.previous``; sie steht dort einmal.
"""

import json
from dataclasses import dataclass
from pathlib import Path

import yaml

from bewerbung_ops.anschreiben import brief_zuordnen
from bewerbung_ops.previous import EARLIER_HINTS_SCHEMA, previous_pruefen
from bewerbung_ops.reading import boegen_lesen
from bewerbung_ops.reworded_answers import settle_answers
from bewerbung_ops.sprachen import SPRACHE_SCHEMA
from bewerbung_ops.store import AUSGABE_ORDNER, HINWEISE_DATEI, hinweise_lesen
from bewerbung_ops.validierung import pruefen

from .daten import NUMMER, StartFehler
from .laufsprache import sprache_pruefen

# Die fünf Antwortfelder von Auswahl und Brief, wie sie in ``data`` stehen.
FELDER = ("vorschlag", "bogen", "lebenslauf", "plaetze", "email")
# Aus ``data``, wenn vorhanden; die Form prüft ``previous_pruefen``.
OPTIONAL_FIELDS = ("pre_answers",)

_RECORD = {
    "type": "object", "description": "Objekt erwartet",
    "required": ["data"],
    "properties": {
        "data": {
            "type": "object", "description": "Objekt erwartet",
            "required": list(FELDER),
            # Ältere Bewerbungen kennen keine Sprache.
            "properties": {
                "sprache": SPRACHE_SCHEMA,
                "earlier_hints": EARLIER_HINTS_SCHEMA,
                "hint_after_answers": {
                    "type": "boolean",
                    "description": "true oder false erwartet",
                },
            },
        },
    },
}

_BEWERBUNG = {
    "type": "object", "description": "Objekt erwartet",
    "required": ["titel"],
    "properties": {
        "titel": {
            "type": "string", "minLength": 1,
            "description": "nicht leerer Text erwartet",
        },
        "sprache": SPRACHE_SCHEMA,
    },
}


@dataclass(frozen=True)
class FruehereBewerbung:
    """Was ``revise`` aus der früheren Bewerbung übernimmt."""

    nummer: str
    stelle: Path
    titel: str
    sprache: str
    previous: dict


def frueher_lesen(
    orte, nummer, hinweis, sprache=None, select=False, brief=None,
):
    """Stelle, Titel, Sprache und ``previous.json`` der Bewerbung ``nummer``.

    Die Sprache ist ``sprache`` (``--sprache``), sonst die aus
    ``eingabe/bewerbung.json`` der früheren Bewerbung, sonst die aus dem
    Datensatz des Laufs; fehlen alle drei, bricht das Lesen ab. Mit
    ``select`` passt der Auswähler zuerst den Lebenslauf neu an.

    Ohne ``hinweis`` prüft der neue Lauf nur (``--nur-pruefen``), mit
    ``brief`` (``--brief``) den Text dieser Datei; er muss zum Bogen passen.
    Die Antworten auf die Vorabfragen (``pre_answers``) kommen immer mit; ein
    älterer Datensatz hat keine. Ebenso kommen die Hinweise des Menschen mit
    (``earlier_hints``); ohne Hinweis fehlt das Feld. Ist ein Hinweis jünger
    als die Antworten, gelten von ihnen nur die Sätze, die noch als ganze
    in ihrem Brief stehen (``_geltende_antworten``).

    Prüft alles, bevor der Aufrufer etwas anlegt; ein Fehler nennt die
    Datei oder den Feldpfad, nie einen Wert.
    """
    if hinweis is not None and not hinweis.strip():
        raise StartFehler("--hinweis ist leer")
    if select and hinweis is None:
        raise StartFehler("--lebenslauf gilt nur zusammen mit --hinweis")
    if not NUMMER.fullmatch(nummer):
        raise StartFehler(
            f"{nummer}: keine Nummer einer Bewerbung, erwartet wie 0001"
        )
    sprache_pruefen(sprache, orte.sprachen)
    arbeit = orte.bewerbungen / nummer
    if not arbeit.is_dir():
        raise StartFehler(f"Bewerbung {nummer} gibt es nicht: {arbeit} fehlt")
    bewerbung = _bewerbung_lesen(arbeit / "eingabe" / "bewerbung.json")
    daten = _daten_lesen(orte.laeufe / nummer / "record.json")
    hints = _earlier_hints(arbeit, daten)
    sprache = _geltende_sprache(sprache, bewerbung, daten)
    text = None if brief is None else _brief_lesen(Path(brief))
    previous = {
        **{name: daten[name] for name in FELDER},
        **{name: daten[name] for name in OPTIONAL_FIELDS if name in daten},
        **({"earlier_hints": hints} if hints else {}),
        "sprache": sprache,
        **_einstieg(nummer, hinweis, select, brief, text),
    }
    try:
        previous_pruefen(previous)
    except ValueError as fehler:
        raise StartFehler(
            f"Bewerbung {nummer} lässt sich nicht überarbeiten: {fehler}"
        ) from fehler
    if "pre_answers" in previous:
        previous["pre_answers"] = _geltende_antworten(daten, hints)
    if text is not None:
        previous["plaetze"] = _brief_plaetze(
            orte, daten["bogen"], bewerbung["titel"], brief, text
        )
    return FruehereBewerbung(
        nummer, arbeit / "stelle.md", bewerbung["titel"], sprache, previous
    )


def previous_schreiben(previous, ziel):
    """``ziel/eingabe/previous.json``; der Ordner ``eingabe`` ist da."""
    text = json.dumps(previous, ensure_ascii=False, indent=2)
    (ziel / "eingabe" / "previous.json").write_text(f"{text}\n", "utf-8")


def _einstieg(nummer, hinweis, select, brief, text):
    """Die Felder von ``previous.json``, die den Einstieg bestimmen."""
    if hinweis is not None:
        return {"hinweis": hinweis, **({"select": True} if select else {})}
    entry = {"number": nummer}
    if text is not None:
        entry.update(letter=text, file=str(Path(brief).absolute()))
    return {"entry": entry}


def _brief_lesen(pfad):
    try:
        return pfad.read_text("utf-8-sig")
    except OSError as fehler:
        raise StartFehler(f"--brief {pfad}: {fehler.strerror}") from fehler
    except UnicodeDecodeError as fehler:
        raise StartFehler(f"--brief {pfad}: kein UTF-8-Text") from fehler


def _brief_plaetze(orte, bogen, titel, pfad, text):
    """Die Plätze aus ``text`` zum Bogen, wie er jetzt im Datenordner steht."""
    try:
        boegen, bausteine, *_ = boegen_lesen(orte.daten)
        return brief_zuordnen(boegen, bogen, bausteine, titel, text)
    except ValueError as fehler:
        raise StartFehler(f"--brief {pfad}: {fehler}") from fehler


def _bewerbung_lesen(pfad):
    """Titel und, wenn vorhanden, Sprache der früheren Bewerbung."""
    inhalt = _json_lesen(pfad)
    _gueltig(pfad, _BEWERBUNG, inhalt)
    return inhalt


def _geltende_sprache(angegeben, bewerbung, daten):
    """``--sprache`` vor der Eingabe der Bewerbung vor dem Datensatz."""
    for quelle in (angegeben, bewerbung.get("sprache"), daten.get("sprache")):
        if quelle is not None:
            return quelle
    raise StartFehler(
        "Die frühere Bewerbung hat keine Sprache; gib sie mit --sprache XX an"
    )


def _daten_lesen(pfad):
    """Das Feld ``data`` des Datensatzes mit den fünf Antwortfeldern."""
    inhalt = _json_lesen(pfad)
    _gueltig(pfad, _RECORD, inhalt)
    return inhalt["data"]


def _earlier_hints(arbeit, daten):
    """Die Hinweise, die die frühere Bewerbung übernahm, und ihre eigenen.

    Die übernommenen und der neue Wortlaut umformulierter Sätze stehen in
    ihrem Datensatz, ihre eigenen in ``ausgabe/hinweise.yaml``. Jeder Text
    kommt einmal vor.
    """
    return list(dict.fromkeys(
        [*daten.get("earlier_hints", []), *_own_hints(arbeit)]
    ))


def _geltende_antworten(daten, hints):
    """Die Antworten im Wortlaut, der nach dem letzten Hinweis noch gilt.

    Bewerbungen von vor ``hint_after_answers`` tragen nach einem Hinweis noch
    den alten Satz; bei ihnen zählt, ob es Hinweise gibt.
    """
    if not daten.get("hint_after_answers", bool(hints)):
        return daten["pre_answers"]
    return settle_answers(daten["pre_answers"], [], daten["plaetze"])


def _own_hints(arbeit):
    pfad = arbeit / AUSGABE_ORDNER / HINWEISE_DATEI
    try:
        hints = hinweise_lesen(arbeit)
    except yaml.YAMLError as fehler:
        raise StartFehler(f"{pfad} ist kein gültiges YAML") from fehler
    except (OSError, ValueError) as fehler:
        raise StartFehler(f"{pfad}: {fehler}") from fehler
    _gueltig(pfad, EARLIER_HINTS_SCHEMA, hints)
    return hints


def _gueltig(pfad, schema, inhalt):
    try:
        pruefen(schema, inhalt)
    except ValueError as fehler:
        raise StartFehler(f"{pfad}: {fehler}") from fehler


def _json_lesen(pfad):
    try:
        return json.loads(pfad.read_text("utf-8"))
    except FileNotFoundError as fehler:
        raise StartFehler(f"{pfad} fehlt") from fehler
    except OSError as fehler:
        raise StartFehler(f"{pfad}: {fehler.strerror}") from fehler
    except ValueError as fehler:
        raise StartFehler(f"{pfad} ist kein gültiges JSON: {fehler}") from fehler
