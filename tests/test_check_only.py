"""previous.json mit entry: Wege im Ablauf und Zuordnung Brief zu Plätzen."""

import json

import pytest
from ablauf_beispiele import ERSTER, _befund, _wege
from ablauf_hilfen import (
    OHNE_ALARM,
    OHNE_BEFUND,
    OHNE_EINDRUCK,
    ROLLENTEXT,
    SCHREIBER_TEXT,
    _antwort,
    _brief,
    _pruefung,
)
from test_previous import ALTER_BRIEF, _previous, _starte

from bewerbung_ops.anschreiben import brief_zuordnen
from bewerbung_ops.previous import check_letter_sheet, event_after_selection

# Zweimal durch die Kontrollen: vor und nach dem Hinweis an der Freigabe.
ZWEIMAL = {
    "pruefer": (OHNE_BEFUND,) * 2, "letter_checker": OHNE_ALARM * 2,
    "blind_reader": OHNE_EINDRUCK * 2,
}

NUMMER = {"number": "0001"}


def _nur_pruefen(**geaendert):
    previous = _previous(entry=NUMMER, **geaendert)
    del previous["hinweis"]
    return previous


def _veraltet():
    """Die alte Auswahl passt nicht mehr zu den Lebenslauf-Daten."""
    return _nur_pruefen(vorschlag=_antwort(wert=7)["vorschlag"])


def _anschreiben(fall):
    return (fall.ausgabe / "anschreiben.md").read_text("utf-8")


def _mit_hinweis(fall, ereignis):
    return fall.rufe(
        "resume", "lauf", "--answer",
        json.dumps({"event": ereignis, "hinweis": ERSTER}),
    )


def test_check_only_geht_ohne_schreiber_an_die_ablage_des_briefs(gross):
    status = _starte(gross, _nur_pruefen())

    assert status["state"] == "freigabe"
    assert status["usage"]["calls"] == 3
    assert gross.uebergaben(ROLLENTEXT) == []
    assert gross.uebergaben(SCHREIBER_TEXT) == []
    wege = _wege(gross)
    assert ("previous", "check_only", "auswahl_ablage") in wege
    assert ("auswahl_ablage", "keep_letter", "brief_ablage") in wege
    assert ALTER_BRIEF in _anschreiben(gross)
    assert not (gross.ausgabe / "hinweise.yaml").exists()


def test_neue_auswahl_mit_gleichem_bogen_behaelt_den_brief(gross):
    status = _starte(gross, _veraltet(), _antwort("Zweite Auswahl."))

    assert status["state"] == "freigabe"
    assert gross.uebergaben(SCHREIBER_TEXT) == []
    wege = _wege(gross)
    assert ("auswahl_ablage", "korrektur", "auswahl") in wege
    assert ("auswahl_ablage", "keep_letter", "brief_ablage") in wege
    assert ALTER_BRIEF in _anschreiben(gross)


def test_befund_des_pruefers_zur_auswahl_behaelt_den_brief(gross):
    status = _starte(
        gross, _nur_pruefen(), _antwort("Zweite Auswahl."),
        pruefer=(_befund("auswahl", "Beleg passt nicht."), OHNE_BEFUND),
    )

    assert status["state"] == "freigabe"
    assert ("auswertung", "zur_auswahl", "auswahl") in _wege(gross)
    assert gross.uebergaben(SCHREIBER_TEXT) == []
    assert ALTER_BRIEF in _anschreiben(gross)


def _zweiter_bogen(fall):
    """Legt den Bogen ``kurz`` dazu; liefert eine Auswahl mit ihm."""
    ordner = fall.ordner / "anschreiben"
    ordner.mkdir()
    (fall.ordner / "anschreiben.md").rename(ordner / "anschreiben.md")
    (ordner / "kurz.md").write_text("Kurz.\n\n{{frei.kern}}\n", "utf-8")
    return _antwort(anschreiben={"bogen": "kurz", "plaetze": {}})


KERN = (_brief(plaetze={"kern": "Neuer Kern."}),)


def test_neue_auswahl_mit_anderem_bogen_zeigt_dem_schreiber_den_brief(gross):
    andere = _zweiter_bogen(gross)

    status = _starte(gross, _veraltet(), andere, schreiber=KERN)

    assert status["state"] == "freigabe"
    assert ("question_gate", "skip_questions", "brief") in _wege(gross)
    (uebergabe,) = gross.uebergaben(SCHREIBER_TEXT)
    letzter = uebergabe.partition("## Dein letzter Brief")[2]
    assert ALTER_BRIEF in letzter
    assert "## E-Mail des Briefs" in uebergabe
    assert "Neuer Kern." in _anschreiben(gross)


def test_anderer_bogen_mit_befund_zum_brief_zeigt_brief_und_befund(gross):
    andere = _zweiter_bogen(gross)
    gemischt = _pruefung(
        {"ziel": "auswahl", "befund": "Beleg passt nicht."},
        {"ziel": "brief", "befund": "Satz zu lang."},
    )

    status = _starte(
        gross, _nur_pruefen(), andere, schreiber=KERN,
        pruefer=(gemischt, OHNE_BEFUND),
    )

    assert status["state"] == "freigabe"
    (uebergabe,) = gross.uebergaben(SCHREIBER_TEXT)
    assert ("question_gate", "skip_questions", "brief") in _wege(gross)
    assert "## Bogen kurz" in uebergabe
    befunde = uebergabe.partition("## Befunde zum letzten Brief")[2]
    assert "Satz zu lang." in befunde
    assert ALTER_BRIEF in uebergabe.partition("## Dein letzter Brief")[2]


def test_nach_check_only_ruft_brief_aendern_den_schreiber(gross):
    _starte(gross, _nur_pruefen(), **ZWEIMAL)

    status = _mit_hinweis(gross, "brief_aendern")

    assert status["state"] == "freigabe"
    (uebergabe,) = gross.uebergaben(SCHREIBER_TEXT)
    assert ERSTER in uebergabe


def test_nach_check_only_ruft_aendern_auswahl_und_schreiber(gross):
    _starte(gross, _nur_pruefen(), _antwort("Zweite Auswahl."), **ZWEIMAL)

    status = _mit_hinweis(gross, "aendern")

    assert status["state"] == "freigabe"
    assert ("question_gate", "skip_questions", "brief") in _wege(gross)
    (uebergabe,) = gross.uebergaben(SCHREIBER_TEXT)
    assert ALTER_BRIEF in uebergabe


@pytest.mark.parametrize(
    ("aenderung", "feld"),
    [
        ({"hinweis": ERSTER, "entry": NUMMER}, "entry schließt hinweis"),
        ({"select": True, "entry": NUMMER}, "entry schließt hinweis"),
        ({"entry": {}}, "entry.number: fehlt"),
        ({"entry": {**NUMMER, "letter": " ", "file": "b.md"}}, "entry.letter"),
        ({"entry": {**NUMMER, "letter": "Text."}}, "letter und file nur"),
        ({"entry": {**NUMMER, "zusatz": 1}}, "entry.zusatz: unbekanntes Feld"),
    ],
    ids=[
        "hinweis", "select", "ohne-nummer", "leerer-brief", "ohne-datei",
        "unbekanntes-feld",
    ],
)
def test_ungueltiger_entry_haelt_vor_dem_ersten_aufruf(gross, aenderung, feld):
    previous = _previous(**aenderung)
    if "hinweis" not in aenderung:
        del previous["hinweis"]

    status = _starte(gross, previous, schreiber=(_brief(),))

    assert status["usage"]["calls"] == 0
    assert feld in json.dumps(status, ensure_ascii=False)


BOEGEN = {"de/web": (
    "{{baustein.kopf}}\n\n# {{bewerbung.titel}}\n\n{{frei.a}}\n\n{{frei.b}}"
    "\n\n{{baustein.gruss}}\n"
)}
BAUSTEINE = {"de": {
    "kopf": "{{kontakt.name}}, {{bewerbung.datum}}\n",
    "gruss": "Gruß\n",
}}


def _zuordnen(text, boegen=BOEGEN, name="de/web"):
    return brief_zuordnen(boegen, name, BAUSTEINE, "Entwicklung", text)


def test_zuordnen_mit_bausteinen_titel_und_beliebigem_datum():
    text = (
        "{{kontakt.name}}, 3. März 2001\n\n# Entwicklung\n\nEins.\n\n"
        "Zwei.\n\nGruß"
    )

    assert _zuordnen(text) == {"a": "Eins.", "b": "Zwei."}


@pytest.mark.parametrize("a, b", [
    ("Eins.\n\nZwei.", "Drei."),
    ("Eins.", "Zwei.\n\nDrei."),
])
def test_zuordnen_meldet_aneinandergrenzende_plaetze_mit_mehreren_absaetzen(
    a, b,
):
    text = (
        f"{{{{kontakt.name}}}}, 1\n\n# Entwicklung\n\n{a}\n\n{b}\n\nGruß"
    )

    with pytest.raises(ValueError, match="Plätze a und b grenzen aneinander"):
        _zuordnen(text)


def test_zuordnen_liest_drei_aneinandergrenzende_plaetze_ohne_zuviel():
    boegen = {"x": "Anfang\n\n{{frei.a}}\n\n{{frei.b}}\n\n{{frei.c}}\n\nEnde"}

    text = "Anfang\n\nEins.\n\nZwei.\n\nDrei.\n\nEnde"
    assert _zuordnen(text, boegen, "x") == {
        "a": "Eins.", "b": "Zwei.", "c": "Drei.",
    }
    with pytest.raises(ValueError, match="Plätze a und b und c grenzen"):
        _zuordnen(text.replace("Drei.", "Drei.\n\nVier."), boegen, "x")


def test_zuordnen_liest_plaetze_mit_festem_text_dazwischen_wie_bisher():
    boegen = {"x": "{{frei.a}}\n\nDazwischen\n\n{{frei.b}}"}

    text = "Eins.\n\nZwei.\n\nDazwischen\n\nDrei.\n\nVier."
    assert _zuordnen(text, boegen, "x") == {
        "a": "Eins.\n\nZwei.", "b": "Drei.\n\nVier.",
    }


@pytest.mark.parametrize(
    "text",
    [
        "{{kontakt.name}}, 1\n2\n\n# Entwicklung\n\nA.\n\nB.\n\nGruß",
        "{{kontakt.name}}, 1\n\n# Anderes\n\nA.\n\nB.\n\nGruß",
        "{{kontakt.name}}, 1\n\n# Entwicklung\n\nA.\n\nGruß",
        "{{kontakt.name}}, 1\n\n# Entwicklung\n\nA.\n\nB.\n\nGruß\nNachsatz",
    ],
    ids=["datumszeile", "titel", "absatz-fehlt", "nachsatz"],
)
def test_zuordnen_weist_abweichenden_festen_text_ab(text):
    with pytest.raises(ValueError, match="passt nicht zum Bogen de/web"):
        _zuordnen(text)


def test_zuordnen_verlangt_gleichen_text_in_wiederholtem_platz():
    boegen = {"x": "{{frei.a}} und {{frei.a}}."}

    assert _zuordnen("A und A.", boegen, "x") == {"a": "A"}
    with pytest.raises(ValueError, match="steht mehrfach"):
        _zuordnen("A und B.", boegen, "x")


def test_zuordnen_nennt_einen_fehlenden_bogen():
    with pytest.raises(ValueError, match="Bogen fehlt gibt es nicht"):
        _zuordnen("A", name="fehlt")


def _ablage(**geaendert):
    """Eingaben der Ablage der Auswahl in einem nur prüfenden Lauf."""
    return {
        "previous": {"entry": NUMMER}, "hinweise": [], "brief_befunde": [],
        "bogen": "de/web", "brief_bogen": "de/web", **geaendert,
    }


@pytest.mark.parametrize("geaendert, ereignis", [
    ({}, "keep_letter"),
    ({"brief_befunde": ["Zu lang."]}, "done"),
    ({"bogen": "de/kurz"}, "done"),
    ({"hinweise": ["Kürzer."]}, "done"),
    ({"previous": None}, "done"),
    ({"bogen": None, "hinweise": ["Ohne Brief."]}, "ohne_brief"),
    ({"bogen": None, "previous": {"hinweis": "Ohne Brief."}}, "ohne_brief"),
    ({"bogen": None, "previous": None}, "ohne_brief"),
])
def test_ereignis_nach_der_auswahl(geaendert, ereignis):
    daten = _ablage(**geaendert)

    check_letter_sheet(daten)

    assert event_after_selection(daten) == ereignis


def test_nur_pruefend_ohne_bogen_haelt():
    with pytest.raises(ValueError, match='revise 0001 --hinweis "…"$'):
        check_letter_sheet(_ablage(bogen=None))


def test_halt_mit_brief_nennt_die_datei():
    entry = {**NUMMER, "letter": "Text.", "file": "/tmp/brief.md"}

    with pytest.raises(ValueError, match="steht in /tmp/brief.md$"):
        check_letter_sheet(_ablage(bogen=None, previous={"entry": entry}))
