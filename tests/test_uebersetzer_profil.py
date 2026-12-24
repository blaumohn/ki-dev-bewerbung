"""Rolle uebersetzer freiwillig: Start ohne sie, Halt vor dem Aufruf."""

import json
import tomllib

from ablauf_beispiele import _gemischt, _sprachordner
from test_start import PROFIL, Anwender, _rolle
from test_uebersetzung import (
    UEBERSETZER_TEXT,
    _ablage,
    _englisch,
    _nur_deutsch,
)

OHNE_UEBERSETZER = {"titel": "Bewerbung 0001", "without_translator": True}


def test_start_ohne_uebersetzer_im_profil_laeuft_bis_zur_freigabe(tmp_path):
    anwender = Anwender(tmp_path)
    anwender.schreibe("profil.toml", PROFIL.replace(_rolle("uebersetzer"), ""))

    ergebnis = anwender.starte("--titel", "Ohne")

    assert ergebnis.returncode == 0, ergebnis.stderr
    status = json.loads(ergebnis.stdout[ergebnis.stdout.index("\n{"):])
    assert status["state"] == "freigabe"
    eingabe = anwender.daten / "bewerbungen" / "0001" / "eingabe"
    assert json.loads((eingabe / "bewerbung.json").read_text("utf-8")) == {
        "titel": "Ohne", "without_translator": True,
    }
    profil = (anwender.daten / "profile" / "0001.toml").read_text("utf-8")
    assert tomllib.loads(profil)["uebersetzer"] == {
        "executor": "mock", "answers": [],
    }


def test_mit_uebersetzer_im_profil_kein_platzhalter(tmp_path):
    anwender = Anwender(tmp_path)

    ergebnis = anwender.starte("--titel", "Mit")

    assert ergebnis.returncode == 0, ergebnis.stderr
    profil = (anwender.daten / "profile" / "0001.toml").read_text("utf-8")
    assert "Vom Startbefehl" not in profil


def test_ohne_uebersetzer_haelt_der_lauf_vor_dem_aufruf(mehrere):
    fall = mehrere
    _nur_deutsch(fall.ordner)
    (fall.ordner / "eingabe" / "bewerbung.json").write_text(
        json.dumps(OHNE_UEBERSETZER), "utf-8"
    )

    status = fall.starte(_englisch(), uebersetzer=())

    assert (status["status"], status["state"]) == (
        "stopped", "auswahl_ablage",
    ), status
    assert "[uebersetzer]" in json.dumps(status, ensure_ascii=False)
    assert fall.uebergaben(UEBERSETZER_TEXT) == []
    assert not (fall.ausgabe / "lebenslauf.yaml").exists()


def test_ohne_uebersetzer_gehen_befunde_an_die_auswahl(tmp_path):
    ordner = _sprachordner(tmp_path)
    _nur_deutsch(ordner)

    _, ergebnis = _ablage(
        ordner, _englisch(language_quote=None), bewerbung=OHNE_UEBERSETZER,
    )

    assert ergebnis["event"] == "korrektur"


def test_ohne_uebersetzer_und_ohne_bedarf_legt_die_ablage_ab(tmp_path):
    ordner = _sprachordner(tmp_path)

    _, ergebnis = _ablage(ordner, _gemischt(), bewerbung=OHNE_UEBERSETZER)

    assert ergebnis["event"] == "done"

