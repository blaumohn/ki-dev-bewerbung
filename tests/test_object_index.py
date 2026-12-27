"""Befehle ``objekte``, ``suchen`` und ``zeigen`` als eigener Prozess, ohne ki-dev."""

import os
import re
import subprocess
import sys

import pytest
import yaml
from doku_hilfen import WURZEL
from objekt_hilfen import VOLL, ablegen, mit_sqlite3

from bewerbung_ops.objects import search_objects

GEHEIM = "Streng vertraulicher Absatz"
# Zwei erfundene Bestände.
PROJEKT = {
    "art": "projekt", "id": "kiesel", "commit": "a" * 40, "date": "2026-11-03",
    "passages": [{"source": "README.md:3", "section": "Kiesel",
                  "text": "Sortiert Steine nach Größe."}],
    "parts": [], "packages": [],
}
KIESEL = [
    PROJEKT,
    {"art": "quelle", "id": "lob", "typ": "empfehlung", "titel": "Lob vom Team",
     "projekt": "projekt:kiesel"},
    {"art": "aussage", "id": "deploy", "text": "Öffnet Deploys.",
     "status": "bestaetigt", "quellen": ["quelle:lob", "projekt:kiesel"]},
    {"art": "aussage", "id": "leitung", "text": "Leitet ein Team.",
     "status": "offen"},
]
MOOS = [
    {"art": "aussage", "id": "moos", "text": "Pflegt Moos.", "status": "offen"},
]


class Bestand:
    """Config und Datenordner eines erfundenen Bewerbers."""

    def __init__(self, wurzel, dateien, objekte=()):
        self.wurzel = wurzel
        self.daten = wurzel / "daten"
        self.daten.mkdir(parents=True)
        config = wurzel / "config" / "ki-dev-bewerbung" / "config.toml"
        config.parent.mkdir(parents=True)
        config.write_text(f'daten = "{self.daten}"\n', "utf-8")
        for name, inhalt in dateien.items():
            self.lege(name, inhalt)
        ablegen(self.daten, *objekte)

    def lege(self, name, inhalt):
        pfad = self.daten / name
        pfad.parent.mkdir(parents=True, exist_ok=True)
        text = inhalt if isinstance(inhalt, str) else yaml.safe_dump(inhalt)
        pfad.write_text(text, "utf-8")

    def rufe(self, *argumente):
        """Der Befehl mit einem PATH ohne jedes Programm."""
        env = {
            **os.environ, "HOME": str(self.wurzel), "PATH": str(self.wurzel),
            "XDG_CONFIG_HOME": str(self.wurzel / "config"),
        }
        ergebnis = subprocess.run(
            [sys.executable, "-m", "bewerbung", *argumente], cwd=WURZEL, env=env,
            capture_output=True, text=True, check=False, timeout=60,
        )
        assert "Traceback" not in ergebnis.stderr
        assert GEHEIM not in ergebnis.stdout + ergebnis.stderr
        return ergebnis

    def treffer(self, *argumente):
        """``ART:ID`` je Trefferzeile."""
        ergebnis = self.rufe("suchen", *argumente)
        assert (ergebnis.returncode, ergebnis.stderr) == (0, "")
        return set(re.findall(r"^\w+:[\w-]+$", ergebnis.stdout, re.MULTILINE))


def _zahlen(ergebnis):
    return {
        art: int(zahl)
        for art, zahl in re.findall(
            r"^(\w+): (\d+)$", ergebnis.stdout, re.MULTILINE,
        )
    }


@pytest.fixture
def bestand(tmp_path):
    return Bestand(tmp_path / "kiesel", {}, KIESEL)


# objekte
def test_objekte_zaehlt_je_art_und_keine_dateien(bestand):
    bestand.lege("aussagen/alt.yaml", {"art": "aussage", "id": "alt"})
    bestand.lege("confirmed/0001.yaml", "- text: x\n")

    ergebnis = bestand.rufe("objekte")

    assert (ergebnis.returncode, ergebnis.stderr) == (0, "")
    assert _zahlen(ergebnis) == {"quelle": 1, "aussage": 2, "projekt": 1}
    assert "noch keine Datenbank" not in ergebnis.stdout


def test_ohne_datenbank_null_je_art_und_keine_datei(tmp_path):
    leer = Bestand(tmp_path / "leer", {})

    ergebnis = leer.rufe("objekte")

    assert (ergebnis.returncode, ergebnis.stderr) == (0, "")
    assert _zahlen(ergebnis) == {"quelle": 0, "aussage": 0, "projekt": 0}
    assert "Es gibt noch keine Datenbank" in ergebnis.stdout
    assert leer.treffer("x") == set()
    assert leer.rufe("zeigen", "aussage:x").returncode == 1
    assert not list(leer.daten.iterdir())


@pytest.mark.parametrize(("befehl", "meldung"), [
    ("UPDATE aussage_quellen SET quelle = 'weg' WHERE position = 0",
     "aussage:deploy: quellen.0: Verweis ins Leere"),
    ("UPDATE aussage_quellen SET projekt = 'weg' WHERE position = 1",
     "aussage:deploy: quellen.1: Verweis ins Leere"),
    ("UPDATE aussage SET projekt = 'weg' WHERE id = 'leitung'",
     "aussage:leitung: projekt: Verweis ins Leere"),
    ("UPDATE quelle SET projekt = 'weg'", "quelle:lob: projekt: Verweis ins Leere"),
    ("DELETE FROM aussage WHERE id = 'deploy'",
     "aussage:deploy: quellen.0: Objekt fehlt"),
])
def test_verweis_ins_leere_nennt_art_kennung_und_merkmal(bestand, befehl, meldung):
    mit_sqlite3(bestand.daten, befehl)

    ergebnis = bestand.rufe("objekte")

    assert ergebnis.returncode == 1
    assert f"Fehler: {meldung}\n" in ergebnis.stderr
    assert "weg" not in ergebnis.stderr
    assert _zahlen(ergebnis)["projekt"] == 1


def test_umgangene_bedingung_meldet_objekte(bestand):
    mit_sqlite3(bestand.daten, "UPDATE aussage SET status = ?", GEHEIM, umgehe=True)

    ergebnis = bestand.rufe("objekte")

    assert ergebnis.returncode == 1
    assert ergebnis.stderr.startswith(
        "Fehler: bewerbung.sqlite: CHECK constraint failed in aussage\n"
    )


# suchen
@pytest.mark.parametrize(("text", "treffer"), [
    ("öffnet", {"aussage:deploy"}), ("GRÖSSE", {"projekt:kiesel"}),
    ("lob vom", {"quelle:lob"}), ("team", {"quelle:lob", "aussage:leitung"}),
    ("aussage", {"aussage:deploy", "aussage:leitung"}),
    ("quelle:lob", {"aussage:deploy"}), ("100%", set()),
])
def test_text_findet_objekte_jeder_art(bestand, text, treffer):
    assert bestand.treffer(text) == treffer


def _texte(wert):
    if isinstance(wert, dict | list):
        for innen in wert.values() if isinstance(wert, dict) else wert:
            yield from _texte(innen)
    elif isinstance(wert, str):
        yield wert


def test_jeder_textwert_findet_sein_objekt_eine_zahl_nicht(tmp_path):
    ablegen(tmp_path, *VOLL.values())

    for art, objekt in VOLL.items():
        texte = list(_texte(objekt))
        assert len(texte) > 8
        for text in texte:
            treffer = search_objects(tmp_path, text.upper())
            assert f"{art}:{objekt['id']}" in treffer, text
    ablegen(tmp_path, {**VOLL["projekt"], "id": "zahl", "commit": "b" * 40,
                       "date": "2026-11-01", "packages": [], "passages": [],
                       "parts": [{"path": "a", "language": "Go", "files": 987,
                                  "source": "b"}]})
    assert search_objects(tmp_path, "987") == []


def test_art_und_verweis_grenzen_ein_und_gelten_zusammen(bestand):
    assert bestand.treffer("--art", "aussage") == {"aussage:deploy", "aussage:leitung"}
    assert bestand.treffer("--verweis", "projekt:kiesel") == {
        "quelle:lob", "aussage:deploy",
    }
    assert bestand.treffer("--verweis", "quelle:lob") == {"aussage:deploy"}
    assert bestand.treffer("team", "--verweis", "projekt:kiesel") == {"quelle:lob"}
    assert bestand.treffer("team", "--art", "aussage") == {"aussage:leitung"}


def test_ohne_treffer_meldung_und_exitcode_0(bestand):
    ergebnis = bestand.rufe("suchen", "gibt es nicht")

    assert ergebnis.returncode == 0
    assert "Kein Objekt gefunden." in ergebnis.stdout


# zeigen
@pytest.mark.parametrize("art", list(VOLL))
def test_zeigen_gibt_nur_yaml_mit_allen_merkmalen(tmp_path, art):
    bestand = Bestand(tmp_path / "voll", {}, VOLL.values())

    ergebnis = bestand.rufe("zeigen", f"{art}:{VOLL[art]['id']}")

    assert ergebnis.returncode == 0
    assert yaml.safe_load(ergebnis.stdout) == VOLL[art]
    assert "Datenordner: " in ergebnis.stderr


def test_zeigen_nennt_eine_unbekannte_kennung(bestand):
    ergebnis = bestand.rufe("zeigen", "aussage:weg")

    assert (ergebnis.returncode, ergebnis.stdout) == (1, "")
    assert ergebnis.stderr.endswith("Fehler: aussage:weg gibt es nicht\n")


@pytest.mark.parametrize(("argumente", "exitcode", "meldung"), [
    (["suchen"], 1, "suchen braucht TEXT, --art oder --verweis"),
    (["suchen", ""], 1, "suchen braucht TEXT, --art oder --verweis"),
    (["suchen", "--art", "firma"], 2, "--art"),
    (["suchen", "--verweis", "kiesel"], 2, "ART:ID erwartet"),
    (["zeigen", "kiesel"], 2, "ART:ID erwartet"),
])
def test_falsche_angaben(bestand, argumente, exitcode, meldung):
    ergebnis = bestand.rufe(*argumente)

    assert ergebnis.returncode == exitcode
    assert meldung in ergebnis.stderr


def test_zweiter_datenordner_ohne_aenderung_am_paket(bestand, tmp_path):
    zweiter = Bestand(tmp_path / "moos", {}, MOOS)

    assert _zahlen(zweiter.rufe("objekte")) == {
        "quelle": 0, "aussage": 1, "projekt": 0,
    }
    assert zweiter.treffer("moos") == {"aussage:moos"}
    assert bestand.treffer("moos") == set()
