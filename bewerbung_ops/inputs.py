"""Eingaben des Laufs einlesen und gegen ihre JSON Schemas prüfen; ohne KI.

``eingabe/ablauf.json``, ``eingabe/sprachen.json`` und
``eingabe/bewerbung.json`` schreibt der Startbefehl. Erst wird JSON
gelesen, danach getrennt gegen das Schema der Datei geprüft
(``Draft202012Validator``); die Prüfung gilt auch für Daten im
Speicher. Eine Meldung nennt Datei und Feldpfad, nie den Wert.
"""

import json
from datetime import date
from pathlib import Path

from .anschreiben import felder, genannte_bausteine
from .auswahl import eindeutig_pruefen
from .letter_check import letter_check_reset
from .pre_questions import read_answers_dir
from .previous import previous_pruefen
from .project_files import project_list, read_projects
from .reading import eingaben_lesen
from .run_claims import open_claims_list, read_confirmed_claims
from .schema import (
    SCHEMA_ORDNER,
    beschreiben,
    buendel_lesen,
    pruefer,
    verstoesse,
)
from .sprachen import DATUMSFELDER, SPRACHE_SCHEMA
from .stock_files import ANSWERS_FOLDER
from .store import hinweise_loeschen
from .validierung import pruefen


def lesen(context):
    """Die drei Eingaben aus dem Arbeitsordner in die Laufdaten lesen.

    ``lebenslauf_daten`` sind die Daten je Fassung, nach Namen geordnet.
    Ist ein Schema eingestellt, hält ein Verstoß einer Fassung den Lauf
    vor dem ersten Aufruf der KI an. Das Schema geht als Bündel in
    ``lebenslauf_schema`` an die Ablage, ohne Schema ``None``.

    ``selection_files`` ist die Übergabe an den Auswähler statt des
    Inhalts: die Listen ``resumes``, ``letters``, ``projects`` und ``claims``
    (je Datei ``path``, ``name``, ``chars``) und ``schema``, der Pfad der Schemadatei
    unter ``eingabe/schema/``, ohne eingestelltes Schema ``None``.
    ``projects`` sind die Projektdateien ``eingabe/projekte/*.yaml``, ohne
    den Ordner leer; eine ungültige hält den Lauf vor dem ersten Aufruf der
    KI. Ihr Inhalt steht je Name in ``projects``; nur die Prüfung der Belege
    und Vorabfragen liest ihn. ``claims`` nennt ``eingabe/aussagen/offen.yaml``,
    wenn dort offene Aussagen stehen; sie sind nur Vorschläge für Vorabfragen.

    Die Bausteine der Sprachordner gehen geprüft in ``bausteine``; nur
    die Ablage liest sie. Ein Fehler in Bogen oder Baustein hält den
    Lauf vor dem ersten Aufruf der KI an. Ebenso gehen die Floskeln aus
    ``anschreiben/<sprache>/floskeln.txt`` je Sprache in ``floskeln``;
    liegt die Datei an einem anderen Ort unter ``anschreiben/``, hält
    der Lauf mit ihrem Namen.

    ``sprachen`` (aus ``eingabe/sprachen.json``, fehlt sie: leer) und
    ``bewerbung`` (aus ``eingabe/bewerbung.json``, fehlt sie: ``None``)
    schreibt der Startbefehl; nur die Ablage setzt sie ein. Nennt ein
    Bogen oder einer seiner Bausteine ``{{bewerbung.titel}}`` ohne
    ``bewerbung.json``, hält der Lauf ebenso. Eine Datumsform braucht nur
    die Sprache der Bewerbung; das prüft die Ablage der Auswahl.

    ``korrekturrunden``, ``reader_rounds`` und ``confirmed_file`` kommen aus
    ``eingabe/ablauf.json``; die Datei schreibt der Startbefehl immer,
    ihr Fehlen hält den Lauf. Ein Wert, der keine ganze Zahl ab 0 ist,
    oder ein ``confirmed_file`` ohne absoluten Pfad hält den Lauf ebenso.
    ``confirmed_claims`` sind die Texte der bestätigten Aussagen aus
    ``eingabe/aussagen/belegt.yaml``, ``confirmed_details`` ordnet einem Text
    Status, Projekt, Umfang, Quelle und Zitat zu (``run_claims``). Fehlt die
    Datei oder ist sie ungültig, hält das den Lauf. Die Antworten des
    Menschen im Lauf ergänzen die Liste.

    ``earlier_answers`` sind die Antworten auf Vorabfragen aus
    ``eingabe/antworten/*.yaml``, ``answers_file`` (aus ``ablauf.json``) die
    Datei für die dieser Bewerbung; ``pre_answers`` beginnt leer, die einer
    früheren Bewerbung übernimmt ``load_previous``, ebenso ``earlier_hints``.
    ``hint_after_answers`` (falsch), ``reworded`` und ``replaced_claims``
    (beide leer) beginnen neu.

    ``questions_asked`` (0) und ``answered_questions`` (leer) beginnen
    jeden Lauf neu; ``check_questions`` und ``answer_questions``
    schreiben sie fort. Sie stehen schon hier, weil Paketfunktionen in
    ki-dev keine Vorgabewerte für Eingaben haben. Ebenso beginnen
    ``letter_check_rounds`` (0) und ``letter_notes`` (leer) der Fragenliste
    zum Brief.
    """
    eingaben = eingaben_lesen(context.workdir)
    sprachen = _sprachen_lesen(context.workdir)
    bewerbung = _bewerbung_lesen(context.workdir)
    ablauf = _ablauf_lesen(context.workdir)
    confirmed, details = read_confirmed_claims(context.workdir)
    earlier = read_answers_dir(
        Path(context.workdir) / ANSWERS_FOLDER, ANSWERS_FOLDER,
    )
    _felder_pruefen(eingaben, bewerbung)
    schema = buendel_lesen(context.workdir)
    geprueft = None if schema is None else pruefer(schema)
    # Hinweise gehören zu einem Lauf; ein neuer Lauf beginnt ohne.
    hinweise_loeschen(context.workdir)
    # Der Name lebenslauf gehört der Antwort der Auswahl; seine
    # Auswahl würde die Daten sonst in den Laufdaten ersetzen.
    dateien = eingaben.pop("dateien")
    daten = {}
    for name, dateiname, inhalt in eingaben.pop("lebenslauf"):
        daten[name] = _als_json(inhalt, dateiname)
        eindeutig_pruefen(daten[name], name, dateiname)
        if geprueft is not None:
            _fassung_pruefen(geprueft, daten[name], dateiname)
    return {
        **eingaben, "lebenslauf_daten": daten, "lebenslauf_schema": schema,
        "selection_files": {
            **dateien, "projects": project_list(context.workdir),
            "claims": open_claims_list(context.workdir),
            "schema": _schema_pfad(schema),
        },
        "projects": read_projects(context.workdir),
        "sprachen": sprachen, "bewerbung": bewerbung,
        "korrekturrunden": ablauf["korrekturrunden"],
        "reader_rounds": ablauf["reader_rounds"],
        "confirmed_file": ablauf["confirmed_file"],
        "confirmed_claims": confirmed,
        "confirmed_details": details,
        "confirmed": None, "rejected": None, "struck_claims": [],
        "earlier_claims": [],
        "questions_asked": 0, "answered_questions": [],
        "answers_file": ablauf["answers_file"], "earlier_answers": earlier,
        "pre_answers": [], "earlier_hints": [], "suggestion_findings": [],
        "hint_after_answers": False, "reworded": [], "replaced_claims": [],
        "suggestion_rejections": 0,
        **letter_check_reset(),
    }


def _schema_pfad(schema):
    """Pfad der Hauptdatei des Schemas oder ``None`` ohne Schema."""
    if schema is None:
        return None
    return f"{SCHEMA_ORDNER}/{schema['datei']}"


def lesen_mit_previous(context):
    """Die Eingaben wie ``lesen`` und, falls da, ``eingabe/previous.json``.

    Ohne die Datei ist ``previous`` ``None`` und das Ereignis
    ``eingelesen``; mit ihr ist es ``revise``: Der Lauf überarbeitet eine
    frühere Bewerbung, ohne die Auswahl zu rufen. Ein Verstoß der Datei
    hält den Lauf vor dem ersten Aufruf der KI an.

    ``hinweise`` und ``brief_befunde`` beginnen leer. ``brief_bogen`` ist bei ``entry`` der Bogen
    des vorhandenen Briefs, sonst ``None``; ``translation`` und
    ``language_quote`` beginnen leer.
    """
    laufdaten = lesen(context)
    previous = _previous_lesen(context.workdir)
    ereignis = "eingelesen" if previous is None else "revise"
    nur_pruefen = previous is not None and "entry" in previous
    return {
        **laufdaten, "previous": previous, "hinweise": [],
        "brief_befunde": [],
        "brief_bogen": previous["bogen"] if nur_pruefen else None,
        "translation": None, "language_quote": None, "event": ereignis,
    }


def _ablauf_lesen(ordner):
    ablauf = _json_lesen(ordner, ABLAUF_DATEI)
    if ablauf is None:
        raise ValueError(
            f"{ABLAUF_DATEI} fehlt; der Startbefehl schreibt sie immer."
        )
    _datei_pruefen(ABLAUF_DATEI, ABLAUF_SCHEMA, ablauf)
    return ablauf


def _sprachen_lesen(ordner):
    sprachen = _json_lesen(ordner, SPRACHEN_DATEI)
    if sprachen is None:
        return {}
    _datei_pruefen(SPRACHEN_DATEI, SPRACHEN_SCHEMA, sprachen, "sprachen")
    return sprachen


def _bewerbung_lesen(ordner):
    bewerbung = _json_lesen(ordner, BEWERBUNG_DATEI)
    if bewerbung is None:
        return None
    _datei_pruefen(BEWERBUNG_DATEI, BEWERBUNG_SCHEMA, bewerbung)
    return bewerbung


def _previous_lesen(ordner):
    if not _vorhanden(ordner, PREVIOUS_DATEI):
        return None
    previous = _json_lesen(ordner, PREVIOUS_DATEI)
    try:
        previous_pruefen(previous)
    except ValueError as fehler:
        raise ValueError(f"{PREVIOUS_DATEI}: {fehler}") from fehler
    return previous


def _vorhanden(ordner, name):
    """Die Datei ``name`` gibt es, auch als ungültiger Verweis."""
    pfad = Path(ordner) / name
    return pfad.exists() or pfad.is_symlink()


def _json_lesen(ordner, name):
    """Inhalt der Datei ``name`` oder ``None``, wenn sie fehlt."""
    if not _vorhanden(ordner, name):
        return None
    pfad = Path(ordner) / name
    try:
        return json.loads(pfad.read_text("utf-8"))
    except (OSError, UnicodeDecodeError) as fehler:
        raise ValueError(f"{name} nicht lesbar: {fehler}") from fehler
    except ValueError as fehler:
        raise ValueError(f"{name} ist kein gültiges JSON: {fehler}") from fehler


def _datei_pruefen(datei, schema, daten, wurzel=""):
    """Daten der Datei gegen ihr Schema; sonst ``ValueError`` mit Datei."""
    try:
        pruefen(schema, daten, wurzel)
    except ValueError as fehler:
        raise ValueError(f"{datei}: {fehler}") from fehler


def _felder_pruefen(eingaben, bewerbung):
    """``{{bewerbung.titel}}`` gibt es nur mit ``bewerbung``."""
    if bewerbung is not None:
        return
    for name, bogen in eingaben["vorlage"].items():
        sprache = name.partition("/")[0]
        bausteine = eingaben["bausteine"].get(sprache, {})
        texte = [(f"anschreiben/{name}.md", bogen)] + [
            (f"anschreiben/{sprache}/bausteine/{genannt}.md",
             bausteine[genannt])
            for genannt in genannte_bausteine(bogen)
        ]
        for datei, text in texte:
            if "titel" in felder(text):
                raise ValueError(
                    f"{datei}: {{{{bewerbung.titel}}}} braucht "
                    f"{BEWERBUNG_DATEI}; sie fehlt."
                )


def _fassung_pruefen(pruefer, daten, dateiname):
    gefunden = verstoesse(pruefer, daten)
    if gefunden:
        zeilen = [beschreiben(*verstoss) for verstoss in gefunden]
        raise ValueError(
            f"{dateiname} verletzt das Schema: " + "; ".join(zeilen)
        )


def _als_json(lebenslauf, dateiname):
    """Laufdaten und Antworten sind JSON; YAML kennt dazu Datumswerte.

    Ein Datum wird zum Text, damit die Auswahl es belegen kann.
    """
    try:
        text = json.dumps(lebenslauf, default=_datum, allow_nan=False)
    except (TypeError, ValueError) as fehler:
        raise ValueError(
            f"{dateiname} enthält einen Wert, der nicht als JSON "
            f"darstellbar ist: {fehler}"
        ) from fehler
    return json.loads(text)


def _datum(wert):
    if isinstance(wert, date):
        return wert.isoformat()
    raise TypeError(f"Typ {type(wert).__name__}")


def runden_pruefen(wert):
    """``wert`` ist eine ganze Zahl ab 0; sonst ``ValueError``."""
    pruefen(KORREKTURRUNDEN_REGEL, wert, "korrekturrunden")
    return wert


def sprachen_pruefen(sprachen):
    """Jeder Eintrag ist gültig; sonst ``ValueError`` mit Sprache und Feld."""
    pruefen(SPRACHEN_SCHEMA, sprachen, "sprachen")


EINGABE_ORDNER = "eingabe"
SPRACHEN_DATEI = f"{EINGABE_ORDNER}/sprachen.json"
BEWERBUNG_DATEI = f"{EINGABE_ORDNER}/bewerbung.json"
ABLAUF_DATEI = f"{EINGABE_ORDNER}/ablauf.json"
PREVIOUS_DATEI = f"{EINGABE_ORDNER}/previous.json"
# Vorgabe der Konfiguration, wenn config.toml keine Angabe macht.
KORREKTURRUNDEN = 1
READER_ROUNDS = 1

_NICHT_LEER = r"(?=[\s\S]*\S)"
_OHNE_KLAMMERN = r"[^{}]*"
_TABELLE = {"type": "object", "description": "Tabelle erwartet"}

# Die Regel für korrekturrunden und reader_rounds; ablauf.json und
# config.toml nutzen sie.
KORREKTURRUNDEN_REGEL = {
    "type": "integer", "minimum": 0,
    "description": "ganze Zahl ab 0 erwartet",
}

ABLAUF_SCHEMA = {
    "type": "object", "description": "Objekt erwartet",
    "required": [
        "korrekturrunden", "reader_rounds", "confirmed_file", "answers_file",
    ],
    "additionalProperties": False,
    "properties": {
        "korrekturrunden": KORREKTURRUNDEN_REGEL,
        "reader_rounds": KORREKTURRUNDEN_REGEL,
        "confirmed_file": {
            "type": "string", "pattern": r"^/",
            "description": "absoluter Pfad erwartet",
        },
        "answers_file": {
            "type": "string", "pattern": r"^/",
            "description": "absoluter Pfad erwartet",
        },
    },
}

BEWERBUNG_SCHEMA = {
    "type": "object", "description": "Objekt erwartet",
    "required": ["titel"], "additionalProperties": False,
    "properties": {
        "titel": {"allOf": [
            {"type": "string", "pattern": rf"^{_NICHT_LEER}",
             "description": "kein Text oder nur Leerraum"},
            {"pattern": r"^(?![\s\S]*(?:\{\{|\}\}))",
             "description": "doppelte geschweifte Klammern nicht erlaubt"},
        ]},
        "sprache": SPRACHE_SCHEMA,
        # Nur vom Startbefehl, wenn das Profil keinen Übersetzer nennt.
        "without_translator": {"const": True, "description": "nur true"},
    },
}

_MONATE = "genau zwölf nicht leere Texte ohne geschweifte Klammern"
_DATUM_FELDER = "|".join(DATUMSFELDER)

SPRACHEN_SCHEMA = {
    **_TABELLE,
    "propertyNames": SPRACHE_SCHEMA,
    "additionalProperties": {
        **_TABELLE,
        "required": ["monate", "datum"], "additionalProperties": False,
        "properties": {
            "monate": {
                "type": "array", "minItems": 12, "maxItems": 12,
                "description": f"{_MONATE}, der erste Monat des Jahres "
                               "zuerst",
                "items": {
                    "type": "string",
                    "pattern": rf"^{_NICHT_LEER}{_OHNE_KLAMMERN}\Z",
                    "description": _MONATE,
                },
            },
            "datum": {
                "type": "string",
                "pattern": rf"^{_NICHT_LEER}(?:[^{{}}]|\{{(?:{_DATUM_FELDER})"
                           r"\})*\Z",
                "description": "nicht leeres Muster nur mit den Feldern "
                               "{tag}, {monat} und {jahr}",
            },
        },
    },
}
