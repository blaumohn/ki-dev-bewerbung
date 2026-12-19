"""Start ab einer früheren Bewerbung: eingabe/previous.json, ohne neue Auswahl."""

import json

import pytest
import yaml
from ablauf_beispiele import ERSTER, _hinweisblock, _wege
from ablauf_hilfen import (
    OHNE_EMAIL,
    ROLLENTEXT,
    SCHREIBER_TEXT,
    _antwort,
    _brief,
    _fassung,
)

ALTER_BRIEF = "Alter Brief."
NEUER_BRIEF = "Neuer Brief."


def _previous(antwort=None, **geaendert):
    """Inhalt von previous.json aus den Antworten von Auswahl und Brief."""
    antwort = antwort or _antwort()
    brief = _brief(text=ALTER_BRIEF)
    return {
        "vorschlag": antwort["vorschlag"],
        "bogen": antwort["anschreiben"]["bogen"],
        "lebenslauf": antwort["lebenslauf"],
        "plaetze": brief["plaetze"],
        "email": OHNE_EMAIL,
        "hinweis": ERSTER,
        "sprache": "de",
        **geaendert,
    }


def _ablegen(fall, previous):
    datei = fall.ordner / "eingabe" / "previous.json"
    datei.write_text(json.dumps(previous), "utf-8")


def _starte(fall, previous, *auswahl, **rollen):
    _ablegen(fall, previous)
    rollen.setdefault("schreiber", (_brief(text=NEUER_BRIEF),))
    if previous is None or "entry" in previous:
        rollen.setdefault("vorab", None)
    elif not previous.get("select"):
        # Ohne Auswahl davor ist der Frage-Aufruf der erste.
        rollen.setdefault("vorab_nach", -1)
    return fall.starte(*auswahl, **rollen)


def test_lauf_ab_previous_ruft_die_auswahl_nicht(gross):
    status = _starte(gross, _previous())

    assert status["state"] == "freigabe"
    # Vorabfragen, Schreiber, Prüfer, Brief-Leser und Leser ohne Vorwissen,
    # je einmal.
    assert status["usage"]["calls"] == 5
    assert gross.uebergaben(ROLLENTEXT) == []
    wege = _wege(gross)
    assert ("einlesen", "revise", "previous") in wege
    assert ("previous", "done", "auswahl_ablage") in wege
    assert ("einlesen", "eingelesen", "auswahl") not in wege
    assert NEUER_BRIEF in (gross.ausgabe / "anschreiben.md").read_text("utf-8")
    hinweise = yaml.safe_load((gross.ausgabe / "hinweise.yaml").read_text())
    assert hinweise == [ERSTER]


def test_schreiber_sieht_letzten_brief_und_hinweis(gross):
    _starte(gross, _previous())

    (uebergabe,) = gross.uebergaben(SCHREIBER_TEXT)

    assert ERSTER in _hinweisblock(uebergabe)
    letzter = uebergabe.partition("## Dein letzter Brief")[2]
    assert ALTER_BRIEF in letzter
    assert "## E-Mail des Briefs" in uebergabe


def test_neuer_lebenslauf_eintrag_kommt_in_die_fassung(gross):
    lebenslauf = gross.ordner / "lebenslauf.yaml"
    lebenslauf.write_text(
        lebenslauf.read_text("utf-8").replace(
            "interessen: [Radfahren]", "interessen: [Radfahren, Klettern]"
        ),
        "utf-8",
    )

    _starte(gross, _previous())

    assert _fassung(gross)["interessen"] == ["Radfahren", "Klettern"]


def test_passt_ein_beleg_nicht_mehr_geht_der_lauf_zur_auswahl(gross):
    alt = _antwort(wert=7)
    gut = _antwort("Zweite Auswahl.")

    status = _starte(gross, _previous(alt), gut, vorab_nach=0)

    assert status["state"] == "freigabe"
    assert ("auswahl_ablage", "korrektur", "auswahl") in _wege(gross)
    (auswahl,) = gross.uebergaben(ROLLENTEXT)
    assert "nicht 7" in auswahl
    assert ERSTER in _hinweisblock(auswahl)


@pytest.mark.parametrize(
    ("aenderung", "feld"),
    [
        ({"hinweis": ""}, "hinweis"),
        ({"hinweis": "  "}, "hinweis"),
        ({"bogen": None}, "bogen"),
        ({"plaetze": "Text"}, "plaetze"),
        ({"zusatz": 1}, "zusatz: unbekanntes Feld"),
        ({"sprache": "DE"}, "sprache"),
        ({"sprache": None}, "sprache"),
    ],
    ids=["leerer-hinweis", "hinweis-leerraum", "ohne-anschreiben",
         "plaetze-kein-objekt", "unbekanntes-feld", "sprache-gross",
         "sprache-null"],
)
def test_ungueltige_previous_haelt_vor_dem_ersten_aufruf(
    gross, aenderung, feld
):
    status = _starte(gross, _previous(**aenderung))

    meldung = json.dumps(status, ensure_ascii=False)
    assert status["status"] != "awaiting_input"
    assert status["usage"]["calls"] == 0
    assert "eingabe/previous.json" in meldung
    assert feld in meldung


@pytest.mark.parametrize(
    "feld", ["vorschlag", "bogen", "lebenslauf", "plaetze", "email", "hinweis",
            "sprache"]
)
def test_fehlendes_feld_von_previous_haelt_vor_dem_ersten_aufruf(gross, feld):
    previous = _previous()
    del previous[feld]

    status = _starte(gross, previous)

    meldung = json.dumps(status, ensure_ascii=False)
    assert status["usage"]["calls"] == 0
    assert f"eingabe/previous.json: {feld}: fehlt" in meldung


def test_previous_mit_inhalt_null_haelt_vor_dem_ersten_aufruf(gross):
    status = _starte(gross, None)

    meldung = json.dumps(status, ensure_ascii=False)
    assert status["status"] != "awaiting_input"
    assert status["usage"]["calls"] == 0
    assert "eingabe/previous.json" in meldung
    assert not any(w[1] == "eingelesen" for w in _wege(gross))


def test_meldung_nennt_den_wert_des_hinweises_nicht(gross):
    geheim = "x" * 2001

    status = _starte(gross, _previous(hinweis=geheim))

    meldung = json.dumps(status, ensure_ascii=False)
    assert "eingabe/previous.json: hinweis" in meldung
    assert geheim not in meldung


def test_ohne_previous_beginnt_der_lauf_mit_der_auswahl(gross):
    status = gross.starte(_antwort())

    assert status["state"] == "freigabe"
    assert ("einlesen", "eingelesen", "auswahl") in _wege(gross)
    assert not any(w[1] == "revise" for w in _wege(gross))

