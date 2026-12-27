"""Der Auswähler bekommt eine Dateiliste statt des Inhalts."""

import json
import shutil
import tomllib
from pathlib import Path
from types import SimpleNamespace

import pytest
from ablauf_hilfen import BEISPIELE, WURZEL, _antwort

from bewerbung_ops.inputs import lesen
from bewerbung_ops.run_claims import write_run_claims

SCHEMAS = BEISPIELE / "schemas"
# Alle Pflichtangaben des Beispielschemas.
FASSUNG_MIT_SCHEMA = """\
titel: Entwicklerin
motivation: Gute Software.
kenntnisse: []
berufserfahrung: []
sprachen:
  - sprache: Deutsch
    stufe: Muttersprache
ausbildung: []
interessen: []
"""
PROFIL = tomllib.loads((WURZEL / "bewerbung.toml").read_text("utf-8"))


def _lesen(ordner):
    return lesen(SimpleNamespace(workdir=ordner, inputs={}))


def _eingabe(ordner):
    eingabe = ordner / "eingabe"
    eingabe.mkdir(exist_ok=True)
    (eingabe / "ablauf.json").write_text(
        json.dumps({
            "korrekturrunden": 2, "reader_rounds": 1,
            "confirmed_file": "/c/1.yaml", "answers_file": "/a/1.yaml",
        }),
        "utf-8",
    )
    write_run_claims(ordner, [], [])


@pytest.fixture
def ordner(tmp_path):
    ziel = tmp_path / "arbeit"
    shutil.copytree(BEISPIELE / "fall", ziel)
    _eingabe(ziel)
    return ziel


def _zeichen(pfad):
    return len(Path(pfad).read_text("utf-8"))


def test_einzeldateien_stehen_mit_pfad_name_und_zeichenzahl_in_der_liste(
    ordner,
):
    dateien = _lesen(ordner)["selection_files"]

    assert dateien == {
        "resumes": [{
            "path": "lebenslauf.yaml", "name": "lebenslauf",
            "chars": _zeichen(ordner / "lebenslauf.yaml"),
        }],
        "letters": [{
            "path": "anschreiben.md", "name": "anschreiben",
            "chars": _zeichen(ordner / "anschreiben.md"),
        }],
        "projects": [], "claims": [],
        "schema": None,
    }


def test_ordner_stehen_in_der_reihenfolge_des_lesens_in_der_liste(ordner):
    (ordner / "lebenslauf").mkdir()
    for name in ("web", "alt"):
        shutil.copyfile(
            ordner / "lebenslauf.yaml", ordner / f"lebenslauf/{name}.yaml"
        )
    (ordner / "lebenslauf.yaml").unlink()
    (ordner / "anschreiben").mkdir()
    (ordner / "anschreiben.md").rename(ordner / "anschreiben/kurz.md")

    dateien = _lesen(ordner)["selection_files"]

    assert [(d["path"], d["name"]) for d in dateien["resumes"]] == [
        ("lebenslauf/alt.yaml", "alt"), ("lebenslauf/web.yaml", "web"),
    ]
    assert dateien["letters"] == [{
        "path": "anschreiben/kurz.md", "name": "kurz",
        "chars": _zeichen(ordner / "anschreiben/kurz.md"),
    }]


def test_sprachordner_geben_dem_bogen_den_namen_mit_sprache(tmp_path):
    ordner = tmp_path / "arbeit"
    shutil.copytree(BEISPIELE / "mehrere", ordner)
    _eingabe(ordner)

    dateien = _lesen(ordner)["selection_files"]

    assert [
        (d["path"], d["name"], d["chars"]) for d in dateien["letters"]
    ] == [
        (f"anschreiben/{s}/web.md", f"{s}/web",
         _zeichen(ordner / f"anschreiben/{s}/web.md"))
        for s in ("de", "en")
    ]
    assert [d["path"] for d in dateien["resumes"]] == [
        "lebenslauf/test.yaml", "lebenslauf/web.yaml",
    ]


def test_zeichenzahl_zaehlt_zeichen_und_nicht_bytes(ordner):
    text = (ordner / "anschreiben.md").read_text("utf-8")
    (ordner / "anschreiben.md").write_text(text + "\nÄÖÜ ß\n", "utf-8")

    (brief,) = _lesen(ordner)["selection_files"]["letters"]

    assert brief["chars"] == len(text) + len("\nÄÖÜ ß\n")


def test_mit_schema_nennt_die_liste_den_pfad_der_schemadatei(ordner):
    shutil.copytree(SCHEMAS, ordner / "eingabe/schema")
    (ordner / "eingabe/schema.txt").write_text(
        "lebenslauf.schema.json\n", "utf-8"
    )
    (ordner / "lebenslauf.yaml").write_text(FASSUNG_MIT_SCHEMA, "utf-8")

    dateien = _lesen(ordner)["selection_files"]

    assert dateien["schema"] == "eingabe/schema/lebenslauf.schema.json"


def test_rolle_auswaehler_liest_nur():
    assert PROFIL["roles"]["auswaehler"]["worktree"] == "read"


def test_uebergabe_nennt_den_schemapfad_nur_mit_eingestelltem_schema(fall):
    shutil.copytree(SCHEMAS, fall.ordner / "eingabe/schema")
    (fall.ordner / "eingabe/schema.txt").write_text(
        "lebenslauf.schema.json\n", "utf-8"
    )
    (fall.ordner / "lebenslauf.yaml").write_text(FASSUNG_MIT_SCHEMA, "utf-8")

    # Die Antwort passt nicht zur Fassung; die erste Übergabe genügt.
    fall.starte(_antwort())

    erste = fall.uebergaben()[0]
    _, abschnitt, rest = erste.partition("## Lebenslauf-Schema")
    assert abschnitt
    assert rest.strip().splitlines()[0] == (
        "eingabe/schema/lebenslauf.schema.json"
    )
    assert "Gute Software." not in erste
    assert "$ref" not in erste


def test_uebergabe_ohne_schema_hat_keinen_schemaabschnitt(fall):
    fall.starte(_antwort())

    erste = fall.uebergaben()[0]

    assert "## Lebenslauf-Schema" not in erste
