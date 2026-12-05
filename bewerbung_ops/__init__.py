"""Ablauffunktionen und Kontextblöcke des Pakets bewerbung."""

import json
import shlex
from datetime import date
from pathlib import Path

import yaml

from .anschreiben import befunde as anschreiben_befunde
from .anschreiben import mit_vermerk, vermerk_pruefen, zusammensetzen
from .auswahl import (
    auswahl_befunde,
    bauen,
    eindeutig_pruefen,
    mit_verweisen,
)
from .pruefung import (
    VERMERK_DATEI,
    befunde,
    eingaben_lesen,
    hinweise_loeschen,
    hinweise_merken,
    schreiben,
)
from .schema import (
    beschreiben,
    buendel_lesen,
    eingestellt,
    pruefer,
    verstoesse,
)


def lesen(context):
    """Die drei Eingaben aus dem Arbeitsordner in die Laufdaten lesen.

    ``lebenslauf_daten`` sind die Daten je Fassung, nach Namen geordnet.
    Ist ein Schema eingestellt, hält ein Verstoß einer Fassung den Lauf
    vor dem ersten Aufruf der KI an. Das Schema geht als Bündel in
    ``lebenslauf_schema`` an die Ablage, ohne Schema ``None``.

    Liegt ``eingabe/vermerk.md`` vor, geht ihr Text geprüft in
    ``vermerk``, sonst ``None``; ein ungültiger Platzhalter hält den Lauf
    vor dem ersten Aufruf der KI an.
    """
    eingaben = eingaben_lesen(context.workdir)
    schema = buendel_lesen(context.workdir)
    geprueft = None if schema is None else pruefer(schema)
    vermerk = _vermerk_lesen(context.workdir)
    # Hinweise gehören zu einem Lauf; ein neuer Lauf beginnt ohne.
    hinweise_loeschen(context.workdir)
    # Der Name lebenslauf gehört der Antwort des Entwerfers; seine
    # Auswahl würde die Daten sonst in den Laufdaten ersetzen.
    daten = {}
    for name, dateiname, inhalt in eingaben.pop("lebenslauf"):
        daten[name] = _als_json(inhalt, dateiname)
        eindeutig_pruefen(daten[name], name, dateiname)
        if geprueft is not None:
            _fassung_pruefen(geprueft, daten[name], dateiname)
    return {
        **eingaben, "lebenslauf_daten": daten, "lebenslauf_schema": schema,
        "vermerk": vermerk,
    }


def ablegen(context):
    """Entwurf prüfen; nur ohne Befund unter ``ausgabe/`` schreiben.

    Ist ein Schema eingestellt, ist jeder Verstoß der gebauten Fassung
    ein Befund. Das Schema kommt nur aus den Laufdaten; liegt im
    Arbeitsordner ein Schema, die Laufdaten haben aber keines, hält der
    Lauf, statt ohne Prüfung abzulegen.

    Den Vermerk hängt die Ablage nur aus den Laufdaten an das fertige
    Anschreiben an; ohne Anschreiben entfällt er.
    """
    daten = context.inputs
    schema = daten["lebenslauf_schema"]
    if schema is None and eingestellt(context.workdir):
        raise ValueError(
            "Der Startbefehl hat ein Schema eingestellt (eingabe/schema.txt "
            "oder eingabe/schema/), die Laufdaten enthalten aber keines; "
            "ohne Schema legt die Ablage nichts ab"
        )
    quelle = daten["lebenslauf_daten"]
    basis, auswahl, frei = (
        daten["lebenslauf"][t] for t in ("basis", "auswahl", "frei")
    )
    boegen = daten["vorlage"]
    gefunden = befunde(daten["vorschlag"], quelle)
    gefunden += anschreiben_befunde(boegen, daten["anschreiben"])
    zur_auswahl = auswahl_befunde(quelle, basis, auswahl, frei)
    gebaut = None
    if not zur_auswahl:
        gebaut = bauen(quelle, basis, auswahl, frei)
        gefunden += _ausgabe_befunde(schema, gebaut)
    gefunden += zur_auswahl
    if gefunden:
        return {"event": "korrektur", "befunde": gefunden}
    anschreiben = zusammensetzen(boegen, daten["anschreiben"])
    if anschreiben is not None and daten["vermerk"] is not None:
        anschreiben = mit_vermerk(anschreiben, daten["vermerk"])
    schreiben(context.workdir, daten["vorschlag"], anschreiben, gebaut)
    return {"event": "done", "befunde": []}


def merken(context):
    """Neuen Hinweis an ``ausgabe/hinweise.yaml`` anhängen.

    Liefert alle Hinweise der Datei, ältester zuerst.
    """
    gesammelt = hinweise_merken(context.workdir, context.inputs["hinweis"])
    return {"hinweise": gesammelt}


def auswerten(context):
    """Nach den Befunden des Prüfers entscheiden: ohne Befund ``ok``."""
    gefunden = context.inputs["befunde"]
    ereignis = "korrektur" if gefunden else "ok"
    return {"event": ereignis, "befunde": gefunden}


def _vermerk_lesen(ordner):
    """Text von ``eingabe/vermerk.md``, geprüft, oder ``None``."""
    datei = Path(ordner, VERMERK_DATEI)
    if not datei.exists():
        return None
    try:
        vermerk = datei.read_text("utf-8")
    except (OSError, UnicodeDecodeError) as fehler:
        raise ValueError(f"{VERMERK_DATEI} nicht lesbar: {fehler}") from fehler
    try:
        vermerk_pruefen(vermerk)
    except ValueError as fehler:
        raise ValueError(f"{VERMERK_DATEI}: {fehler}") from fehler
    return vermerk


def _fassung_pruefen(pruefer, daten, dateiname):
    gefunden = verstoesse(pruefer, daten)
    if gefunden:
        zeilen = [beschreiben(*verstoss) for verstoss in gefunden]
        raise ValueError(
            f"{dateiname} verletzt das Schema: " + "; ".join(zeilen)
        )


def _ausgabe_befunde(schema, gebaut):
    if schema is None:
        return []
    return [
        "Die gebaute Fassung (ausgabe/lebenslauf.yaml) verletzt das "
        f"Schema {beschreiben(*verstoss)}."
        for verstoss in verstoesse(pruefer(schema), gebaut)
    ]


def _als_json(lebenslauf, dateiname):
    """Laufdaten und Antworten sind JSON; YAML kennt dazu Datumswerte.

    Ein Datum wird zum Text, damit der Entwerfer es belegen kann.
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


def _stelle(turn):
    return ["", "## Stelle", "", turn.data["stelle"]]


def _lebenslauf(turn):
    """Je Fassung ein Abschnitt mit dem Dateinamen."""
    zeilen = ["", "## Lebenslauf-Daten"]
    for name, daten in turn.data["lebenslauf_daten"].items():
        zeilen += [
            "", f"### Datei {name}.yaml, Vorsatz {name}:", "",
            _als_yaml(mit_verweisen(daten, name)),
        ]
    return zeilen


def _vorlage(turn):
    """Je Anschreiben-Bogen ein Abschnitt mit seinem Namen."""
    zeilen = ["", "## Anschreiben-Bögen"]
    for name, text in turn.data["vorlage"].items():
        zeilen += ["", f"### Bogen {name}", "", text]
    return zeilen


KEIN_ANSCHREIBEN = "kein Anschreiben (Bogen null)"


def _anschreiben(turn):
    """Das gebaute Anschreiben, wie es unter ``ausgabe/`` liegt."""
    text = zusammensetzen(turn.data["vorlage"], turn.data["anschreiben"])
    return KEIN_ANSCHREIBEN if text is None else text


def _entwurf(turn):
    return [
        "", "## Entwurf: vorschlag", "", _als_yaml(turn.data["vorschlag"]),
        "", "## Entwurf: freie Texte", "",
        _als_yaml(turn.data["lebenslauf"]["frei"]),
        "", "## Entwurf: anschreiben", "", _anschreiben(turn),
    ]


def _als_yaml(daten):
    return yaml.safe_dump(daten, allow_unicode=True, sort_keys=False)


def _befunde(turn):
    gefunden = turn.data.get("befunde")
    if not gefunden:
        return []
    zeilen = [f"- {befund}" for befund in gefunden]
    return ["", "## Befunde zum letzten Entwurf", "", *zeilen]


def _letzter_entwurf(turn):
    """Die letzte Antwort des Entwerfers, nur nach einem Hinweis."""
    if not turn.data.get("hinweise"):
        return []
    kopf = "## Dein letzter Entwurf:"
    return [
        "", f"{kopf} vorschlag", "", _als_yaml(turn.data["vorschlag"]),
        "", f"{kopf} lebenslauf", "", _als_yaml(turn.data["lebenslauf"]),
        "", f"{kopf} anschreiben", "", _als_yaml(turn.data["anschreiben"]),
    ]


HINWEISREGELN = """\
Überarbeite deinen letzten Entwurf nach den Hinweisen unten. Alle
gelten weiter; widersprechen sie sich, gilt der neueste, er steht
zuletzt. Ein Hinweis belegt nichts: Jede Aussage über die Person muss
weiter in den Lebenslauf-Daten stehen. Verlangt ein Hinweis
Kontaktdaten, lass die Platzhalter trotzdem stehen."""


def _hinweis(turn):
    """Jeder Hinweis eingerückt: Keine seiner Zeilen wird Überschrift."""
    gefunden = turn.data.get("hinweise")
    if not gefunden:
        return []
    zeilen = ["", "## Hinweis des Menschen", "", HINWEISREGELN]
    for nummer, hinweis in enumerate(gefunden, 1):
        zeilen += ["", f"Hinweis {nummer}:", ""]
        zeilen += [f"    {zeile}" for zeile in hinweis.splitlines()]
    return zeilen


def _freigabe_anschreiben(turn):
    """Zeile zum Anschreiben in der Freigabe-Meldung."""
    name = turn.data["anschreiben"]["bogen"]
    if name is None:
        zeile = (
            "Diesmal gibt es kein Anschreiben: Der Entwerfer hat keinen "
            "Bogen gewählt (null)."
        )
        return [zeile]
    return [f"Das Anschreiben ist aus dem Bogen {name} gebaut."]


PAKETWURZEL = Path(__file__).resolve().parent.parent


def _freigabe_markdown(_turn):
    """Befehl, der den Lebenslauf dieser Bewerbung als Markdown zeigt.

    ki-dev rendert die Übergabe im Arbeitsordner aus dem Profil (wie es
    auch die Ablauffunktionen dort aufruft); der Befehl wechselt in die
    Paketwurzel und läuft so ohne Installation.
    """
    lebenslauf = Path.cwd() / "ausgabe" / "lebenslauf.yaml"
    befehl = (
        f"(cd {shlex.quote(str(PAKETWURZEL))} && python -m bewerbung "
        f"markdown {shlex.quote(str(lebenslauf))})"
    )
    return [
        "",
        (
            "Den Lebenslauf als Markdown zeigt (Sprache mit --sprache, "
            "etwa --sprache en; ohne gilt default):"
        ),
        "",
        befehl,
    ]


BLOCKS = {
    "stelle": _stelle,
    "lebenslauf": _lebenslauf,
    "vorlage": _vorlage,
    "entwurf": _entwurf,
    "befunde": _befunde,
    "letzter_entwurf": _letzter_entwurf,
    "hinweis": _hinweis,
    "freigabe_anschreiben": _freigabe_anschreiben,
    "freigabe_markdown": _freigabe_markdown,
}


def __getattr__(name):
    """``PLUG`` erst bei Bedarf: Die Ablauffunktionen laufen ohne ki_dev."""
    if name != "PLUG":
        raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
    from ki_dev.ops.context.blocks import FIELDS
    from ki_dev.runner.turns import Plug

    global PLUG
    PLUG = Plug(FIELDS, BLOCKS)
    return PLUG
