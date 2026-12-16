"""Einlesen der Eingaben und Übergabe an die Auswahl."""

import json
import re

import pytest
import yaml
from ablauf_hilfen import (
    BEISPIELE,
    BOGEN,
    EINGABEDATEIEN,
    LEBENSLAUF,
    ROLLENTEXT,
    _antwort,
    _element_verweise,
    _fassung,
    _ohne_verweise,
)
from eingabe_hilfen import SPRACHEN


@pytest.mark.parametrize("name", EINGABEDATEIEN)
def test_fehlende_eingabe_haelt_vor_dem_ersten_aufruf(fall, name):
    (fall.ordner / name).unlink()

    status = fall.starte(_antwort())

    assert (status["status"], status["state"]) == ("stopped", "einlesen")
    assert name in json.dumps(status)
    assert fall.uebergaben() == []


def test_ungueltiges_yaml_haelt_mit_dateinamen(fall):
    (fall.ordner / "lebenslauf.yaml").write_text("a: [offen", "utf-8")

    status = fall.starte(_antwort())

    assert status["status"] == "stopped"
    assert "lebenslauf.yaml" in json.dumps(status)


def test_nicht_darstellbarer_wert_haelt_mit_dateinamen(fall):
    (fall.ordner / "lebenslauf.yaml").write_text("a: .nan", "utf-8")

    status = fall.starte(_antwort())

    assert status["status"] == "stopped"
    assert "lebenslauf.yaml" in json.dumps(status)


def test_mehrdeutiger_verweis_haelt_beim_einlesen(fall):
    daten = fall.ordner / "lebenslauf.yaml"
    # Das Beispiel aus dem README.
    daten.write_text("{a: {b: [x]}, a.b: [y]}", "utf-8")

    status = fall.starte(_antwort())

    assert (status["status"], status["state"]) == ("stopped", "einlesen")
    assert "lebenslauf.yaml" in json.dumps(status)
    assert "lebenslauf:a.b " in json.dumps(status)
    assert fall.uebergaben() == []


def test_datum_im_lebenslauf_ist_als_text_belegbar(fall):
    daten = fall.ordner / "lebenslauf.yaml"
    daten.write_text("abschluss: 2020-03-01\n", "utf-8")

    status = fall.starte(
        _antwort(beleg="lebenslauf:abschluss", wert="2020-03-01", frei={})
    )

    assert status["state"] == "freigabe"
    assert _fassung(fall) == {"abschluss": "2020-03-01"}


def test_uebergabe_enthaelt_nur_rollentext_und_falldaten(fall):
    fall.starte(_antwort(wert=7), _antwort())

    erste, zweite = fall.uebergaben()

    stelle = (BEISPIELE / "fall" / "stelle.md").read_text("utf-8")
    rest = erste.removeprefix(ROLLENTEXT.rstrip())
    vor_daten, _, daten_und_vorlage = rest.partition("## Lebenslauf-Daten")
    daten, _, vorlage = daten_und_vorlage.partition("## Anschreiben-Bögen")
    # Die Sprache gibt der Fall nicht vor: Die Auswahl wählt eine der
    # Sprachen aus eingabe/sprachen.json.
    assert vor_daten.strip() == (
        f"## Stelle\n\n{stelle.strip()}\n\n\n## Sprache der Bewerbung\n\n"
        "Nicht vorgegeben: Nenne in sprache die, in der die Stelle die "
        f"Bewerbung erwartet. Möglich: {', '.join(SPRACHEN)}"
    )
    # Zurückgewandelt die Quelle: kein Wert fehlt oder steht doppelt.
    assert _ohne_verweise(yaml.safe_load(daten)) == LEBENSLAUF
    verweise = re.findall(r"^ *(lebenslauf:[^:]+):", daten, re.MULTILINE)
    assert verweise == _element_verweise(LEBENSLAUF, "lebenslauf:")
    assert "lebenslauf:berufserfahrung.1.stellen.0.punkte.0" in verweise
    assert vorlage.strip() == f"### Bogen anschreiben\n\n{BOGEN.strip()}"
    befunde = zweite.removeprefix(erste.rstrip()).strip()
    assert re.fullmatch(
        r"## Befunde zur letzten Auswahl\n\n- [^\n]+", befunde
    )
