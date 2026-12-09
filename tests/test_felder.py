"""Felder {{bewerbung.titel}} und {{bewerbung.datum}}, Sprachen."""

import json
import re
import shutil
import tomllib
from datetime import date
from pathlib import Path

import pytest
from ablauf_beispiele import (
    SPRACHEN,
    TITEL,
    _anhaengen,
    _baustein,
    _eingabe_schreiben,
    _heute,
    _lies_und_lege_ab,
    _sprachantwort,
    _sprachordner,
)
from ablauf_hilfen import ABLAUF, BEISPIELE, WURZEL


def _einlesen(ordner):
    from types import SimpleNamespace

    from bewerbung_ops import lesen

    return lesen(SimpleNamespace(workdir=ordner, inputs={}))


def test_felder_in_bogen_und_baustein_werden_eingesetzt(tmp_path):
    ordner = _sprachordner(tmp_path)
    _eingabe_schreiben(ordner, titel="Erfundene Stelle")
    de = ordner / "anschreiben" / "de"
    _anhaengen(de / "web.md", "\nBetreff: {{bewerbung.titel}}\n")
    _anhaengen(de / "bausteine" / "gruss.md",
               "{{bewerbung.titel}} am {{bewerbung.datum}}\n")

    eingelesen, anschreiben = _lies_und_lege_ab(
        ordner, _sprachantwort("de/web")
    )

    assert eingelesen["bewerbung"] == {"titel": "Erfundene Stelle"}
    assert eingelesen["sprachen"] == SPRACHEN
    assert "{{bewerbung." not in anschreiben
    assert anschreiben.endswith("Betreff: Erfundene Stelle\n")
    assert f"Erfundene Stelle am {_heute('de')}\n" in anschreiben
    heute = date.today()  # noqa: DTZ011
    monat = SPRACHEN["de"]["monate"][heute.month - 1]
    # Der Tag steht ohne führende Null.
    assert f"\n{heute.day}. {monat} {heute.year}\n" in anschreiben


def test_datum_folgt_der_sprache_des_bogens(tmp_path):
    ordner = _sprachordner(tmp_path)

    _, anschreiben = _lies_und_lege_ab(ordner, _sprachantwort("en/web"))

    assert anschreiben.startswith(_baustein("en", "kopf"))
    assert _heute("en") in anschreiben
    assert _heute("de") not in anschreiben


def test_datum_nach_eigenem_muster_der_config(tmp_path):
    from bewerbung_ops.sprachen import datum

    eintrag = {"monate": [f"M{n}" for n in range(1, 13)],
               "datum": "{jahr}/{monat}/{tag} {tag}"}

    assert datum(eintrag, date(2031, 3, 5)) == "2031/M3/5 5"
    assert datum(eintrag, date(2031, 12, 24)) == "2031/M12/24 24"


def test_felder_nach_dem_einlesen_wirken_nicht(tmp_path):
    ordner = _sprachordner(tmp_path)
    _anhaengen(ordner / "anschreiben" / "de" / "web.md",
               "\n{{bewerbung.titel}}\n")
    anders = {"monate": ["X"] * 12, "datum": "anders {jahr}"}

    def aendern():
        _eingabe_schreiben(ordner, titel="Anders")
        (ordner / "eingabe" / "sprachen.json").write_text(
            json.dumps({"de": anders}), "utf-8"
        )

    _, anschreiben = _lies_und_lege_ab(
        ordner, _sprachantwort("de/web"), aendern
    )

    assert anschreiben.endswith(f"\n{TITEL}\n")
    assert _heute("de") in anschreiben
    assert "Anders" not in anschreiben
    assert "anders" not in anschreiben


def test_sprachordner_ohne_sprachen_json_haelt_vor_dem_ersten_aufruf(
    mehrere,
):
    fall = mehrere
    (fall.ordner / "eingabe" / "sprachen.json").unlink()

    status = fall.starte(_sprachantwort("de/web"))

    assert (status["status"], status["state"]) == ("stopped", "einlesen")
    meldung = json.dumps(status, ensure_ascii=False)
    assert "anschreiben/de/: Die Sprache de fehlt in eingabe/sprachen.json" \
        in meldung
    assert fall.uebergaben() == []
    assert not fall.ausgabe.exists()


def test_sprachordner_ohne_eintrag_wird_abgewiesen(tmp_path):
    ordner = _sprachordner(tmp_path)
    (ordner / "eingabe" / "sprachen.json").write_text(
        json.dumps({"de": SPRACHEN["de"]}), "utf-8"
    )

    with pytest.raises(ValueError, match=re.escape(
        "anschreiben/en/: Die Sprache en fehlt in eingabe/sprachen.json"
    )):
        _einlesen(ordner)


@pytest.mark.parametrize(
    "datei",
    ["web.md", "bausteine/gruss.md"],
)
def test_titel_ohne_bewerbung_json_wird_abgewiesen(tmp_path, datei):
    ordner = _sprachordner(tmp_path)
    (ordner / "eingabe" / "bewerbung.json").unlink()
    _anhaengen(ordner / "anschreiben" / "de" / datei,
               "{{bewerbung.titel}}\n")

    with pytest.raises(ValueError, match=re.escape(
        f"anschreiben/de/{datei}: {{{{bewerbung.titel}}}} braucht "
        "eingabe/bewerbung.json"
    )):
        _einlesen(ordner)


def test_ohne_bewerbung_json_gehen_datum_und_ungenannter_baustein(tmp_path):
    ordner = _sprachordner(tmp_path)
    (ordner / "eingabe" / "bewerbung.json").unlink()
    (ordner / "anschreiben" / "de" / "bausteine" / "frei.md").write_text(
        "{{bewerbung.titel}}\n", "utf-8"
    )

    eingelesen, anschreiben = _lies_und_lege_ab(
        ordner, _sprachantwort("de/web")
    )

    assert eingelesen["bewerbung"] is None
    assert _heute("de") in anschreiben


@pytest.mark.parametrize(
    ("datei", "genannt"),
    [
        ("web.md",
         "anschreiben/de/web.md: Feld {{bewerbung.firma}} ist ungültig"),
        ("bausteine/gruss.md",
         ("anschreiben/de/bausteine/gruss.md: Platzhalter "
          "{{bewerbung.firma}} ist ungültig")),
    ],
)
def test_unbekanntes_feld_wird_abgewiesen(tmp_path, datei, genannt):
    ordner = _sprachordner(tmp_path)
    _anhaengen(ordner / "anschreiben" / "de" / datei,
               "{{bewerbung.firma}}\n")

    with pytest.raises(ValueError, match=re.escape(genannt)):
        _einlesen(ordner)


@pytest.mark.parametrize("ordnerform", [False, True], ids=["datei", "ordner"])
@pytest.mark.parametrize("feld", ["titel", "datum"])
def test_flacher_bogen_mit_feld_wird_abgewiesen(tmp_path, ordnerform, feld):
    ordner = Path(shutil.copytree(BEISPIELE / "fall", tmp_path / "flach"))
    _eingabe_schreiben(ordner)
    datei = ordner / "anschreiben.md"
    name = "anschreiben.md"
    if ordnerform:
        (ordner / "anschreiben").mkdir()
        datei = datei.rename(ordner / "anschreiben" / "web.md")
        name = "anschreiben/web.md"
    _anhaengen(datei, f"{{{{bewerbung.{feld}}}}}\n")

    with pytest.raises(ValueError, match=re.escape(
        f"{name}: Feld {{{{bewerbung.{feld}}}}} geht nur in einem Bogen "
        "in einem Sprachordner"
    )):
        _einlesen(ordner)


def test_sprachen_und_bewerbung_nur_bei_einlesen_und_ablage():
    ablauf = tomllib.loads(ABLAUF.read_text("utf-8"))
    for name in ("sprachen", "bewerbung"):
        for op_name, op in ablauf["op"].items():
            ausgabe = op.get("output", {})
            if op_name == "einlesen":
                assert ausgabe[name] == [name]
            else:
                assert name not in ausgabe, op_name
                assert name not in json.dumps(list(ausgabe.values()))
            if op_name == "brief_ablage":
                assert name in op["input"]
            else:
                assert name not in op["input"], op_name
        for zustand in ablauf["state"]:
            for operation in zustand.get("operation", []):
                assert name not in operation.get("input", {}), zustand["id"]
                verwendet = [c["use"] for c in operation.get("context", [])]
                assert name not in verwendet, zustand["id"]
        assert name not in ablauf["vocabulary"]["context"]


def test_paket_enthaelt_keinen_monatsnamen():
    namen = {m for e in SPRACHEN.values() for m in e["monate"]}
    muster = re.compile(r"\b(" + "|".join(map(re.escape, namen)) + r")\b")
    for ordner in ("bewerbung", "bewerbung_ops"):
        for datei in sorted((WURZEL / ordner).rglob("*.py")):
            treffer = muster.search(datei.read_text("utf-8"))
            assert treffer is None, (datei, treffer)


def test_readme_beschreibt_felder_und_sprachen():
    readme = " ".join((WURZEL / "README.md").read_text("utf-8").split())
    for teil in ("{{bewerbung.titel}}", "{{bewerbung.datum}}",
                 "[sprachen.XX]", "monate", "{tag}", "{monat}", "{jahr}",
                 "eingabe/sprachen.json", "eingabe/bewerbung.json"):
        assert teil in readme, teil
