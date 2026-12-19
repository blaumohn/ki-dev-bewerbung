"""Ablauffunktionen des Pakets bewerbung; die Kontextblöcke liegen in blocks."""

from datetime import date

from .anschreiben import (
    bausteine_einsetzen,
    bogen_befunde,
    bogen_sprache_befunde,
    felder_einsetzen,
    plaetze_befunde,
    zusammensetzen,
)
from .auswahl import (
    auswahl_befunde,
    bauen_mit_werten,
)
from .blind_read import evaluate_blind_read as evaluate_blind_read
from .confirmation import decide as decide
from .email import email_befunde, email_text, given_title
from .evidence import befunde

# Op der Datei bewerbung.toml; liegt in inputs, die Anbindung sucht sie hier.
from .inputs import lesen as lesen
from .inputs import lesen_mit_previous as lesen_mit_previous
from .letter_check import evaluate_letter_check as evaluate_letter_check
from .letter_check import letter_check_reset
from .letter_check import letter_gate as letter_gate
from .phrases import phrase_findings
from .previous import check_letter_sheet, event_after_selection
from .previous import load_previous as load_previous
from .questions import answer_questions as answer_questions
from .questions import check_questions as check_questions
from .resume_changes import check_changes
from .routing import korrekturrolle, route
from .schema import (
    beschreiben,
    eingestellt,
    pruefer,
    verstoesse,
)
from .sprachen import datum, laufsprache
from .store import (
    anschreiben_schreiben,
    email_schreiben,
    hinweise_lesen,
    hinweise_merken,
    schreiben,
)


def auswahl_ablegen(context):
    """Auswahl prüfen; nur ohne Befund Fassung und Vorschlag ablegen.

    Jeder Beleg muss in der gebauten Fassung liegen. Ist ein Schema
    eingestellt, ist jeder Verstoß der gebauten Fassung ein Befund. Das
    Schema kommt nur aus den Laufdaten; liegt im Arbeitsordner ein
    Schema, die Laufdaten haben aber keines, hält der Lauf, statt ohne
    Prüfung abzulegen.

    Die Sprache der Bewerbung bestimmt ``laufsprache``; Fassung und Brief
    entstehen nur in ihr; ein Bogen einer anderen Sprache ist ein Befund
    (``bogen_sprache_befunde``).
    Änderungen am Lebenslauf prüft ``check_changes``; ihr Bericht geht als
    ``resume_changes`` an Prüfer und Freigabe.

    Die gebaute Fassung geht als ``fassung`` an Schreiber und Prüfer.
    Ein altes ``ausgabe/anschreiben.md`` entfällt; ohne Bogen
    (``ohne_brief``) gibt es keinen Brief, sonst schreibt ihn der
    Schreiber neu. Der Zähler der Korrekturrunden (``runde``) und der
    der Fragenliste zum Brief beginnen wieder bei 0.
    Behält der Lauf seinen Brief zum gewählten Bogen, ist das Ereignis
    ``keep_letter`` (``event_after_selection``). Wählt die Auswahl dann
    keinen Bogen, hält der Lauf, bevor er etwas ändert.
    """
    daten = context.inputs
    schema = daten["lebenslauf_schema"]
    if schema is None and eingestellt(context.workdir):
        raise ValueError(
            "Der Startbefehl hat ein Schema eingestellt (eingabe/schema.txt "
            "oder eingabe/schema/), die Laufdaten enthalten aber keines; "
            "ohne Schema legt die Ablage nichts ab"
        )
    check_letter_sheet(daten)
    quelle = daten["lebenslauf_daten"]
    basis, auswahl, frei = (
        daten["lebenslauf"][t] for t in ("basis", "auswahl", "frei")
    )
    sprache = laufsprache(
        daten["bewerbung"], daten["sprache"], daten["sprachen"]
    )
    zur_auswahl = auswahl_befunde(quelle, basis, auswahl, frei, sprache)
    gebaut = werte = None
    gefunden, bericht = [], []
    if not zur_auswahl:
        zur_auswahl, changes, bericht = check_changes(
            quelle, daten["lebenslauf"], sprache, daten["confirmed_claims"]
        )
    if not zur_auswahl:
        gebaut, werte = bauen_mit_werten(
            quelle, basis, auswahl, frei, sprache, changes
        )
        gefunden += _ausgabe_befunde(schema, gebaut)
    gefunden = [
        *befunde(daten["vorschlag"], quelle, werte),
        *bogen_befunde(daten["vorlage"], daten["bogen"]),
        *bogen_sprache_befunde(daten["vorlage"], daten["bogen"], sprache),
        *gefunden, *zur_auswahl,
    ]
    if gefunden:
        return {
            "event": "korrektur", "auswahl_befunde": gefunden,
            "fassung": None, "runde": 0, "sprache": sprache,
            "resume_changes": [], "job_title": None, **letter_check_reset(),
        }
    schreiben(context.workdir, daten["vorschlag"], None, gebaut)
    return {
        "event": event_after_selection(daten), "auswahl_befunde": [],
        "fassung": gebaut,
        "runde": 0, "sprache": sprache, "resume_changes": bericht,
        "job_title": given_title(daten["bewerbung"]),
        **letter_check_reset(),
    }


def _title_sources(bewerbung, confirmed):
    title = given_title(bewerbung)
    return [*confirmed, *([] if title is None else [title])]


def brief_ablegen(context):
    """Plätze, E-Mail und Floskeln prüfen; nur ohne Befund ablegen.

    Erst die Plätze, danach die E-Mail gegen die Stelle. Jeder Befund
    geht in ``brief_befunde`` an den Schreiber, und nichts wird
    geschrieben. Nur ohne solche Befunde prüft es die gefüllten Plätze
    auf Floskeln der Sprache der Bewerbung (``floskeln``; ohne
    Sprachordner gibt es keine). Ein Treffer geht über ``route`` mit dem
    Rundenzähler als ``ueberarbeiten`` oder ``nachbessern`` in die
    Korrekturrunde, der Schreiber schreibt den Brief nicht neu. Ohne
    Befund entstehen ``ausgabe/anschreiben.md`` und
    ``ausgabe/email.md``; schließt die Antwort E-Mail aus, entfällt
    ``email.md``, auch die eines früheren Durchgangs.

    Die Bausteine setzt die Ablage nur aus den Laufdaten ein, nach den
    Plätzen und aus der Sprache der Bewerbung; danach die Felder der
    Bewerbung: den Titel aus ``bewerbung``, das Datum von heute nach dem
    Eintrag der Sprache in ``sprachen``.

    Jeder Brief, auch einer mit Befund, erledigt den Befund zur Höchstzahl
    der Fragen: ``question_findings`` wird danach leer.
    """
    daten = context.inputs
    boegen, name = daten["vorlage"], daten["bogen"]
    email = daten["email"]
    gefunden = [
        *plaetze_befunde(boegen, name, daten["plaetze"]),
        *email_befunde(
            daten["stelle"], email,
            _title_sources(daten["bewerbung"], daten["confirmed_claims"]),
        ),
    ]
    if gefunden:
        return {
            "event": "korrektur", "brief_befunde": gefunden,
            "brief_bogen": name, "question_findings": [],
            "runde": daten["runde"],
        }
    sprache = daten["sprache"]
    floskeln = phrase_findings(
        daten["plaetze"], daten["floskeln"].get(sprache, []),
    )
    if floskeln:
        return _floskel_runde(floskeln, daten)
    anschreiben = zusammensetzen(
        boegen, {"bogen": name, "plaetze": daten["plaetze"]}
    )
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
    return {
        "event": "done", "brief_befunde": [], "brief_bogen": name,
        "question_findings": [], "runde": daten["runde"],
    }


def _floskel_runde(floskeln, daten):
    """Treffer in die Korrekturrunde: Rolle und Zähler wie beim Prüfer."""
    leitung = route(
        [{"ziel": "brief", "befund": befund} for befund in floskeln],
        daten["bogen"], daten["runde"], daten["korrekturrunden"],
    )
    return {
        "event": leitung["event"], "brief_befunde": leitung["brief_befunde"],
        "brief_bogen": daten["bogen"], "question_findings": [],
        "runde": leitung["runde"],
    }


def _feldwerte(daten, sprache, heute):
    """Text je Feld der Bewerbung, erst bei Bedarf aus den Laufdaten."""

    def wert(name):
        if name == "titel":
            if daten["bewerbung"] is None:
                raise ValueError(
                    "{{bewerbung.titel}} ohne Titel in den Laufdaten"
                )
            return daten["bewerbung"]["titel"]
        return datum(daten["sprachen"][sprache], heute)

    return wert


def merken(context):
    """Neuen Hinweis an ``ausgabe/hinweise.yaml`` anhängen.

    Liefert alle Hinweise der Datei, ältester zuerst.
    """
    gesammelt = hinweise_merken(context.workdir, context.inputs["hinweis"])
    return {"hinweise": gesammelt, "hint_findings": []}


KEIN_BRIEF_HINWEIS = (
    "brief_aendern: Es gibt kein Anschreiben, der Hinweis wurde nicht "
    "abgelegt. Mit aendern geht der Hinweis an die Auswahl."
)


def remember_letter_hint(context):
    """Hinweis nur zum Brief ablegen, ohne die Auswahl zu wiederholen.

    Mit Bogen legt es den Hinweis wie ``merken`` ab, gibt alle Hinweise
    weiter und setzt den Zähler der Korrekturrunden auf 0: Er beginnt
    sonst nur mit einer Auswahl neu, ebenso der Zähler der Fragenliste
    zum Brief (Ereignis ``gemerkt``). Ohne Bogen
    gibt es keinen Brief zu ändern: Es legt nichts ab, lässt ``runde``
    und ``hinweise`` unverändert (die Hinweise stehen in der Datei, auch
    wenn die Laufdaten noch keine haben) und meldet in ``hint_findings``
    (Ereignis ``no_letter``).
    """
    daten = context.inputs
    if daten["bogen"] is None:
        return {
            "event": "no_letter", "hinweise": hinweise_lesen(context.workdir),
            "runde": daten["runde"], "hint_findings": [KEIN_BRIEF_HINWEIS],
            **letter_check_reset(),
        }
    gesammelt = hinweise_merken(context.workdir, daten["hinweis"])
    return {
        "event": "gemerkt", "hinweise": gesammelt, "runde": 0,
        "hint_findings": [], **letter_check_reset(),
    }


def auswerten(context):
    """Nach den Befunden des Prüfers entscheiden: ohne Befund ``ok``.

    Meldet der Prüfer unbelegte Aussagen (``unsupported``), ist das
    Ereignis ``unsupported``: Der Lauf fragt den Menschen, ohne eine
    Runde zu zählen; die übrigen Befunde leitet erst ``decide``. Sonst
    leitet ``route`` die Befunde.
    """
    daten = context.inputs
    if daten["unsupported"]:
        return {
            "event": "unsupported", "auswahl_befunde": [],
            "brief_befunde": [], "runde": daten["runde"],
            "unsupported": daten["unsupported"],
        }
    leitung = route(
        daten["befunde"], daten["bogen"], daten["runde"],
        daten["korrekturrunden"],
    )
    return {**leitung, "unsupported": []}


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
        ereignis = korrekturrolle(daten["runde"], daten["korrekturrunden"])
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


def _ausgabe_befunde(schema, gebaut):
    if schema is None:
        return []
    return [
        "Die gebaute Fassung (ausgabe/lebenslauf.yaml) verletzt das "
        f"Schema {beschreiben(*verstoss)}."
        for verstoss in verstoesse(pruefer(schema), gebaut)
    ]


def __getattr__(name):
    """``BLOCKS`` und ``PLUG`` aus ``blocks``, erst bei Bedarf.

    ki-dev sucht den Plug am Ops-Paket; der Import von ``blocks`` hier
    bleibt lokal und gerichtet: ``blocks`` importiert dieses Paket nicht.
    """
    if name not in ("BLOCKS", "PLUG"):
        raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
    from . import blocks

    return getattr(blocks, name)
