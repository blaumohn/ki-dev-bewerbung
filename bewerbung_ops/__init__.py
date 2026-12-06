"""Ablauffunktionen und Kontextblöcke des Pakets bewerbung."""

import json
import shlex
from datetime import date
from pathlib import Path

import yaml

from .anschreiben import (
    bausteine_einsetzen,
    bogen_befunde,
    felder,
    felder_einsetzen,
    genannte_bausteine,
    plaetze_befunde,
    zusammensetzen,
)
from .auswahl import (
    auswahl_befunde,
    bauen_mit_werten,
    eindeutig_pruefen,
    mit_verweisen,
)
from .pruefung import (
    anschreiben_schreiben,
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


def auswahl_ablegen(context):
    """Auswahl prüfen; nur ohne Befund Fassung und Vorschlag ablegen.

    Jeder Beleg muss in der gebauten Fassung liegen. Ist ein Schema
    eingestellt, ist jeder Verstoß der gebauten Fassung ein Befund. Das
    Schema kommt nur aus den Laufdaten; liegt im Arbeitsordner ein
    Schema, die Laufdaten haben aber keines, hält der Lauf, statt ohne
    Prüfung abzulegen.

    Die gebaute Fassung geht als ``fassung`` an Schreiber und Prüfer.
    Ein altes ``ausgabe/anschreiben.md`` entfällt; ohne Bogen
    (``ohne_brief``) gibt es keinen Brief, sonst schreibt ihn der
    Schreiber neu.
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
    zur_auswahl = auswahl_befunde(quelle, basis, auswahl, frei)
    gebaut = werte = None
    gefunden = []
    if not zur_auswahl:
        gebaut, werte = bauen_mit_werten(quelle, basis, auswahl, frei)
        gefunden += _ausgabe_befunde(schema, gebaut)
    gefunden = [
        *befunde(daten["vorschlag"], quelle, werte),
        *bogen_befunde(daten["vorlage"], daten["bogen"]),
        *gefunden, *zur_auswahl,
    ]
    if gefunden:
        return {
            "event": "korrektur", "auswahl_befunde": gefunden,
            "fassung": None,
        }
    schreiben(context.workdir, daten["vorschlag"], None, gebaut)
    ereignis = "ohne_brief" if daten["bogen"] is None else "done"
    return {"event": ereignis, "auswahl_befunde": [], "fassung": gebaut}


def brief_ablegen(context):
    """Plätze prüfen; nur ohne Befund ``ausgabe/anschreiben.md`` schreiben.

    Die Bausteine setzt die Ablage nur aus den Laufdaten ein, nach den
    Plätzen und aus der Sprache des Bogens; danach die Felder der
    Bewerbung: den Titel aus ``bewerbung``, das Datum von heute nach dem
    Eintrag der Sprache in ``sprachen``.
    """
    daten = context.inputs
    boegen, name = daten["vorlage"], daten["bogen"]
    gefunden = plaetze_befunde(boegen, name, daten["plaetze"])
    if gefunden:
        return {
            "event": "korrektur", "brief_befunde": gefunden,
            "brief_bogen": name,
        }
    anschreiben = zusammensetzen(
        boegen, {"bogen": name, "plaetze": daten["plaetze"]}
    )
    sprache = name.partition("/")[0]
    anschreiben = bausteine_einsetzen(
        anschreiben, daten["bausteine"].get(sprache, {})
    )
    # Das Datum der Ablage gilt in der Ortszeit des Anwenders.
    heute = date.today()  # noqa: DTZ011
    anschreiben = felder_einsetzen(
        anschreiben, _feldwerte(daten, sprache, heute)
    )
    anschreiben_schreiben(context.workdir, anschreiben)
    return {"event": "done", "brief_befunde": [], "brief_bogen": name}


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
    """Nach den Befunden des Prüfers entscheiden: ohne Befund ``ok``.

    Ein Befund zur Auswahl geht an die Auswahl, ohne Bogen jeder Befund;
    sonst gehen die Befunde zum Brief an den Schreiber.
    """
    gefunden = context.inputs["befunde"]
    ohne_bogen = context.inputs["bogen"] is None
    zur_auswahl = [
        b["befund"] for b in gefunden if ohne_bogen or b["ziel"] == "auswahl"
    ]
    zum_brief = [
        b["befund"] for b in gefunden
        if not ohne_bogen and b["ziel"] == "brief"
    ]
    if zur_auswahl:
        ereignis = "zur_auswahl"
    elif zum_brief:
        ereignis = "korrektur"
    else:
        ereignis = "ok"
    return {
        "event": ereignis, "auswahl_befunde": zur_auswahl,
        "brief_befunde": zum_brief,
    }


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


def _gebautes_anschreiben(data):
    """Das Anschreiben aus gewähltem Bogen und Plätzen, ohne Bausteine."""
    name = data["bogen"]
    if name is None:
        return KEIN_ANSCHREIBEN
    anschreiben = {"bogen": name, "plaetze": data.get("plaetze") or {}}
    return zusammensetzen(data["vorlage"], anschreiben)


def _als_yaml(daten):
    return yaml.safe_dump(daten, allow_unicode=True, sort_keys=False)


def _befundliste(kopf, gefunden):
    if not gefunden:
        return []
    return ["", kopf, "", *(f"- {befund}" for befund in gefunden)]


def _auswahl_befunde(turn):
    return _befundliste(
        "## Befunde zur letzten Auswahl", turn.data.get("auswahl_befunde")
    )


def _gleicher_bogen(turn):
    """Der letzte Brief gehört zum gewählten Bogen.

    Wählt die Auswahl nach einem Befund der Prüfung einen anderen Bogen,
    schreibt der Schreiber frisch: ohne Befunde zum letzten Brief und
    ohne seine Plätze, auch wenn Hinweise vorliegen.
    """
    return turn.data.get("brief_bogen") == turn.data["bogen"]


def _brief_befunde(turn):
    if not _gleicher_bogen(turn):
        return []
    return _befundliste(
        "## Befunde zum letzten Brief", turn.data.get("brief_befunde")
    )


def _letzte_auswahl(turn):
    """Die letzte Antwort der Auswahl, nur nach einem Hinweis."""
    if not turn.data.get("hinweise"):
        return []
    kopf = "## Deine letzte Auswahl:"
    return [
        "", f"{kopf} vorschlag", "", _als_yaml(turn.data["vorschlag"]),
        "", f"{kopf} bogen", "", _als_yaml(turn.data["bogen"]),
        "", f"{kopf} lebenslauf", "", _als_yaml(turn.data["lebenslauf"]),
    ]


def _bogen(turn):
    """Nur der gewählte Bogen."""
    name = turn.data["bogen"]
    return ["", f"## Bogen {name}", "", turn.data["vorlage"][name]]


def _belege(turn):
    return [
        "", "## Belege", "",
        _als_yaml(turn.data["vorschlag"]["aussagen"]),
    ]


def _fassung(turn):
    """Die gebaute Fassung, wie sie unter ``ausgabe/`` liegt."""
    return [
        "", "## Lebenslauf (gebaute Fassung)", "",
        _als_yaml(turn.data["fassung"]),
    ]


def _letzter_brief(turn):
    """Die Plätze des letzten Briefs, nach einem Befund oder Hinweis.

    Nach einem Befund zum Brief nur zum gleichen Bogen, auch wenn
    Hinweise vorliegen: Wählt die Auswahl im Mischfall einen anderen
    Bogen, schreibt der Schreiber frisch. Nach einem Hinweis ohne solchen
    Befund auch zu einem anderen Bogen.
    """
    plaetze = turn.data.get("plaetze")
    if turn.data.get("brief_befunde"):
        sichtbar = _gleicher_bogen(turn)
    else:
        sichtbar = bool(turn.data.get("hinweise"))
    if not plaetze or not sichtbar:
        return []
    return ["", "## Dein letzter Brief: plaetze", "", _als_yaml(plaetze)]


def _ergebnis(turn):
    """Belege, freie Texte und Anschreiben für den Prüfer."""
    return [
        "", "## Belege", "",
        _als_yaml(turn.data["vorschlag"]["aussagen"]),
        "", "## Freie Texte", "", _als_yaml(turn.data["lebenslauf"]["frei"]),
        "", "## Anschreiben", "", _gebautes_anschreiben(turn.data),
    ]


HINWEISREGELN = """\
Überarbeite deine letzte Antwort nach den Hinweisen unten. Alle
gelten weiter; widersprechen sie sich, gilt der neueste, er steht
zuletzt. Ein Hinweis belegt nichts: Jede Tatsache über die Person muss
weiter belegt sein. Verlangt ein Hinweis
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
    name = turn.data["bogen"]
    if name is None:
        zeile = (
            "Diesmal gibt es kein Anschreiben: Die Auswahl hat keinen "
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
    "auswahl_befunde": _auswahl_befunde,
    "letzte_auswahl": _letzte_auswahl,
    "bogen": _bogen,
    "belege": _belege,
    "fassung": _fassung,
    "brief_befunde": _brief_befunde,
    "letzter_brief": _letzter_brief,
    "ergebnis": _ergebnis,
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
