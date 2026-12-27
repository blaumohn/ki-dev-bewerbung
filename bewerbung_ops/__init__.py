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
    karten_ohne_sprache,
)
from .blind_read import evaluate_blind_read as evaluate_blind_read
from .concerns import check_concerns as check_concerns
from .confirmation import confirm_named as confirm_named
from .confirmation import release as release
from .corrections import KEINE_AENDERUNG as KEINE_AENDERUNG
from .corrections import anwenden as anwenden
from .email import email_befunde, email_text, given_title
from .evidence import befunde
from .findings import REVIEWER, sent
from .findings_op import collect_findings as collect_findings

# Op der Datei bewerbung.toml; liegt in inputs, die Anbindung sucht sie hier.
from .inputs import lesen as lesen
from .inputs import lesen_mit_previous as lesen_mit_previous
from .letter_check import evaluate_letter_check as evaluate_letter_check
from .letter_check import letter_check_reset
from .letter_check import letter_gate as letter_gate

# Ops der Datei letter_reading.toml (rat lesung).
from .letter_reading import read_letter as read_letter
from .letter_reading import report_readings as report_readings
from .phrases import phrase_findings
from .pre_questions import check_suggestions as check_suggestions
from .pre_questions import question_gate as question_gate
from .pre_questions import store_answers as store_answers
from .previous import check_letter_sheet, event_after_selection
from .previous import load_previous as load_previous
from .questions import answer_questions as answer_questions
from .questions import check_questions as check_questions
from .resume_changes import check_changes
from .routing import route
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
from .translation import (
    CARD,
    covers,
    language_quote_findings,
    letter_blocks,
    letter_sheets,
    needed,
    require_translator,
)
from .translation import check_translation as check_translation
from .wording_reads import check_readings as check_readings
from .wording_record import record_wordings as record_wordings
from .wordings import check_wordings as check_wordings
from .wordings import store_wordings as store_wordings


def auswahl_ablegen(context):
    """Auswahl prüfen; nur ohne Befund Fassung und Vorschlag ablegen.

    Jeder Beleg muss in der gebauten Fassung liegen oder eine Projektdatei
    aus ``projects`` wörtlich zitieren. Ist ein Schema eingestellt, ist jeder Verstoß der gebauten Fassung ein Befund. Das
    Schema kommt nur aus den Laufdaten; liegt im Arbeitsordner ein
    Schema, die Laufdaten haben aber keines, hält der Lauf, statt ohne
    Prüfung abzulegen.

    Die Sprache der Bewerbung bestimmt ``laufsprache``; Fassung und Brief
    entstehen nur in ihr; ein Bogen einer anderen Sprache ist ein Befund
    (``bogen_sprache_befunde``).
    Änderungen am Lebenslauf prüft ``check_changes``; ihr Bericht geht als
    ``resume_changes`` an Prüfer und Freigabe.

    Fehlt der Sprache ein Text (``translation.needed``) und deckt keine
    geprüfte Übersetzung des Laufs (``translation``) genau diesen Bedarf,
    legt es nichts ab und fragt den Übersetzer (``translate``, Anfrage in
    ``translation_request``). Bis dahin prüft es mit der Quelle anstelle
    der Übersetzung. Übersetzt wird nur mit Fundstelle der Sprache in der
    Anzeige (``language_quote_findings``); bei ``korrektur`` wird
    ``language_quote`` leer, die nächste Antwort nennt es neu. Ohne Rolle
    ``uebersetzer`` im Profil hält es statt ``translate``
    (``require_translator``).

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
    gebaut = werte = uebersetzung = None
    gefunden, bericht, bedarf = [], [], {}
    if not zur_auswahl:
        zur_auswahl, changes, bericht = check_changes(
            quelle, daten["lebenslauf"], sprache, daten["confirmed_claims"],
            daten["projects"],
        )
    if not zur_auswahl:
        bedarf = needed(
            karten_ohne_sprache(quelle, basis, auswahl, sprache),
            daten["vorlage"], daten["bausteine"], daten["bogen"], sprache,
        )
        gefunden += language_quote_findings(
            bedarf, daten["language_quote"], daten["stelle"],
            daten["bewerbung"],
        )
        if covers(daten["translation"], bedarf, sprache):
            uebersetzung = daten["translation"]
        gebaut, werte = bauen_mit_werten(
            quelle, basis, auswahl, frei, sprache, changes,
            _kartentexte(bedarf, uebersetzung),
        )
        gefunden += _ausgabe_befunde(schema, gebaut)
    gefunden = [
        *befunde(daten["vorschlag"], quelle, daten["projects"], werte),
        *bogen_befunde(daten["vorlage"], daten["bogen"]),
        *bogen_sprache_befunde(daten["vorlage"], daten["bogen"], sprache),
        *gefunden, *zur_auswahl,
    ]
    if gefunden or (bedarf and uebersetzung is None):
        if not gefunden:
            require_translator(daten["bewerbung"])
        anfrage = None if gefunden else {"language": sprache, "entries": bedarf}
        return {
            "event": "korrektur" if gefunden else "translate",
            "auswahl_befunde": gefunden,
            "fassung": None, "runde": 0, "sprache": sprache,
            "resume_changes": [], "job_title": None,
            # Ob der Brief bleibt, entscheidet erst eine gültige Auswahl.
            **letter_check_reset(daten["letter_changes"], keeps_letter=True),
            **_uebersetzung_aus(None, anfrage),
            "language_quote": None if gefunden else daten["language_quote"],
        }
    schreiben(context.workdir, daten["vorschlag"], None, gebaut)
    ereignis = event_after_selection(daten)
    return {
        "event": ereignis, "auswahl_befunde": [],
        "fassung": gebaut,
        "runde": 0, "sprache": sprache, "resume_changes": bericht,
        "job_title": given_title(daten["bewerbung"]),
        **letter_check_reset(
            daten["letter_changes"], keeps_letter=ereignis == "keep_letter"
        ),
        **_uebersetzung_aus(uebersetzung, None),
        "language_quote": daten["language_quote"],
    }


def _kartentexte(bedarf, uebersetzung):
    """Text je Karte ohne Sprache: übersetzt, sonst zum Prüfen die Quelle."""
    eintraege, feld = (
        (bedarf, "source") if uebersetzung is None
        else (uebersetzung["entries"], "text")
    )
    return {
        verweis: eintrag[feld] for verweis, eintrag in eintraege.items()
        if eintrag["kind"] == CARD
    }


def _uebersetzung_aus(uebersetzung, anfrage):
    """Geltende Übersetzung und Anfrage; der Zähler beginnt bei 0."""
    return {
        "translation": uebersetzung, "translation_request": anfrage,
        "translation_rejections": 0,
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
    Plätzen und aus der Sprache der Bewerbung; Bogen und Bausteine einer
    Übersetzung (``translation``) gehen vor; danach die Felder der
    Bewerbung: den Titel aus ``bewerbung``, das Datum von heute nach dem
    Eintrag der Sprache in ``sprachen``.

    Jeder Brief, auch einer mit Befund, erledigt den Befund zur Höchstzahl
    der Fragen: ``question_findings`` wird danach leer.
    """
    daten = context.inputs
    boegen = letter_sheets(daten["vorlage"], daten["translation"])
    name, email = daten["bogen"], daten["email"]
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
        anschreiben,
        letter_blocks(daten["bausteine"], sprache, daten["translation"]),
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
    zum Brief (Ereignis ``gemerkt``). Bis zur nächsten Auswahl streicht
    eine Korrektur nach Einwänden und Alarmen dann keinen Satz ersatzlos
    (``after_letter_hint``). Ohne Bogen gibt es keinen Brief zu ändern: Es legt nichts ab, lässt ``runde``
    und ``hinweise`` unverändert (die Hinweise stehen in der Datei, auch
    wenn die Laufdaten noch keine haben) und meldet in ``hint_findings``
    (Ereignis ``no_letter``).
    """
    daten = context.inputs
    if daten["bogen"] is None:
        return {
            "event": "no_letter", "hinweise": hinweise_lesen(context.workdir),
            "runde": daten["runde"], "hint_findings": [KEIN_BRIEF_HINWEIS],
            **letter_check_reset(daten["letter_changes"]),
        }
    gesammelt = hinweise_merken(context.workdir, daten["hinweis"])
    return {
        "event": "gemerkt", "hinweise": gesammelt, "runde": 0,
        "hint_findings": [], **letter_check_reset(daten["letter_changes"]),
        "after_letter_hint": True,
    }


def auswerten(context):
    """Die Befunde des Prüfers leiten (``route``): ohne Befund ``ok``.

    Unbelegte Aussagen halten hier nicht an; sie bleiben in den Laufdaten
    bis zur Freigabe.
    """
    daten = context.inputs
    routing = route(
        daten["befunde"], daten["bogen"], daten["runde"],
        daten["korrekturrunden"],
    )
    # Befunde zur Auswahl beginnen mit der nächsten Auswahl neu.
    gesendet = [] if routing["event"] == "zur_auswahl" else routing[
        "brief_befunde"
    ]
    return {
        **routing, "sent_to_correction": sent(
            daten["sent_to_correction"], REVIEWER, gesendet
        ),
    }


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
