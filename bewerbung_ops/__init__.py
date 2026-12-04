"""Ablauffunktionen und Kontextblöcke des Pakets bewerbung."""

import json
from datetime import date

import yaml

from .auswahl import (
    auswahl_befunde,
    bauen,
    eindeutig_pruefen,
    mit_verweisen,
)
from .pruefung import (
    LEBENSLAUF_DATEI,
    befunde,
    eingaben_lesen,
    schreiben,
)


def lesen(context):
    """Die drei Eingaben aus dem Arbeitsordner in die Laufdaten lesen."""
    eingaben = eingaben_lesen(context.workdir)
    # Der Name lebenslauf gehört der Antwort des Entwerfers; seine
    # Auswahl würde die Daten sonst in den Laufdaten ersetzen.
    daten = _als_json(eingaben.pop("lebenslauf"))
    eindeutig_pruefen(daten)
    return {**eingaben, "lebenslauf_daten": daten}


def ablegen(context):
    """Entwurf prüfen; nur ohne Befund unter ``ausgabe/`` schreiben."""
    daten = context.inputs
    quelle = daten["lebenslauf_daten"]
    auswahl, frei = (daten["lebenslauf"][t] for t in ("auswahl", "frei"))
    gefunden = [
        *befunde(
            daten["vorschlag"],
            daten["anschreiben"],
            quelle,
            daten["vorlage"],
        ),
        *auswahl_befunde(quelle, auswahl, frei),
    ]
    if gefunden:
        return {"event": "korrektur", "befunde": gefunden}
    schreiben(
        context.workdir,
        daten["vorschlag"],
        daten["anschreiben"],
        bauen(quelle, auswahl, frei),
    )
    return {"event": "done", "befunde": []}


def auswerten(context):
    """Nach den Befunden des Prüfers entscheiden: ohne Befund ``ok``."""
    gefunden = context.inputs["befunde"]
    ereignis = "korrektur" if gefunden else "ok"
    return {"event": ereignis, "befunde": gefunden}


def _als_json(lebenslauf):
    """Laufdaten und Antworten sind JSON; YAML kennt dazu Datumswerte.

    Ein Datum wird zum Text, damit der Entwerfer es belegen kann.
    """
    try:
        text = json.dumps(lebenslauf, default=_datum, allow_nan=False)
    except (TypeError, ValueError) as fehler:
        raise ValueError(
            f"{LEBENSLAUF_DATEI} enthält einen Wert, der nicht als JSON "
            f"darstellbar ist: {fehler}"
        ) from fehler
    return json.loads(text)


def _datum(wert):
    if isinstance(wert, date):
        return wert.isoformat()
    raise TypeError(f"Typ {type(wert).__name__}")


def _stelle(turn):
    return ["", "## Stelle", "", turn.data["stelle"]]


def _lebenslauf(turn):
    daten = _als_yaml(mit_verweisen(turn.data["lebenslauf_daten"]))
    return ["", "## Lebenslauf-Daten", "", daten]


def _vorlage(turn):
    return ["", "## Vorlage", "", turn.data["vorlage"]]


def _entwurf(turn):
    return [
        "", "## Entwurf: vorschlag", "", _als_yaml(turn.data["vorschlag"]),
        "", "## Entwurf: freie Texte", "",
        _als_yaml(turn.data["lebenslauf"]["frei"]),
        "", "## Entwurf: anschreiben", "", turn.data["anschreiben"],
    ]


def _als_yaml(daten):
    return yaml.safe_dump(daten, allow_unicode=True, sort_keys=False)


def _befunde(turn):
    gefunden = turn.data.get("befunde")
    if not gefunden:
        return []
    zeilen = [f"- {befund}" for befund in gefunden]
    return ["", "## Befunde zum letzten Entwurf", "", *zeilen]


BLOCKS = {
    "stelle": _stelle,
    "lebenslauf": _lebenslauf,
    "vorlage": _vorlage,
    "entwurf": _entwurf,
    "befunde": _befunde,
}


def __getattr__(name):
    """``PLUG`` erst bei Bedarf: Der Befehl pfad läuft ohne ki_dev."""
    if name != "PLUG":
        raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
    from ki_dev.ops.context.blocks import FIELDS
    from ki_dev.runner.turns import Plug

    global PLUG
    PLUG = Plug(FIELDS, BLOCKS)
    return PLUG
