"""Ablauffunktionen des Pakets bewerbung; die Kontextblöcke liegen in blocks."""

import json
from datetime import date
from pathlib import Path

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
)
from .email import email_befunde, email_text
from .pruefung import (
    anschreiben_schreiben,
    befunde,
    eingaben_lesen,
    email_schreiben,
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

    ``korrekturrunden`` kommt aus ``eingabe/ablauf.json``, fehlt sie:
    1. Ein Wert, der keine ganze Zahl ab 0 ist, hält den Lauf.
    """
    eingaben = eingaben_lesen(context.workdir)
    sprachen = _sprachen_lesen(context.workdir)
    bewerbung = _bewerbung_lesen(context.workdir)
    korrekturrunden = _korrekturrunden_lesen(context.workdir)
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
        "korrekturrunden": korrekturrunden,
    }


EINGABE_ORDNER = "eingabe"
SPRACHEN_DATEI = f"{EINGABE_ORDNER}/sprachen.json"
BEWERBUNG_DATEI = f"{EINGABE_ORDNER}/bewerbung.json"
ABLAUF_DATEI = f"{EINGABE_ORDNER}/ablauf.json"
KORREKTURRUNDEN = 1


def runden_pruefen(wert):
    """``wert`` ist eine ganze Zahl ab 0; sonst ``ValueError``."""
    if isinstance(wert, bool) or not isinstance(wert, int) or wert < 0:
        raise ValueError(
            f"korrekturrunden ist keine ganze Zahl ab 0: {wert!r}"
        )
    return wert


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


def _korrekturrunden_lesen(ordner):
    ablauf = _json_lesen(ordner, ABLAUF_DATEI)
    if ablauf is None:
        return KORREKTURRUNDEN
    if not isinstance(ablauf, dict) or "korrekturrunden" not in ablauf:
        raise ValueError(f"{ABLAUF_DATEI}: korrekturrunden fehlt.")
    fremd = sorted(set(ablauf) - {"korrekturrunden"})
    if fremd:
        raise ValueError(f"{ABLAUF_DATEI}: unbekanntes Feld {fremd[0]}.")
    try:
        return runden_pruefen(ablauf["korrekturrunden"])
    except ValueError as fehler:
        raise ValueError(f"{ABLAUF_DATEI}: {fehler}") from fehler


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
    Schreiber neu. Der Zähler der Korrekturrunden (``runde``) beginnt
    wieder bei 0.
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
            "fassung": None, "runde": 0,
        }
    schreiben(context.workdir, daten["vorschlag"], None, gebaut)
    ereignis = "ohne_brief" if daten["bogen"] is None else "done"
    return {
        "event": ereignis, "auswahl_befunde": [], "fassung": gebaut,
        "runde": 0,
    }


def brief_ablegen(context):
    """Plätze und E-Mail prüfen; nur ohne Befund ablegen.

    Erst die Plätze, danach die E-Mail gegen die Stelle. Jeder Befund
    geht in ``brief_befunde`` an den Schreiber, und nichts wird
    geschrieben. Ohne Befund entstehen ``ausgabe/anschreiben.md`` und
    ``ausgabe/email.md``; schließt die Antwort E-Mail aus, entfällt
    ``email.md``, auch die eines früheren Durchgangs.

    Die Bausteine setzt die Ablage nur aus den Laufdaten ein, nach den
    Plätzen und aus der Sprache des Bogens; danach die Felder der
    Bewerbung: den Titel aus ``bewerbung``, das Datum von heute nach dem
    Eintrag der Sprache in ``sprachen``.
    """
    daten = context.inputs
    boegen, name = daten["vorlage"], daten["bogen"]
    email = daten["email"]
    gefunden = [
        *plaetze_befunde(boegen, name, daten["plaetze"]),
        *email_befunde(daten["stelle"], email),
    ]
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
    email_schreiben(context.workdir, email_text(email))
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

    Ein Befund zur Auswahl geht an die Auswahl, ohne Bogen jeder Befund.
    Sonst zählen Befunde zum Brief eine Runde hoch: Solange ``runde``
    höchstens ``korrekturrunden`` ist, ändert der Schreiber gezielt
    (``ueberarbeiten``), danach der Korrektor (``nachbessern``).
    """
    runde = context.inputs["runde"]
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
        runde += 1
        ereignis = _korrekturrolle(runde, context.inputs["korrekturrunden"])
    else:
        ereignis = "ok"
    return {
        "event": ereignis, "auswahl_befunde": zur_auswahl,
        "brief_befunde": zum_brief, "runde": runde,
    }


def _korrekturrolle(runde, korrekturrunden):
    """Ereignis zur Rolle der Runde: Schreiber oder Korrektor."""
    return "ueberarbeiten" if runde <= korrekturrunden else "nachbessern"


KEINE_AENDERUNG = (
    "Die Runde ändert nichts: ersetzungen ist leer und email_neu null."
)


def anwenden(context):
    """Die Ersetzungen der Korrekturrunde anwenden, die E-Mail übernehmen.

    Jedes ``alt`` steht genau einmal wörtlich in genau einem Platz, kein
    ``neu`` enthält doppelte geschweifte Klammern, und kein Platz wird
    leer. Sind ``ersetzungen`` leer und ist ``email_neu`` ``None``,
    ändert die Runde nichts. In beiden Fällen gibt es Befunde, Plätze
    und E-Mail bleiben unverändert, und der Lauf geht ohne neue Runde an
    die Rolle der Runde zurück.

    Ohne Befund ersetzt es nur ``alt`` durch ``neu``; alles andere
    bleibt wortgleich. ``email`` ist danach ``email_neu``, wenn die
    Runde eines liefert, sonst die geltende E-Mail; ``email_neu`` prüft
    erst die Ablage des Briefs.
    """
    daten = context.inputs
    plaetze, email = daten["plaetze"], daten["email"]
    email_neu = daten["email_neu"]
    if not daten["ersetzungen"] and email_neu is None:
        gefunden, ersetzt = [KEINE_AENDERUNG], plaetze
    else:
        gefunden, ersetzt = ersetzen(plaetze, daten["ersetzungen"])
    if gefunden:
        ereignis = _korrekturrolle(daten["runde"], daten["korrekturrunden"])
        return {
            "event": ereignis, "plaetze": plaetze, "email": email,
            "ersetzung_befunde": gefunden,
        }
    return {
        "event": "done", "plaetze": ersetzt,
        "email": email if email_neu is None else email_neu,
        "ersetzung_befunde": [],
    }


def ersetzen(plaetze, ersetzungen):
    """Befunde und die ersetzten Plätze; mit Befund ``plaetze``."""
    gefunden = []
    for nummer, ersetzung in enumerate(ersetzungen, 1):
        alt, neu = ersetzung["alt"], ersetzung["neu"]
        anzahl = sum(text.count(alt) for text in plaetze.values())
        if anzahl != 1:
            gefunden.append(
                f"Ersetzung {nummer}: alt steht {anzahl}-mal statt genau "
                f"einmal wörtlich in den Plätzen: {alt}"
            )
        if "{{" in neu or "}}" in neu:
            gefunden.append(
                f"Ersetzung {nummer}: neu enthält doppelte geschweifte "
                "Klammern."
            )
    if gefunden:
        return gefunden, plaetze
    ersetzt = dict(plaetze)
    for nummer, ersetzung in enumerate(ersetzungen, 1):
        alt, neu = ersetzung["alt"], ersetzung["neu"]
        treffer = [p for p, text in ersetzt.items() if alt in text]
        if len(treffer) != 1 or ersetzt[treffer[0]].count(alt) != 1:
            # Eine frühere Ersetzung hat alt geändert oder verdoppelt.
            gefunden.append(
                f"Ersetzung {nummer}: alt überschneidet sich mit einer "
                f"anderen Ersetzung: {alt}"
            )
            continue
        ersetzt[treffer[0]] = ersetzt[treffer[0]].replace(alt, neu, 1)
    gefunden += [
        f"Nach den Ersetzungen wäre Platz {platz} leer."
        for platz, text in ersetzt.items()
        if not text.strip()
    ]
    if gefunden:
        return gefunden, plaetze
    return [], ersetzt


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


def __getattr__(name):
    """``BLOCKS`` und ``PLUG`` aus ``blocks``, erst bei Bedarf.

    ki-dev sucht den Plug am Ops-Paket; der Import von ``blocks`` hier
    bleibt lokal und gerichtet: ``blocks`` importiert dieses Paket nicht.
    """
    if name not in ("BLOCKS", "PLUG"):
        raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
    from . import blocks

    return getattr(blocks, name)
