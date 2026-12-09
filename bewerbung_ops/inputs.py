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

from jsonschema import Draft202012Validator, validators

from .anschreiben import felder, genannte_bausteine
from .auswahl import eindeutig_pruefen
from .reading import SPRACHE, eingaben_lesen
from .schema import beschreiben, buendel_lesen, pruefer, verstoesse
from .sprachen import DATUMSFELDER
from .store import hinweise_loeschen


def lesen(context):
    """Die drei Eingaben aus dem Arbeitsordner in die Laufdaten lesen.

    ``lebenslauf_daten`` sind die Daten je Fassung, nach Namen geordnet.
    Ist ein Schema eingestellt, hält ein Verstoß einer Fassung den Lauf
    vor dem ersten Aufruf der KI an. Das Schema geht als Bündel in
    ``lebenslauf_schema`` an die Ablage, ohne Schema ``None``.

    Die Bausteine der Sprachordner gehen geprüft in ``bausteine``; nur
    die Ablage liest sie. Ein Fehler in Bogen oder Baustein hält den
    Lauf vor dem ersten Aufruf der KI an.

    ``sprachen`` (aus ``eingabe/sprachen.json``, fehlt sie: leer) und
    ``bewerbung`` (aus ``eingabe/bewerbung.json``, fehlt sie: ``None``)
    schreibt der Startbefehl; nur die Ablage setzt sie ein. Hat ein
    Sprachordner dort keinen Eintrag, oder nennt ein Bogen oder einer
    seiner Bausteine ``{{bewerbung.titel}}`` ohne ``bewerbung.json``,
    hält der Lauf ebenso.

    ``korrekturrunden`` und ``confirmed_file`` kommen aus
    ``eingabe/ablauf.json``; die Datei schreibt der Startbefehl immer,
    ihr Fehlen hält den Lauf. Ein Wert, der keine ganze Zahl ab 0 ist,
    oder ein ``confirmed_file`` ohne absoluten Pfad hält den Lauf ebenso.
    ``confirmed_claims`` beginnt leer; die Antworten des Menschen im Lauf
    füllen die Liste.
    """
    eingaben = eingaben_lesen(context.workdir)
    sprachen = _sprachen_lesen(context.workdir)
    bewerbung = _bewerbung_lesen(context.workdir)
    ablauf = _ablauf_lesen(context.workdir)
    _felder_pruefen(eingaben, sprachen, bewerbung)
    schema = buendel_lesen(context.workdir)
    geprueft = None if schema is None else pruefer(schema)
    # Hinweise gehören zu einem Lauf; ein neuer Lauf beginnt ohne.
    hinweise_loeschen(context.workdir)
    # Der Name lebenslauf gehört der Antwort der Auswahl; seine
    # Auswahl würde die Daten sonst in den Laufdaten ersetzen.
    daten = {}
    for name, dateiname, inhalt in eingaben.pop("lebenslauf"):
        daten[name] = _als_json(inhalt, dateiname)
        eindeutig_pruefen(daten[name], name, dateiname)
        if geprueft is not None:
            _fassung_pruefen(geprueft, daten[name], dateiname)
    return {
        **eingaben, "lebenslauf_daten": daten, "lebenslauf_schema": schema,
        "sprachen": sprachen, "bewerbung": bewerbung,
        "korrekturrunden": ablauf["korrekturrunden"],
        "confirmed_file": ablauf["confirmed_file"], "confirmed_claims": [],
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


def _json_lesen(ordner, name):
    """Inhalt der Datei ``name`` oder ``None``, wenn sie fehlt."""
    pfad = Path(ordner) / name
    if not pfad.exists() and not pfad.is_symlink():
        return None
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


def _felder_pruefen(eingaben, sprachen, bewerbung):
    """Jeder Sprachordner hat eine Sprache; ``{{bewerbung.titel}}`` gibt
    es nur mit ``bewerbung``."""
    for sprache in eingaben["bausteine"]:
        if sprache not in sprachen:
            raise ValueError(
                f"anschreiben/{sprache}/: Die Sprache {sprache} fehlt in "
                f"{SPRACHEN_DATEI}; trage [sprachen.{sprache}] in "
                "config.toml ein."
            )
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


def pruefen(schema, daten, wurzel=""):
    """``daten`` erfüllen ``schema``; sonst ``ValueError`` mit Feldpfaden.

    ``wurzel`` ist der Name der Daten selbst und beginnt jeden Feldpfad.
    Die Meldungen enthalten keine Werte, nur Feldpfad und Vertrag.
    """
    fehler = sorted(
        _VALIDATOR(schema).iter_errors(daten),
        key=lambda f: ([str(t) for t in f.absolute_path], f.validator),
    )
    # Fehlen mehrere Pflichtfelder, nennt jeder Fehler alle: einmal zeigen.
    meldungen = list(dict.fromkeys(
        m for f in fehler for m in _meldungen(f, wurzel)
    ))
    if meldungen:
        raise ValueError("; ".join(meldungen))


def _meldungen(fehler, wurzel):
    """Meldungen eines Validator-Fehlers: ``Feldpfad: Vertrag``."""
    pfad = [wurzel, *map(str, fehler.absolute_path)]
    if fehler.validator == "required":
        namen = [n for n in fehler.validator_value if n not in fehler.instance]
        return [_zeile([*pfad, name], "fehlt") for name in namen]
    if fehler.validator == "additionalProperties":
        bekannt = fehler.schema.get("properties", {})
        namen = sorted(set(fehler.instance) - set(bekannt))
        return [_zeile([*pfad, name], "unbekanntes Feld") for name in namen]
    if "propertyNames" in fehler.schema_path:
        pfad.append(str(fehler.instance))
    return [_zeile(pfad, fehler.schema.get("description", "ungültiger Wert"))]


def _zeile(pfad, vertrag):
    feldpfad = ".".join(teil for teil in pfad if teil)
    return f"{feldpfad}: {vertrag}" if feldpfad else vertrag


# ``integer`` ist nur ein ``int``: Der Startbefehl und der alte Leser
# wiesen ``1.0`` ab, Draft 2020-12 nennt es eine ganze Zahl.
_VALIDATOR = validators.extend(
    Draft202012Validator,
    type_checker=Draft202012Validator.TYPE_CHECKER.redefine(
        "integer", lambda _, wert: type(wert) is int
    ),
)

EINGABE_ORDNER = "eingabe"
SPRACHEN_DATEI = f"{EINGABE_ORDNER}/sprachen.json"
BEWERBUNG_DATEI = f"{EINGABE_ORDNER}/bewerbung.json"
ABLAUF_DATEI = f"{EINGABE_ORDNER}/ablauf.json"
# Vorgabe der Konfiguration, wenn config.toml keine Angabe macht.
KORREKTURRUNDEN = 1

_NICHT_LEER = r"(?=[\s\S]*\S)"
_OHNE_KLAMMERN = r"[^{}]*"
_TABELLE = {"type": "object", "description": "Tabelle erwartet"}

# Die Regel für korrekturrunden; ablauf.json und config.toml nutzen sie.
KORREKTURRUNDEN_REGEL = {
    "type": "integer", "minimum": 0,
    "description": "ganze Zahl ab 0 erwartet",
}

ABLAUF_SCHEMA = {
    "type": "object", "description": "Objekt erwartet",
    "required": ["korrekturrunden", "confirmed_file"],
    "additionalProperties": False,
    "properties": {
        "korrekturrunden": KORREKTURRUNDEN_REGEL,
        "confirmed_file": {
            "type": "string", "pattern": r"^/",
            "description": "absoluter Pfad erwartet",
        },
    },
}

BEWERBUNG_SCHEMA = {
    "type": "object", "description": "Objekt erwartet",
    "required": ["titel"], "additionalProperties": False,
    "properties": {"titel": {"allOf": [
        {"type": "string", "pattern": rf"^{_NICHT_LEER}",
         "description": "kein Text oder nur Leerraum"},
        {"pattern": r"^(?![\s\S]*(?:\{\{|\}\}))",
         "description": "doppelte geschweifte Klammern nicht erlaubt"},
    ]}},
}

_MONATE = "genau zwölf nicht leere Texte ohne geschweifte Klammern"
_DATUM_FELDER = "|".join(DATUMSFELDER)

SPRACHEN_SCHEMA = {
    **_TABELLE,
    "propertyNames": {
        "pattern": rf"^{SPRACHE.pattern}\Z",
        "description": "Sprache heißt wie ihr Sprachordner, zwei "
                       "Kleinbuchstaben",
    },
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
