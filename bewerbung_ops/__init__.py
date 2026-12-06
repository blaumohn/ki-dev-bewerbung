"""Ablauffunktionen und Kontextblöcke des Pakets bewerbung."""

import json
import shlex
from datetime import date
from pathlib import Path

import yaml

from .anschreiben import (
    bausteine_einsetzen,
    felder,
    felder_einsetzen,
    genannte_bausteine,
    zusammensetzen,
)
from .anschreiben import befunde as anschreiben_befunde
from .auswahl import (
    auswahl_befunde,
    bauen,
    eindeutig_pruefen,
    mit_verweisen,
)
from .pruefung import (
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
from .sprachen import datum, sprachen_pruefen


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
    """
    eingaben = eingaben_lesen(context.workdir)
    sprachen = _sprachen_lesen(context.workdir)
    bewerbung = _bewerbung_lesen(context.workdir)
    _felder_pruefen(eingaben, sprachen, bewerbung)
    schema = buendel_lesen(context.workdir)
    geprueft = None if schema is None else pruefer(schema)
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
        "sprachen": sprachen, "bewerbung": bewerbung,
    }


EINGABE_ORDNER = "eingabe"
SPRACHEN_DATEI = f"{EINGABE_ORDNER}/sprachen.json"
BEWERBUNG_DATEI = f"{EINGABE_ORDNER}/bewerbung.json"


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


def _sprachen_lesen(ordner):
    sprachen = _json_lesen(ordner, SPRACHEN_DATEI)
    if sprachen is None:
        return {}
    try:
        sprachen_pruefen(sprachen)
    except ValueError as fehler:
        raise ValueError(f"{SPRACHEN_DATEI}: {fehler}") from fehler
    return sprachen


def _bewerbung_lesen(ordner):
    bewerbung = _json_lesen(ordner, BEWERBUNG_DATEI)
    if bewerbung is None:
        return None
    if not isinstance(bewerbung, dict) or "titel" not in bewerbung:
        raise ValueError(f"{BEWERBUNG_DATEI}: titel fehlt.")
    titel = bewerbung["titel"]
    if not isinstance(titel, str) or not titel.strip():
        raise ValueError(f"{BEWERBUNG_DATEI}: titel ist kein Text.")
    if "{{" in titel or "}}" in titel:
        raise ValueError(
            f"{BEWERBUNG_DATEI}: titel enthält doppelte geschweifte "
            "Klammern."
        )
    return bewerbung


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


def ablegen(context):
    """Entwurf prüfen; nur ohne Befund unter ``ausgabe/`` schreiben.

    Ist ein Schema eingestellt, ist jeder Verstoß der gebauten Fassung
    ein Befund. Das Schema kommt nur aus den Laufdaten; liegt im
    Arbeitsordner ein Schema, die Laufdaten haben aber keines, hält der
    Lauf, statt ohne Prüfung abzulegen.

    Die Bausteine setzt die Ablage nur aus den Laufdaten ein, nach den
    Plätzen und aus der Sprache des Bogens; danach die Felder der
    Bewerbung: den Titel aus ``bewerbung``, das Datum von heute nach dem
    Eintrag der Sprache in ``sprachen``.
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
    if anschreiben is not None:
        sprache = daten["anschreiben"]["bogen"].partition("/")[0]
        anschreiben = bausteine_einsetzen(
            anschreiben, daten["bausteine"].get(sprache, {})
        )
        # Das Datum der Ablage gilt in der Ortszeit des Anwenders.
        heute = date.today()  # noqa: DTZ011
        anschreiben = felder_einsetzen(
            anschreiben, _feldwerte(daten, sprache, heute)
        )
    schreiben(context.workdir, daten["vorschlag"], anschreiben, gebaut)
    return {"event": "done", "befunde": []}


def _feldwerte(daten, sprache, heute):
    """Text je Feld der Bewerbung, erst bei Bedarf aus den Laufdaten."""

    def wert(name):
        if name == "titel":
            if daten["bewerbung"] is None:
                raise ValueError(
                    "{{bewerbung.titel}} ohne Titel in den Laufdaten"
                )
            return daten["bewerbung"]["titel"]
        if sprache not in daten["sprachen"]:
            raise ValueError(
                f"{{{{bewerbung.datum}}}}: Sprache {sprache} fehlt in den "
                "Laufdaten"
            )
        return datum(daten["sprachen"][sprache], heute)

    return wert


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
