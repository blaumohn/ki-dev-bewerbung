"""Der Startbefehl als eigener Prozess; nur die Rollen sind mocks."""

import ast
import hashlib
import json
import os
import re
import shlex
import shutil
import subprocess
import sys
import tomllib
from pathlib import Path

import pytest
from ablauf_hilfen import OHNE_ALARM, OHNE_EINDRUCK, VORAB, mit_vorab
from eingabe_hilfen import SPRACHEN
from ki_dev.runner.profile import load_profile

from bewerbung import start
from bewerbung.daten import (
    Orte,
    StartFehler,
    bewerbung_schreiben,
    eingaben_kopieren,
    eingaben_pruefen,
    orte_lesen,
)

WURZEL = Path(__file__).resolve().parent.parent
FALL = WURZEL / "beispiele" / "fall"
ANTWORT = {
    "event": "done",
    "vorschlag": {
        "aussagen": [
            {"text": "Text.", "beleg": "lebenslauf:kenntnisse.0.wert",
             "wert": 5, "anforderung": "Python"}
        ]
    },
    "bogen": "anschreiben", "sprache": "de",
    "lebenslauf": {
        "basis": "lebenslauf",
        "auswahl": {},
        "frei": {"lebenslauf:motivation": "Freier Text."},
    },
}
BRIEF = {
    "event": "done",
    "plaetze": {"stelle": "Text.", "bezug": "Text.", "erfahrung": "Text."},
    "email": {
        "kanal": "ausgeschlossen", "fundstelle": "in Python weiterentwickeln",
        "an": None, "kennzahl": None, "stellentitel": None, "betreff": None,
        "text": None,
    },
}
OHNE_BEFUND = {"event": "done", "befunde": [], "unsupported": []}
BEISPIELCONFIG = (WURZEL / "beispiele" / "config.toml").read_text("utf-8")


def _rolle(name, *antworten):
    texte = json.dumps(
        [json.dumps(a) for a in antworten], ensure_ascii=False
    )
    return f'[{name}]\nexecutor = "mock"\nanswers = {texte}\n'


# Der Prüfer steht zuletzt: Ein angehängtes Feld gilt für ihn.
PRUEFER = _rolle("schreiber", BRIEF) + _rolle("korrektor") + _rolle("uebersetzer") + (
    _rolle("letter_checker", *OHNE_ALARM) + _rolle("blind_reader", *OHNE_EINDRUCK)
    + _rolle("pruefer", OHNE_BEFUND))
PROFIL = _rolle("auswaehler", ANTWORT, VORAB) + PRUEFER


class Anwender:
    """HOME, Config und Datenordner unter ``wurzel``."""

    def __init__(self, wurzel):
        self.wurzel = wurzel
        self.daten = wurzel / "daten"
        self.config = wurzel / "config" / "ki-dev-bewerbung"
        self.daten.mkdir()
        self.config.mkdir(parents=True)
        for name in ("lebenslauf.yaml", "anschreiben.md"):
            shutil.copyfile(FALL / name, self.daten / name)
        self.stelle = wurzel / "anzeige.txt"
        shutil.copyfile(FALL / "stelle.md", self.stelle)
        self.schreibe(
            "config.toml", f'daten = "{self.daten}"\n{BEISPIELCONFIG}'
        )
        self.schreibe("profil.toml", PROFIL)
        self.env = {
            n: w for n, w in os.environ.items()
            if not n.startswith(("BEADS_", "BD_", "GIT_", "XDG_"))
        }
        self.env["HOME"] = str(wurzel)
        for name in ("CONFIG", "DATA", "STATE", "CACHE"):
            ordner = wurzel / name.lower()
            self.env[f"XDG_{name}_HOME"] = str(ordner)
        for rolle in ("AUTHOR", "COMMITTER"):
            self.env[f"GIT_{rolle}_NAME"] = "Test"
            self.env[f"GIT_{rolle}_EMAIL"] = "test@example.org"

    def schreibe(self, name, text):
        (self.config / name).write_text(text, "utf-8")

    def rufe(self, *argumente, **env):
        return mit_vorab(self, argumente, lambda: subprocess.run(
            [sys.executable, "-m", "bewerbung", *map(str, argumente)],
            cwd=WURZEL, env={**self.env, **env}, capture_output=True,
            text=True, check=False, timeout=180,
        ))

    def starte(self, *argumente, **env):
        return self.rufe("start", self.stelle, *argumente, **env)

    def stand(self, *ordner):
        """Alle Dateien und Ordner mit Inhalt."""
        dateien = sorted(
            p for o in ordner or [self.daten] for p in [o, *o.rglob("*")]
        )
        return {
            p: hashlib.sha256(p.read_bytes()).hexdigest()
            if p.is_file() and not p.is_symlink() else None
            for p in dateien
        }

    def ersatz(self, name, bedingung):
        """PATH mit Ersatz für ``name``, der nur bei Bedingung scheitert."""
        ordner = self.wurzel / "ersatz"
        ordner.mkdir()
        skript = ordner / name
        skript.write_text(
            f'#!/bin/sh\nif {bedingung}; then echo kaputt >&2; exit 1; fi\n'
            f'exec {shlex.quote(shutil.which(name))} "$@"\n'
        )
        skript.chmod(0o755)
        return f"{ordner}{os.pathsep}{self.env['PATH']}"


def _zeile(text, name):
    return re.search(rf"^{name}: (.*)$", text, re.MULTILINE)[1]


@pytest.fixture
def anwender(tmp_path):
    return Anwender(tmp_path)


@pytest.fixture(scope="module")
def zwei_bewerbungen(tmp_path_factory):
    """Zwei Aufrufe; Stand von 0001 nach dem ersten."""
    anwender = Anwender(tmp_path_factory.mktemp("start"))
    erster = anwender.starte("--titel", "Erste")
    ordner = [
        anwender.daten / "bewerbungen" / "0001",
        anwender.daten / "basis" / "0001",
    ]
    vorher = anwender.stand(*ordner)
    # Ohne Antwort der Auswahl endet der zweite Lauf früh.
    anwender.schreibe("profil.toml", _rolle("auswaehler") + PRUEFER)
    anwender.starte()
    return anwender, erster, vorher, anwender.stand(*ordner)


def test_lauf_haelt_zur_freigabe_mit_ausgabe(zwei_bewerbungen):
    anwender, erster, _, _ = zwei_bewerbungen
    assert erster.returncode == 0, erster.stderr
    status = json.loads(erster.stdout[erster.stdout.index("\n{"):])
    assert (status["status"], status["state"]) == (
        "awaiting_input", "freigabe",
    )
    arbeit = anwender.daten / "bewerbungen" / "0001"
    assert {p.name for p in (arbeit / "ausgabe").iterdir()} == {
        "vorschlag.yaml", "anschreiben.md", "lebenslauf.yaml", "restliste.yaml",
    }
    assert (arbeit / "stelle.md").read_bytes() == (
        anwender.stelle.read_bytes()
    )


def test_arbeitsordner_ist_arbeitsbaum_der_basis(zwei_bewerbungen):
    anwender, *_ = zwei_bewerbungen
    arbeit = anwender.daten / "bewerbungen" / "0001"
    basis = anwender.daten / "basis" / "0001"
    gemeinsam = subprocess.run(
        ["git", "rev-parse", "--path-format=absolute", "--git-common-dir"],
        cwd=arbeit, env=anwender.env, capture_output=True, text=True,
        check=True,
    ).stdout.strip()
    assert Path(gemeinsam) == (basis / ".git").resolve()
    assert (arbeit / ".git").is_file()
    assert not any(p.is_dir() for p in arbeit.rglob(".git"))


def test_zweiter_aufruf_legt_0002_an(zwei_bewerbungen):
    anwender, _, vorher, nachher = zwei_bewerbungen
    assert vorher == nachher
    for ordner in ("bewerbungen", "basis"):
        assert (anwender.daten / ordner / "0002").is_dir()
    assert (anwender.daten / "profile" / "0002.toml").is_file()


def test_pfade_in_start_und_pfad(zwei_bewerbungen):
    anwender, erster, _, _ = zwei_bewerbungen
    pfad = anwender.rufe("pfad")
    assert pfad.returncode == 0
    for name, ort in [
        ("Config", anwender.config / "config.toml"),
        ("Profil", anwender.config / "profil.toml"),
        ("Datenordner", anwender.daten),
        ("Läufe", anwender.daten / "laeufe"),
    ]:
        assert _zeile(pfad.stdout, name) == str(ort)
        assert _zeile(erster.stdout, name) == str(ort)
    arbeit = anwender.daten / "bewerbungen"
    assert _zeile(erster.stdout, "Arbeitsordner") == str(arbeit / "0001")
    for nummer in ("0001", "0002"):
        assert _zeile(pfad.stdout, f"Bewerbung {nummer}") == str(
            arbeit / nummer
        )


def test_fortsetzen_geht_aus_anderem_ordner(zwei_bewerbungen):
    anwender, erster, _, _ = zwei_bewerbungen
    ergebnis = subprocess.run(
        shlex.split(_zeile(erster.stdout, "Fortsetzen")),
        cwd=anwender.wurzel, env=anwender.env, capture_output=True,
        text=True, check=False, timeout=120,
    )
    assert ergebnis.returncode == 0, ergebnis.stderr
    assert json.loads(ergebnis.stdout)["state"] == "finished"


@pytest.mark.parametrize(("zeile", "ereignis"), [
    ("Ändern", "aendern"), ("Brief ändern", "brief_aendern")])
def test_start_zeigt_aendern_mit_hinweis(zwei_bewerbungen, zeile, ereignis):
    _, erster, _, _ = zwei_bewerbungen
    fortsetzen = shlex.split(_zeile(erster.stdout, "Fortsetzen"))
    befehl = shlex.split(_zeile(erster.stdout, zeile))
    stelle = fortsetzen.index("--answer") + 1
    assert json.loads(befehl[stelle]) == {
        "event": ereignis, "hinweis": "Anschreiben kürzer, drei Absätze."}
    befehl[stelle] = fortsetzen[stelle]  # sonst gleicht er dem Fortsetzen
    assert befehl == fortsetzen


def test_ohne_config_gilt_der_beispielordner(anwender):
    (anwender.config / "config.toml").unlink()
    (anwender.config / "profil.toml").unlink()
    # Der Start scheitert am fehlenden Profil und legt so nichts an.
    for ergebnis in (anwender.rufe("pfad"), anwender.starte()):
        assert "Ohne config.toml gilt der Beispielordner" in ergebnis.stdout
        assert _zeile(ergebnis.stdout, "Datenordner") == str(FALL)
        assert _zeile(ergebnis.stdout, "Schema") == str(BEISPIELSCHEMA)


# ki_dev ist in diesem Python nicht importierbar; das Repo liegt vorn.
OHNE_KI_DEV = (
    "import runpy, sys; sys.modules['ki_dev'] = None; "
    f"sys.path.insert(0, {str(WURZEL)!r}); "
    "runpy.run_module('bewerbung', run_name='__main__')"
)


def _importe(datei):
    """Oberste Namen aller absoluten Importe einer Datei."""
    namen = set()
    for knoten in ast.walk(ast.parse(datei.read_text("utf-8"))):
        if isinstance(knoten, ast.Import):
            namen |= {a.name.split(".")[0] for a in knoten.names}
        elif isinstance(knoten, ast.ImportFrom) and not knoten.level:
            namen.add(knoten.module.split(".")[0])
    return namen


def test_abhaengigkeit_nur_von_bewerbung_zu_bewerbung_ops():
    ablauf = sorted((WURZEL / "bewerbung_ops").glob("*.py"))
    befehl = sorted((WURZEL / "bewerbung").glob("*.py"))
    assert ablauf and befehl
    for datei in ablauf:
        assert "bewerbung" not in _importe(datei), datei.name
    for datei in befehl:
        assert "ki_dev" not in _importe(datei), datei.name
        assert "ki_dev" not in datei.read_text("utf-8"), datei.name


def test_hilfe_nennt_python_m_bewerbung(anwender):
    ergebnis = anwender.rufe("--help")

    assert ergebnis.returncode == 0, ergebnis.stderr
    assert ergebnis.stdout.startswith("usage: python -m bewerbung [-h]")


def test_bewerbung_ops_ist_kein_befehl(anwender):
    ergebnis = subprocess.run(
        [sys.executable, "-m", "bewerbung_ops", "pfad"],
        cwd=WURZEL, env=anwender.env, capture_output=True, text=True,
        check=False, timeout=60,
    )

    assert ergebnis.returncode != 0
    assert "cannot be directly executed" in ergebnis.stderr
    assert "Datenordner" not in ergebnis.stdout
    for name in ("__main__.py", "start.py", "daten.py"):
        assert not (WURZEL / "bewerbung_ops" / name).exists(), name


def test_pfad_und_start_laufen_ohne_ki_dev(anwender):
    def rufe(*argumente):
        return subprocess.run(
            [sys.executable, "-I", "-c", OHNE_KI_DEV, *map(str, argumente)],
            cwd=anwender.wurzel, env=anwender.env, capture_output=True,
            text=True, check=False, timeout=180,
        )

    pfad = rufe("pfad")
    assert pfad.returncode == 0, pfad.stderr
    assert _zeile(pfad.stdout, "Datenordner") == str(anwender.daten)
    stelle = anwender.stelle
    ergebnis = mit_vorab(anwender, ("start",), lambda: rufe("start", stelle))

    assert ergebnis.returncode == 0, ergebnis.stderr
    status = json.loads(ergebnis.stdout[ergebnis.stdout.index("\n{"):])
    assert status["state"] == "freigabe"
    assert (anwender.daten / "laeufe" / "0001").is_dir()


@pytest.mark.parametrize(
    ("zusatz", "genannt"),
    [
        ('[container]\nlauncher = "/fehlt"\n', "container.launcher: /fehlt"),
        ('executable = 1\n', "pruefer.executable"),
    ],
    ids=["launcher", "feld"],
)
def test_profil_das_ki_dev_ablehnt_wird_aufgeraeumt(
    anwender, zusatz, genannt
):
    assert shutil.which("ki-dev", path=anwender.env["PATH"])
    anwender.schreibe("profil.toml", PROFIL + zusatz)
    vorher = anwender.stand()

    ergebnis = anwender.starte()

    assert ergebnis.returncode == 1
    assert genannt in ergebnis.stderr
    assert "Ablauf starten" in ergebnis.stderr
    assert "Traceback" not in ergebnis.stderr
    for ordner in ("bewerbungen", "basis", "profile", "laeufe"):
        assert not (anwender.daten / ordner).exists(), ordner
    assert anwender.stand() == vorher


def test_nummer_ist_auch_unter_laeufe_und_profile_frei(tmp_path):
    orte = Orte(tmp_path / "config.toml", tmp_path, config_fehlt=False)
    (tmp_path / "bewerbungen" / "0001").mkdir(parents=True)
    (tmp_path / "laeufe" / "0002").mkdir(parents=True)
    (tmp_path / "profile").mkdir()
    (tmp_path / "profile" / "0003.toml").write_text("", "utf-8")

    assert orte.naechste_nummer() == "0004"


def test_muster_profil_ist_gueltig(tmp_path):
    muster = (WURZEL / "beispiele" / "profil.toml").read_text("utf-8")
    ziel = tmp_path / "profil.toml"
    ziel.write_text(start._profil(muster, tmp_path, tmp_path, "0001"))
    assert load_profile(ziel).container == {}


def _ohne(name):
    return lambda a: (a.daten / name).unlink()


def _link(ort):
    def tun(anwender):
        pfad = ort(anwender)
        ziel = anwender.wurzel / "echt"
        pfad.rename(ziel)
        pfad.symlink_to(ziel)
    return tun


def _profil(text):
    return lambda a: a.schreibe("profil.toml", text)


def _config(text):
    return lambda a: a.schreibe("config.toml", text.replace("@D", str(a.daten)))


def _vermerk(toml):
    """Config mit Datenordner und ``vermerk = toml``."""
    return lambda a: a.schreibe(
        "config.toml", f'daten = "{a.daten}"\nvermerk = {toml}\n'
    )


SPRACHBOEGEN = WURZEL / "beispiele" / "mehrere" / "anschreiben"
ZWOELF = json.dumps([f"M{n}" for n in range(1, 13)])
# Wie ZWOELF, aber ein Monat mit Klammer oder nur aus Leerraum.
MIT_KLAMMER = json.dumps([f"M{n}" for n in range(1, 12)] + ["M{12}"])
MIT_LEERRAUM = json.dumps([f"M{n}" for n in range(1, 12)] + [" "])


def _sprachen(eintrag, sprache="de"):
    """Config mit Datenordner und dem Eintrag ``[sprachen.SPRACHE]``."""
    return lambda a: a.schreibe(
        "config.toml",
        f'daten = "{a.daten}"\n[sprachen.{sprache}]\n{eintrag}\n',
    )


def _sprachordner(anwender):
    (anwender.daten / "anschreiben.md").unlink()
    ordner = anwender.daten / "anschreiben"
    shutil.copytree(SPRACHBOEGEN, ordner)
    return ordner


def _md_neben_sprachordnern(anwender):
    (_sprachordner(anwender) / "web.md").write_text("W", "utf-8")


@pytest.mark.parametrize(
    ("aendern", "genannt"),
    [
        (lambda a: a.stelle.unlink(), "anzeige.txt"),
        (_ohne("lebenslauf.yaml"), "lebenslauf.yaml"),
        (_ohne("anschreiben.md"), "anschreiben.md"),
        (lambda a: (a.daten / "anschreiben").mkdir(), "anschreiben.md"),
        (lambda a: (a.daten / "lebenslauf").mkdir(), "lebenslauf.yaml"),
        (_link(lambda a: a.stelle), "anzeige.txt"),
        (_link(lambda a: a.daten / "lebenslauf.yaml"), "lebenslauf.yaml"),
        (_link(lambda a: a.daten / "anschreiben.md"), "anschreiben.md"),
        (_link(lambda a: a.config / "config.toml"), "config.toml"),
        (_link(lambda a: a.config / "profil.toml"), "profil.toml"),
        (_link(lambda a: a.daten), "daten"),
        (lambda a: (a.config / "profil.toml").unlink(), "profil.toml"),
        (_profil("kein toml"), "profil.toml"),
        (_profil(PRUEFER), "auswaehler"),
        (_profil('workdir = "/x"\n' + PROFIL), "workdir"),
        (_profil('access_profile = "write"\n' + PROFIL), "access_profile"),
        (_profil(PROFIL + "[finalization]\n"), "finalization"),
        (_profil(PROFIL + "[params]\n"), "params"),
        (_config("kein toml"), "config.toml"),
        (_config('daten = "relativ"\n'), "daten"),
        (_config('daten = "/fehlt/ganz"\n'), "/fehlt/ganz"),
        (_config('daten = "@D"\ndateien = "/x"\n'), "dateien"),
        (_config('daten = "@D"\nschema = "relativ.json"\n'), "schema"),
        (_config('daten = "@D"\nschema = "/fehlt/s.json"\n'), "/fehlt/s.json"),
        (_vermerk('"Gebaut mit {{link.ablauf}}."'),
         "anschreiben/<sprache>/bausteine/vermerk.md"),
        (_vermerk('"x"'), "{{baustein.vermerk}}"),
        (_md_neben_sprachordnern, "anschreiben/web.md: neben Sprachordnern"),
        (_sprachen('monate = ["a"]\ndatum = "{tag}"'), "sprachen.de.monate"),
        (_sprachen(f"monate = {ZWOELF}\ndatum = 1"), "sprachen.de.datum"),
        (_sprachen(f'monate = {ZWOELF}\ndatum = "{{tag:02}}"'),
         "sprachen.de.datum"),
        (_sprachen(f'monate = {ZWOELF}\ndatum = "{{woche}}"'),
         "sprachen.de.datum"),
        (_sprachen(f'monate = {ZWOELF}\ndatum = "{{{{tag}}}}"'),
         "sprachen.de.datum"),
        (_sprachen('datum = "{tag}"'), "sprachen.de.monate: fehlt"),
        (_sprachen(f'monate = {ZWOELF}\ndatum = "{{tag}}"\nx = 1'),
         "sprachen.de.x"),
        (_sprachen(f'monate = {ZWOELF}\ndatum = "{{tag}}"', "deu"),
         "sprachen.deu"),
        (_sprachen(f"monate = {MIT_KLAMMER}\ndatum = \"{{tag}}\""),
         "sprachen.de.monate"),
        (_sprachen(f"monate = {MIT_LEERRAUM}\ndatum = \"{{tag}}\""),
         "sprachen.de.monate"),
        (_sprachen(f'monate = {ZWOELF}\ndatum = ""'), "sprachen.de.datum"),
        (_sprachen(f'monate = {ZWOELF}\ndatum = "  "'), "sprachen.de.datum"),
        (_config('daten = "@D"\nsprachen = "de"\n'), "sprachen"),
    ],
)
def test_fehler_vor_dem_anlegen(anwender, aendern, genannt):
    aendern(anwender)
    vorher = anwender.stand(anwender.wurzel)

    ergebnis = anwender.starte()

    assert ergebnis.returncode == 1
    assert genannt in ergebnis.stderr
    assert "Traceback" not in ergebnis.stderr
    assert anwender.stand(anwender.wurzel) == vorher


def _profile_ist_datei(anwender):
    (anwender.daten / "profile").write_text("belegt", "utf-8")
    return {}


@pytest.mark.parametrize(
    ("stoeren", "schritt"),
    [
        (lambda a: {"PATH": a.ersatz("bd", '[ "$1" = init ]')},
         "Basis-Repo anlegen"),
        (lambda a: {"PATH": a.ersatz("bd", '[ "$1" = update ]')},
         "Vorgang beschreiben"),
        (lambda a: {"PATH": a.ersatz(
            "git", 'echo "$*" | grep -q "worktree add"')},
         "Arbeitsbaum anlegen"),
        (_profile_ist_datei, "Profil schreiben"),
    ],
    ids=["init", "update", "arbeitsbaum", "profil"],
)
@pytest.mark.parametrize("fremd", [True, False], ids=["neben-0001", "leer"])
def test_gescheiterter_schritt_wird_aufgeraeumt(
    anwender, stoeren, schritt, fremd
):
    if fremd:
        andere = anwender.daten / "bewerbungen" / "0001"
        andere.mkdir(parents=True)
        (andere / "notiz.md").write_text("bleibt", "utf-8")
    env = stoeren(anwender)
    vorher = anwender.stand()

    ergebnis = anwender.starte(**env)

    assert ergebnis.returncode == 1
    assert schritt in ergebnis.stderr
    assert "Traceback" not in ergebnis.stderr
    assert anwender.stand() == vorher


def test_lebenslauf_und_projekte_werden_unveraendert_kopiert(tmp_path):
    daten, ziel = tmp_path / "daten", tmp_path / "ziel"
    for ordner in (daten / "lebenslauf", daten / "projekte", ziel):
        ordner.mkdir(parents=True)
    (daten / "anschreiben.md").write_text("V", "utf-8")
    stelle = tmp_path / "s.txt"
    stelle.write_text("S", "utf-8")
    with pytest.raises(StartFehler, match="keine YAML"):
        eingaben_pruefen(stelle, daten)
    fassung = daten / "lebenslauf" / "web.yaml"
    fassung.write_bytes(b"a:  1 # Kommentar\n")
    (daten / "projekte" / "kiesel.yaml").write_bytes(b"name:  kiesel # x\n")

    eingaben_kopieren(eingaben_pruefen(stelle, daten), ziel)

    assert (ziel / "lebenslauf" / "web.yaml").read_bytes() == fassung.read_bytes()
    assert (ziel / "eingabe/projekte/kiesel.yaml").read_bytes() == b"name:  kiesel # x\n"
    assert (ziel / "stelle.md").read_text("utf-8") == "S"
    (daten / "lebenslauf" / "alt.yaml").symlink_to(fassung)
    with pytest.raises(StartFehler, match="alt.yaml"):
        eingaben_pruefen(stelle, daten)


BEISPIELSCHEMA = WURZEL / "beispiele" / "schemas" / "lebenslauf.schema.json"
# Alle Pflichtangaben des Beispielschemas; der Sprache fehlt die Stufe.
OHNE_STUFE = """\
titel: Entwicklerin
motivation: Gute Software.
kenntnisse: []
berufserfahrung: []
sprachen:
  - sprache: Deutsch{stufe}
ausbildung: []
interessen: []
"""


def _mit_schema(anwender, schema=BEISPIELSCHEMA):
    anwender.schreibe(
        "config.toml", f'daten = "{anwender.daten}"\nschema = "{schema}"\n'
    )


def test_pfad_zeigt_schema(anwender):
    assert _zeile(anwender.rufe("pfad").stdout, "Schema") == "kein Schema"
    _mit_schema(anwender)

    assert _zeile(anwender.rufe("pfad").stdout, "Schema") == str(
        BEISPIELSCHEMA
    )


@pytest.mark.parametrize("stufe", [False, True], ids=["ohne", "mit"])
def test_fassung_gegen_schema_haelt_vor_dem_ersten_aufruf(anwender, stufe):
    _mit_schema(anwender)
    fassung = OHNE_STUFE.format(
        stufe="\n    stufe: Muttersprache" if stufe else ""
    )
    (anwender.daten / "lebenslauf.yaml").write_text(fassung, "utf-8")

    ergebnis = anwender.starte()

    status = json.loads(ergebnis.stdout[ergebnis.stdout.index("\n{"):])
    arbeit = anwender.daten / "bewerbungen" / "0001"
    assert sorted(
        str(p.relative_to(arbeit)) for p in (arbeit / "eingabe").rglob("*")) == [
        "eingabe/ablauf.json", "eingabe/aussagen",
        "eingabe/aussagen/belegt.yaml", "eingabe/aussagen/offen.yaml",
        "eingabe/bewerbung.json", "eingabe/schema", "eingabe/schema.txt",
        "eingabe/schema/common.schema.json",
        "eingabe/schema/lebenslauf.schema.json", "eingabe/sprachen.json",
    ]
    uebergaben = anwender.daten / "laeufe" / "0001" / "handoffs" / "turns"
    if stufe:
        # Weiter als einlesen: Die Antwort passt nicht zu dieser Fassung.
        assert status["state"] == "auswahl"
        assert uebergaben.exists()
        return
    assert (status["status"], status["state"]) == ("stopped", "einlesen")
    meldung = json.dumps(status, ensure_ascii=False)
    assert "lebenslauf.yaml verletzt das Schema" in meldung
    assert "bei sprachen.0: Regel required: 'stufe'" in meldung
    assert not uebergaben.exists()


def test_fehlende_verwiesene_datei_wird_gemeldet_und_aufgeraeumt(anwender):
    schemas = anwender.wurzel / "schemas"
    shutil.copytree(BEISPIELSCHEMA.parent, schemas)
    (schemas / "common.schema.json").unlink()
    _mit_schema(anwender, schemas / "lebenslauf.schema.json")
    vorher = anwender.stand(anwender.wurzel)

    ergebnis = anwender.starte()

    assert ergebnis.returncode == 1
    assert "common.schema.json fehlt" in ergebnis.stderr
    assert "Traceback" not in ergebnis.stderr
    for ordner in ("bewerbungen", "basis", "profile", "laeufe"):
        assert not (anwender.daten / ordner).exists(), ordner
    assert anwender.stand(anwender.wurzel) == vorher


def test_scheitert_schema_kopieren_bleibt_nichts(anwender, monkeypatch):
    _mit_schema(anwender)
    for name in list(os.environ):
        if name not in anwender.env:
            monkeypatch.delenv(name)
    for name, wert in anwender.env.items():
        monkeypatch.setenv(name, wert)

    def scheitern(*_):
        raise OSError("Platte voll")

    monkeypatch.setattr(start, "schema_kopieren", scheitern)
    with pytest.raises(StartFehler, match="Schema kopieren: Platte voll"):
        start.starten(orte_lesen(), anwender.stelle, None, 60000)

    for ordner in ("bewerbungen", "basis", "profile", "laeufe"):
        assert not (anwender.daten / ordner).exists(), ordner


def test_ordner_anschreiben_wird_mitkopiert(tmp_path):
    daten, ziel = tmp_path / "daten", tmp_path / "ziel"
    (daten / "anschreiben").mkdir(parents=True)
    ziel.mkdir()
    shutil.copyfile(FALL / "lebenslauf.yaml", daten / "lebenslauf.yaml")
    stelle = tmp_path / "s.txt"
    stelle.write_text("S", "utf-8")
    with pytest.raises(StartFehler, match="keine Markdown"):
        eingaben_pruefen(stelle, daten)
    for name in ("web", "test"):
        (daten / "anschreiben" / f"{name}.md").write_text(name, "utf-8")
    (daten / "anschreiben.md").write_text("B", "utf-8")
    with pytest.raises(StartFehler, match="nur eines geht"):
        eingaben_pruefen(stelle, daten)
    (daten / "anschreiben.md").unlink()

    eingaben_kopieren(eingaben_pruefen(stelle, daten), ziel)

    kopiert = sorted(p.name for p in (ziel / "anschreiben").iterdir())
    assert kopiert == ["test.md", "web.md"]
    assert not (ziel / "anschreiben.md").exists()


def test_sprachordner_werden_angenommen_und_mitkopiert(tmp_path):
    daten, ziel = tmp_path / "daten", tmp_path / "ziel"
    daten.mkdir()
    ziel.mkdir()
    shutil.copyfile(FALL / "lebenslauf.yaml", daten / "lebenslauf.yaml")
    shutil.copytree(SPRACHBOEGEN, daten / "anschreiben")
    stelle = tmp_path / "s.txt"
    stelle.write_text("S", "utf-8")

    eingaben_kopieren(eingaben_pruefen(stelle, daten), ziel)

    kopiert = sorted(
        str(p.relative_to(ziel / "anschreiben"))
        for p in (ziel / "anschreiben").rglob("*.md")
    )
    assert kopiert == [
        "de/bausteine/gruss.md", "de/bausteine/kopf.md",
        "de/bausteine/vermerk.md", "de/leitlinien-auswaehler.md",
        "de/leitlinien-schreiber.md", "de/web.md", "en/bausteine/gruss.md",
        "en/bausteine/kopf.md", "en/bausteine/vermerk.md", "en/web.md",
    ]


def test_lebenslauf_kennt_keine_sprachordner(tmp_path):
    daten = tmp_path / "daten"
    (daten / "lebenslauf" / "de").mkdir(parents=True)
    (daten / "lebenslauf" / "de" / "web.yaml").write_text("a: 1", "utf-8")
    (daten / "anschreiben.md").write_text("V", "utf-8")
    stelle = tmp_path / "s.txt"
    stelle.write_text("S", "utf-8")

    with pytest.raises(StartFehler, match="keine YAML"):
        eingaben_pruefen(stelle, daten)


def test_ohne_schema_nur_sprachen_titel_und_aussagen_unter_eingabe(anwender):
    ergebnis = anwender.starte()

    assert ergebnis.returncode == 0, ergebnis.stderr
    arbeit = anwender.daten / "bewerbungen" / "0001"
    assert sorted(p.name for p in (arbeit / "eingabe").iterdir()) == [
        "ablauf.json", "aussagen", "bewerbung.json", "sprachen.json",
    ]


def test_start_schreibt_titel_und_sprachen_nach_eingabe(zwei_bewerbungen):
    anwender, *_ = zwei_bewerbungen
    for nummer, titel in (("0001", "Erste"), ("0002", "Bewerbung 0002")):
        eingabe = anwender.daten / "bewerbungen" / nummer / "eingabe"
        assert json.loads(
            (eingabe / "bewerbung.json").read_text("utf-8")
        ) == {"titel": titel}
        assert json.loads(
            (eingabe / "sprachen.json").read_text("utf-8")
        ) == SPRACHEN


@pytest.mark.parametrize("titel", ["a {{b", "a }}", "{{bewerbung.titel}}"])
def test_titel_mit_klammern_bricht_vor_dem_anlegen_ab(anwender, titel):
    vorher = anwender.stand(anwender.wurzel)

    ergebnis = anwender.starte("--titel", titel)

    assert ergebnis.returncode == 1
    assert "--titel enthält doppelte geschweifte Klammern" in ergebnis.stderr
    assert "Traceback" not in ergebnis.stderr
    assert anwender.stand(anwender.wurzel) == vorher


def test_ohne_config_gelten_die_mitgelieferten_sprachen(tmp_path, monkeypatch):
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path))

    orte = orte_lesen()

    assert orte.config_fehlt
    assert orte.sprachen == SPRACHEN


def test_config_ohne_sprachen_ergibt_die_mitgelieferten(tmp_path, monkeypatch):
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path))
    config = tmp_path / "ki-dev-bewerbung" / "config.toml"
    config.parent.mkdir()
    config.write_text(f'daten = "{tmp_path}"\n', "utf-8")

    assert orte_lesen().sprachen == SPRACHEN


def _runden(wert):
    """Config mit Datenordner und ``korrekturrunden = wert``."""
    return lambda a: a.schreibe(
        "config.toml",
        f'daten = "{a.daten}"\nkorrekturrunden = {wert}\n'
        f"{BEISPIELCONFIG}".replace("\nkorrekturrunden = 1\n", "\n"),
    )


@pytest.mark.parametrize("wert", ["-1", "1.5", '"1"', "true"])
def test_ungueltige_korrekturrunden_brechen_vor_dem_anlegen_ab(
    anwender, wert
):
    _runden(wert)(anwender)
    vorher = anwender.stand(anwender.wurzel)

    ergebnis = anwender.starte()

    assert ergebnis.returncode == 1
    assert "korrekturrunden: ganze Zahl ab 0 erwartet" in ergebnis.stderr
    assert "config.toml" in ergebnis.stderr
    assert "Traceback" not in ergebnis.stderr
    assert anwender.stand(anwender.wurzel) == vorher


@pytest.mark.parametrize(
    ("zeile", "erwartet"),
    [("korrekturrunden = 3\n", 3), ("korrekturrunden = 0\n", 0), ("", 1)],
    ids=["drei", "null", "vorgabe"],
)
def test_korrekturrunden_aus_der_config(tmp_path, monkeypatch, zeile, erwartet):
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path))
    config = tmp_path / "ki-dev-bewerbung" / "config.toml"
    config.parent.mkdir()
    config.write_text(f'daten = "{tmp_path}"\n{zeile}', "utf-8")
    orte = orte_lesen()
    bewerbung_schreiben(
        {}, "T", tmp_path, orte.korrekturrunden, "/c/T.yaml", reader_rounds=1,
        answers_file="/a/T.yaml")
    assert orte.korrekturrunden == erwartet
    ablauf = tmp_path / "eingabe" / "ablauf.json"
    assert json.loads(ablauf.read_text("utf-8")) == {
        "korrekturrunden": erwartet, "reader_rounds": 1,
        "confirmed_file": "/c/T.yaml", "answers_file": "/a/T.yaml"}


def test_ohne_config_gelten_die_korrekturrunden_der_beispiele(
    tmp_path, monkeypatch
):
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path))

    beispiel = tomllib.loads(BEISPIELCONFIG)["korrekturrunden"]
    assert orte_lesen().korrekturrunden == beispiel == 1


def test_start_schreibt_korrekturrunden_nach_eingabe(anwender):
    _runden(2)(anwender)
    ergebnis = anwender.starte()

    assert ergebnis.returncode == 0, ergebnis.stderr
    ablauf = anwender.daten / "bewerbungen" / "0001" / "eingabe" / "ablauf.json"
    erwartet = {"korrekturrunden": 2, "reader_rounds": 1, "confirmed_file": str(
        anwender.daten / "confirmed" / "0001.yaml"), "answers_file": str(
        anwender.daten / "antworten" / "0001.yaml")}
    assert json.loads(ablauf.read_text("utf-8")) == erwartet
