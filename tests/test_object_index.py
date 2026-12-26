"""Befehle ``objekte`` und ``suchen`` als eigener Prozess, ohne ki-dev."""

import os
import re
import subprocess
import sys

import pytest
import yaml
from doku_hilfen import WURZEL

GEHEIM = "Streng vertraulicher Absatz"
# Zwei erfundene Bestände: Pfad im Datenordner → Felder.
KIESEL = {
    "bewerbungen/0001/akte.yaml": {
        "art": "bewerbung", "id": "0001", "titel": "Erste Bewerbung",
        "angelegt": "2026-12-01", "stelle": "stelle:kiesel-dev",
    },
    "bewerbungen/0002/akte.yaml": {
        "art": "bewerbung", "id": "0002", "titel": "Zweite Bewerbung",
        "angelegt": "2026-12-02", "stelle": "stelle:kiesel-dev",
        "vorher": "bewerbung:0001",
    },
    "stellen/kiesel-dev.yaml": {
        "art": "stelle", "id": "kiesel-dev", "text": "Wir suchen Größe in Python.",
    },
    "quellen/lob.yaml": {
        "art": "quelle", "id": "lob", "typ": "empfehlung", "titel": "Lob vom Team",
        "projekt": "projekt:kiesel",
    },
    "aussagen/deploy.yaml": {
        "art": "aussage", "id": "deploy", "text": "Baut Deploys.",
        "status": "bestaetigt", "quellen": ["quelle:lob", "projekt:kiesel"],
    },
    "aussagen/leitung.yaml": {
        "art": "aussage", "id": "leitung", "text": "Leitet ein Team.",
        "status": "offen",
    },
    "projekte/kiesel.yaml": {
        "art": "projekt", "id": "kiesel", "commit": "a" * 40, "date": "2026-11-03",
        "passages": [{"source": "README.md:3", "section": "Kiesel",
                      "text": "Sortiert Steine."}],
        "parts": [], "packages": [],
    },
}
MOOS = {
    "stellen/moos.yaml": {"art": "stelle", "id": "moos", "text": "Moos pflegen."},
}


class Bestand:
    """Config und Datenordner eines erfundenen Bewerbers."""

    def __init__(self, wurzel, dateien):
        self.wurzel = wurzel
        self.daten = wurzel / "daten"
        self.daten.mkdir(parents=True)
        config = wurzel / "config" / "ki-dev-bewerbung" / "config.toml"
        config.parent.mkdir(parents=True)
        config.write_text(f'daten = "{self.daten}"\n', "utf-8")
        for name, inhalt in dateien.items():
            self.lege(name, inhalt)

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
        ergebnis = self.rufe("suchen", *argumente)
        assert ergebnis.returncode == 0, ergebnis.stderr
        return _treffer(ergebnis)


def _treffer(ergebnis):
    """``ART:ID`` → Datei je Trefferzeile."""
    return dict(re.findall(r"^(\w+:[\w-]+)  (\S+)$", ergebnis.stdout, re.MULTILINE))


def _zahlen(ergebnis):
    return {
        art: int(zahl)
        for art, zahl in re.findall(
            r"^(\w+): (\d+)$", ergebnis.stdout, re.MULTILINE,
        )
    }


@pytest.fixture
def bestand(tmp_path):
    return Bestand(tmp_path / "kiesel", KIESEL)


# objekte
def test_objekte_zaehlt_je_art(bestand):
    bestand.lege("stellen/notiz.md", "Kein Objekt.")
    bestand.lege("bewerbungen/bewerbungen.csv", "a,b\n")
    bestand.lege("bewerbungen/0003/ausgabe/lebenslauf.yaml", "titel: x\n")
    bestand.lege("confirmed/0001.yaml", "- text: x\n")

    ergebnis = bestand.rufe("objekte")

    assert (ergebnis.returncode, ergebnis.stderr) == (0, "")
    assert _zahlen(ergebnis) == {
        "bewerbung": 2, "stelle": 1, "quelle": 1, "aussage": 2, "projekt": 1,
    }


def test_verweis_ins_leere_nennt_datei_und_feld(bestand):
    aussage = KIESEL["aussagen/deploy.yaml"]
    bestand.lege(
        "aussagen/deploy.yaml", {**aussage, "quellen": ["quelle:lob", "quelle:weg"]},
    )

    ergebnis = bestand.rufe("objekte")

    assert ergebnis.returncode == 1
    assert ergebnis.stderr == (
        "Fehler: aussagen/deploy.yaml: quellen.1: Verweis ins Leere\n"
    )
    assert _zahlen(ergebnis)["aussage"] == 2


@pytest.mark.parametrize(("inhalt", "meldung"), [
    ({"art": "stelle", "id": "neu", "text": "x", "rolle": GEHEIM},
     "stellen/neu.yaml: rolle: unbekanntes Feld"),
    ({"art": "stelle", "text": GEHEIM}, "stellen/neu.yaml: id: fehlt"),
    ({"art": GEHEIM, "id": "neu", "text": "x"},
     "stellen/neu.yaml: art: stelle erwartet"),
    ({"art": "stelle", "id": "alt", "text": "x"},
     "stellen/neu.yaml: id: nicht der Dateiname"),
    (f"text: [{GEHEIM}", "stellen/neu.yaml ist kein gültiges YAML"),
])
def test_ungueltige_datei_haelt_die_uebrigen_nicht_auf(bestand, inhalt, meldung):
    bestand.lege("stellen/neu.yaml", inhalt)

    objekte, suchen = bestand.rufe("objekte"), bestand.rufe("suchen", "--art", "stelle")

    for ergebnis in (objekte, suchen):
        assert ergebnis.returncode == 1
        assert ergebnis.stderr == f"Fehler: {meldung}\n"
    assert _zahlen(objekte) == {
        "bewerbung": 2, "stelle": 1, "quelle": 1, "aussage": 2, "projekt": 1,
    }
    assert _treffer(suchen) == {"stelle:kiesel-dev": "stellen/kiesel-dev.yaml"}


def test_verweis_auf_eine_ungueltige_datei_zeigt_nicht_ins_leere(bestand):
    bestand.lege("stellen/kiesel-dev.yaml", {"art": "stelle", "id": "kiesel-dev"})

    ergebnis = bestand.rufe("objekte")

    assert ergebnis.stderr == "Fehler: stellen/kiesel-dev.yaml: text: fehlt\n"


def test_projektdatei_alter_form_ist_ungueltig(bestand):
    alt = {n: w for n, w in KIESEL["projekte/kiesel.yaml"].items()
           if n not in ("art", "id")}
    bestand.lege("projekte/kiesel.yaml", {"name": "kiesel", **alt})

    ergebnis = bestand.rufe("objekte")

    assert ergebnis.returncode == 1
    for meldung in ("art: fehlt", "id: fehlt", "name: unbekanntes Feld"):
        assert meldung in ergebnis.stderr


# suchen
@pytest.mark.parametrize(("text", "treffer"), [
    ("zweite bew", {"bewerbung:0002": "bewerbungen/0002/akte.yaml"}),
    ("GRÖSSE", {"stelle:kiesel-dev": "stellen/kiesel-dev.yaml"}),
    ("lob vom", {"quelle:lob": "quellen/lob.yaml"}),
    ("baut deploys", {"aussage:deploy": "aussagen/deploy.yaml"}),
    ("sortiert steine", {"projekt:kiesel": "projekte/kiesel.yaml"}),
])
def test_text_findet_objekte_jeder_art(bestand, text, treffer):
    assert bestand.treffer(text) == treffer


def test_art_und_verweis_grenzen_ein_und_gelten_zusammen(bestand):
    assert set(bestand.treffer("--art", "aussage")) == {
        "aussage:deploy", "aussage:leitung",
    }
    assert set(bestand.treffer("--verweis", "projekt:kiesel")) == {
        "quelle:lob", "aussage:deploy",
    }
    assert set(bestand.treffer("team")) == {"quelle:lob", "aussage:leitung"}
    assert set(bestand.treffer("team", "--verweis", "projekt:kiesel")) == {"quelle:lob"}
    assert set(bestand.treffer("team", "--art", "aussage")) == {"aussage:leitung"}


def test_ohne_treffer_meldung_und_exitcode_0(bestand):
    ergebnis = bestand.rufe("suchen", "gibt es nicht")

    assert ergebnis.returncode == 0
    assert "Kein Objekt gefunden." in ergebnis.stdout


@pytest.mark.parametrize(("argumente", "exitcode", "meldung"), [
    ([], 1, "suchen braucht TEXT, --art oder --verweis"),
    ([""], 1, "suchen braucht TEXT, --art oder --verweis"),
    (["--art", "firma"], 2, "--art"),
    (["--verweis", "kiesel"], 2, "ART:ID erwartet"),
])
def test_falsche_angaben(bestand, argumente, exitcode, meldung):
    ergebnis = bestand.rufe("suchen", *argumente)

    assert ergebnis.returncode == exitcode
    assert meldung in ergebnis.stderr


def test_zweiter_datenordner_ohne_aenderung_am_paket(bestand, tmp_path):
    zweiter = Bestand(tmp_path / "moos", MOOS)

    ergebnis = zweiter.rufe("objekte")

    assert ergebnis.returncode == 0
    assert _zahlen(ergebnis) == {
        "bewerbung": 0, "stelle": 1, "quelle": 0, "aussage": 0, "projekt": 0,
    }
    assert zweiter.treffer("moos") == {"stelle:moos": "stellen/moos.yaml"}
    assert bestand.treffer("moos pflegen") == {}
