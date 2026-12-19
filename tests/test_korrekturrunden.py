"""Korrekturrunden: Ersetzungen, Rollentexte und Übergaben."""

import json
import re
import tomllib

import pytest
from ablauf_beispiele import (
    ERSTER,
    MEHRBOEGEN,
    _aendere,
    _befund,
    _gemischt,
    _hinweisblock,
    _wege,
)
from ablauf_hilfen import (
    ABLAUF,
    KORREKTUR_TEXT,
    OHNE_BEFUND,
    PRUEFER_TEXT,
    ROLLENTEXT,
    SCHREIBER_TEXT,
    _abgelegt,
    _antwort,
    _brief,
    _pruefung,
)

from bewerbung_ops.anschreiben import plaetze


@pytest.mark.parametrize(
    "inhalt",
    [f'{{"korrekturrunden": {wert}, "confirmed_file": "/c/0001.yaml"}}'
     for wert in ("-1", "1.5", "true", '"1"')]
    + ["{}", '{"korrekturrunden": 1, "confirmed_file": "/c", "x": 2}',
       "kein json"],
    ids=["negativ", "bruch", "wahr", "text", "fehlt", "fremd", "kein-json"],
)
def test_ungueltige_ablauf_json_haelt_vor_dem_ersten_aufruf(fall, inhalt):
    (fall.ordner / "eingabe" / "ablauf.json").write_text(inhalt, "utf-8")

    status = fall.starte(_antwort())

    assert (status["status"], status["state"]) == ("stopped", "einlesen")
    assert "eingabe/ablauf.json" in json.dumps(status, ensure_ascii=False)
    assert fall.uebergaben() == []


def test_befund_zur_auswahl_geht_nicht_zum_schreiber(fall):
    befund = "Freier Text: „Freier Text.“ ist unbelegt."

    status = fall.starte(
        _antwort(), _antwort("Zweite Auswahl."),
        pruefer=(_befund("auswahl", befund), OHNE_BEFUND),
    )

    assert status["state"] == "freigabe"
    _, zweite = fall.uebergaben()
    assert f"## Befunde zur letzten Auswahl\n\n- {befund}" in zweite
    for uebergabe in fall.uebergaben(SCHREIBER_TEXT):
        assert befund not in uebergabe
        assert "## Befunde zum letzten Brief" not in uebergabe
    assert ("auswertung", "zur_auswahl", "auswahl") in _wege(fall)
    assert ("auswertung", "ueberarbeiten", "ueberarbeitung") \
        not in _wege(fall)


@pytest.mark.parametrize(
    ("plaetze", "befund"),
    [
        ({"stelle": "x", "erfahrung": "x"},
         "Platz bezug im Bogen anschreiben ist nicht gefüllt"),
        ({**_brief()["plaetze"], "fax": "x"},
         "Platz fax ist kein Platz des Bogens"),
        ({**_brief()["plaetze"], "bezug": "{{kontakt.fax}}"},
         "Platz bezug enthält doppelte geschweifte Klammern"),
    ],
    ids=["platz-fehlt", "platz-fremd", "klammern"],
)
def test_befund_zu_den_plaetzen_geht_an_den_schreiber(fall, plaetze, befund):
    status = fall.starte(
        _antwort(), schreiber=(_brief(plaetze), _brief(text="Behoben.")),
    )

    assert status["state"] == "freigabe"
    erste, zweite = fall.uebergaben(SCHREIBER_TEXT)
    assert befund not in erste
    assert befund in zweite
    assert "Behoben." in _abgelegt(fall)[1]
    (pruefung,) = fall.uebergaben(PRUEFER_TEXT)
    assert "Behoben." in pruefung


def test_aendern_zeigt_auswahl_und_schreiber_hinweis_und_letzte_antwort(
    gross,
):
    erste = _antwort("Erste Auswahl.")
    gross.starte(
        erste, _antwort("Zweite Auswahl."),
        schreiber=(_brief(text="Erster Brief."), _brief(text="Zweiter.")),
        pruefer=(OHNE_BEFUND,) * 2,
    )

    status = _aendere(gross, ERSTER)

    assert status["state"] == "freigabe"
    assert ("hinweise", "gemerkt", "auswahl") in _wege(gross)
    vorher, nachher = gross.uebergaben()
    assert "## Hinweis des Menschen" not in vorher
    assert ERSTER in _hinweisblock(nachher)
    letzte = nachher.partition("## Deine letzte Auswahl")[2]
    assert "Erste Auswahl." in letzte
    assert "anschreiben" in letzte
    brief_vorher, brief_nachher = gross.uebergaben(SCHREIBER_TEXT)
    assert "## Dein letzter Brief" not in brief_vorher
    assert ERSTER in _hinweisblock(brief_nachher)
    assert "Erster Brief." in brief_nachher.partition(
        "## Dein letzter Brief"
    )[2]
    for pruefung in gross.uebergaben(PRUEFER_TEXT):
        assert ERSTER not in pruefung
    assert "Zweiter." in _abgelegt(gross)[1]
    assert gross.antworte("freigeben")["state"] == "finished"


def _abschnitt(text, marke):
    return text.partition(marke)[2].partition("\n\n")[0]


def test_auftrag_des_schreibers_nennt_zweck_leser_und_mass():
    auftrag = " ".join(_abschnitt(SCHREIBER_TEXT, "Auftrag:").split())
    saetze = [s for s in re.split(r"(?<=[.!?])\s+", auftrag) if s.strip()]

    assert 1 <= len(saetze) <= 5
    for teil in ("in einer Minute", "HR-Leser", "stärksten Belege",
                 "Der erste Satz nach dem Bezug ist ein eigener Beleg"):
        assert teil in auftrag, teil
    for teil in ("ohne Zeitspannen", "Grund aus der Passung"):
        assert teil not in " ".join(SCHREIBER_TEXT.split()), teil
    assert "Form:" in SCHREIBER_TEXT


def test_schreiber_schliesst_mangel_und_sprachniveau_aus():
    text = " ".join(SCHREIBER_TEXT.split())

    assert (
        "Fehlende Pflichtanforderungen und das Sprachniveau stehen nicht "
        "im Brief."
    ) in text
    assert "Tatsachen über die Person nimmst du nur aus der gebauten " \
        "Fassung und den Belegen" in text


def test_pruefer_erlaubt_passung_und_prueft_tatsachen():
    text = " ".join(PRUEFER_TEXT.split())

    for teil in (
        "Die Passung als Folgerung aus Belegen und Stelle ist kein Befund",
        ("Prüfe jede Tatsache über die Person im Anschreiben und in den "
         "freien Texten gegen die gebaute Fassung und die Belege."),
        "ein Befund mit ziel brief",
        "Prüfe keinen Stil.",
        '{"event": "done", "befunde": [], "unsupported": []}',
    ):
        assert teil in text, teil
    assert set(re.findall(r'"event": "(\w+)"', text)) == {"done"}


def test_rollentexte_nennen_bausteine_und_felder():
    auswahl = " ".join(ROLLENTEXT.split())
    for teil in ("<sprache>/<name>", "de/web",
                 "aus dem Ordner der Sprache der Bewerbung",
                 "{{frei.NAME}}", "null", "höchstens fünf Belege"):
        assert teil in auswahl, teil
    schreiber = " ".join(SCHREIBER_TEXT.split())
    for teil in ("{{baustein.kopf}}", "{{bewerbung.titel}}",
                 "{{bewerbung.datum}}", "das Programm setzt sie ein",
                 "plaetze", "April 2021"):
        assert teil in schreiber, teil
    pruefer = " ".join(PRUEFER_TEXT.split())
    assert "{{baustein.kopf}} gilt nicht als unbelegt" in pruefer
    assert (
        "{{bewerbung.titel}} und {{bewerbung.datum}} gelten nicht als "
        "unbelegt; das Programm setzt sie ein"
    ) in pruefer


def _mit_bogen(antwort, name):
    """Antwort der Auswahl mit dem Bogen ``name`` aus beispiele/mehrere."""
    return {
        **antwort,
        "anschreiben": {
            "bogen": name,
            "plaetze": dict.fromkeys(plaetze(MEHRBOEGEN[name]), "Text."),
        },
    }


def _brief_zu(name, text):
    return _brief(dict.fromkeys(plaetze(MEHRBOEGEN[name]), text))


@pytest.mark.parametrize(
    ("zweiter_bogen", "mitgegeben"),
    [("de/web", True), ("en/web", False)],
    ids=["gleicher-bogen", "anderer-bogen"],
)
def test_mischfall_gibt_brief_befunde_nur_zum_gleichen_bogen(
    mehrere, zweiter_bogen, mitgegeben,
):
    fall = mehrere
    zur_auswahl = "Freier Text: „Freier Text.“ ist unbelegt."
    zum_brief = "„Leitete zehn Teams“ fehlt."
    gemischt = _pruefung(
        {"ziel": "auswahl", "befund": zur_auswahl},
        {"ziel": "brief", "befund": zum_brief},
    )

    status = fall.starte(
        _gemischt(), _mit_bogen(_gemischt(), zweiter_bogen),
        schreiber=(
            _brief_zu("de/web", "Leitete zehn Teams."),
            _brief_zu(zweiter_bogen, "Neu."),
        ),
        pruefer=(gemischt, OHNE_BEFUND),
    )

    assert status["state"] == "freigabe"
    assert ("auswertung", "zur_auswahl", "auswahl") in _wege(fall)
    _, zweite = fall.uebergaben()
    assert f"- {zur_auswahl}" in zweite
    vorher, nachher = fall.uebergaben(SCHREIBER_TEXT)
    assert f"## Bogen {zweiter_bogen}" in nachher
    rest = nachher.removeprefix(vorher.rstrip())
    for text in (
        f"## Befunde zum letzten Brief\n\n- {zum_brief}",
        "## Dein letzter Brief",
        "Leitete zehn Teams.",
    ):
        assert (text in nachher) is mitgegeben, text
    if mitgegeben:
        assert "Leitete zehn Teams." in rest.partition(
            "## Dein letzter Brief"
        )[2]
    assert "Neu." in (fall.ausgabe / "anschreiben.md").read_text("utf-8")


def test_nach_hinweis_sieht_der_schreiber_letzten_brief_auch_zu_anderem_bogen(
    mehrere,
):
    fall = mehrere
    fall.starte(
        _gemischt(), _mit_bogen(_gemischt(), "en/web"),
        schreiber=(
            _brief_zu("de/web", "Erster Brief."), _brief_zu("en/web", "Neu."),
        ),
        pruefer=(OHNE_BEFUND,) * 2,
    )

    status = _aendere(fall, ERSTER)

    assert status["state"] == "freigabe"
    vorher, nachher = fall.uebergaben(SCHREIBER_TEXT)
    assert "## Bogen de/web" in vorher
    assert "## Bogen en/web" in nachher
    assert ERSTER in _hinweisblock(nachher)
    assert "Erster Brief." in nachher.partition("## Dein letzter Brief")[2]
    assert "## Befunde zum letzten Brief" not in nachher
    assert "Neu." in (fall.ausgabe / "anschreiben.md").read_text("utf-8")


def test_mischfall_nach_hinweis_schreibt_frisch_zum_anderen_bogen(mehrere):
    fall = mehrere
    zum_brief = "„Leitete zehn Teams“ fehlt."
    gemischt = _pruefung(
        {"ziel": "auswahl", "befund": "Freier Text ist unbelegt."},
        {"ziel": "brief", "befund": zum_brief},
    )
    fall.starte(
        _gemischt(), _gemischt(), _mit_bogen(_gemischt(), "en/web"),
        schreiber=(
            _brief_zu("de/web", "Erster Brief."),
            _brief_zu("de/web", "Leitete zehn Teams."),
            _brief_zu("en/web", "Neu."),
        ),
        pruefer=(OHNE_BEFUND, gemischt, OHNE_BEFUND),
    )

    status = _aendere(fall, ERSTER)

    assert status["state"] == "freigabe"
    assert ("auswertung", "zur_auswahl", "auswahl") in _wege(fall)
    _, nach_hinweis, nach_mischfall = fall.uebergaben(SCHREIBER_TEXT)
    assert "Erster Brief." in nach_hinweis.partition(
        "## Dein letzter Brief"
    )[2]
    assert "## Bogen en/web" in nach_mischfall
    assert ERSTER in _hinweisblock(nach_mischfall)
    for text in (
        "## Dein letzter Brief", "Leitete zehn Teams.", "Erster Brief.",
        "## Befunde zum letzten Brief", zum_brief,
    ):
        assert text not in nach_mischfall, text
    assert "Neu." in (fall.ausgabe / "anschreiben.md").read_text("utf-8")


def test_korrekturtext_verlangt_nur_beanstandete_saetze_und_ersetzungen():
    auftrag = " ".join(_abschnitt(KORREKTUR_TEXT, "Auftrag:").split())
    saetze = [s for s in re.split(r"(?<=[.!?])\s+", auftrag) if s.strip()]
    text = " ".join(KORREKTUR_TEXT.split())

    assert 1 <= len(saetze) <= 3
    for teil in ("Ändere nur die Sätze, die die Befunde unten beanstanden",
                 "Schreibe den Brief nicht neu", "erfinde nichts",
                 "Antworte nur mit Ersetzungen, email_neu und kept."):
        assert teil in auftrag, teil
    assert (
        '{"event": "done", "ersetzungen": [{"alt": "…", "neu": "…"}], '
        '"email_neu": null, "kept": []}'
    ) in text
    assert "plaetze" not in text
    assert set(re.findall(r'"(\w+)":', text)) == {
        "event", "ersetzungen", "alt", "neu", "email_neu", "kept",
    }
    ablauf = tomllib.loads(ABLAUF.read_text("utf-8"))
    for zustand in ablauf["state"]:
        if zustand["id"] in ("ueberarbeitung", "nachbesserung"):
            assert zustand["operation"][0]["template"] == "korrektur"
            assert zustand["answer_schema"]["required"] == [
                "ersetzungen", "email_neu", "kept",
            ]
            assert zustand["answer_schema"]["properties"]["ersetzungen"][
                "minItems"] == 0
    schreiber = " ".join(SCHREIBER_TEXT.split())
    assert ("Den ganzen Brief schreibst du nur in der ersten Näherung und "
            "nach einem Hinweis; Korrekturen nach der Prüfung laufen über "
            "ersetzungen.") in schreiber
