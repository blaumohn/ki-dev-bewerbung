"""Datei und Schema-Nummer der Datenbank: jeder Befehl, der sie öffnet."""

import shutil
import subprocess

import pytest
from ablage_hilfen import Ablage, git_ordner
from doku_hilfen import WURZEL
from objekt_hilfen import VOLL, ablegen, gespeichert, mit_sqlite3
from test_object_index import _zahlen
from test_start import Anwender

from bewerbung.__main__ import main
from bewerbung_ops import object_database
from bewerbung_ops.objects import read_objects, write_objects

BEFEHLE = [
    ["objekte"], ["suchen", "deploy"], ["zeigen", "aussage:deploy"], ["projekte"],
    ["uebernehmen"], ["urteil", "deploy"],
    ["urteil", "deploy", "--bestaetigt", "--grund", "Ja."],
]
ABLAUF_BEFEHLE = [["start"], ["revise", "0001", "--nur-pruefen"], ["probe"]]
KENNUNGEN = [" ".join(b[:3:2]) for b in BEFEHLE]


@pytest.fixture
def ablage(tmp_path):
    return Ablage(
        tmp_path / "a", {"confirmed/a.yaml": [{"text": "Neu."}]}, VOLL.values(),
        kiesel=git_ordner(tmp_path / "kiesel", {"README.md": "Kiesel.\n"}),
    )


@pytest.fixture(scope="module")
def anwender(tmp_path_factory):
    """Datenordner mit einer Bewerbung, einem Fall und je einem Objekt."""
    anwender = Anwender(tmp_path_factory.mktemp("ablauf"))
    ablegen(anwender.daten, *VOLL.values())
    assert anwender.starte("--sprache", "de").returncode == 0
    (anwender.daten / "faelle").mkdir()
    (anwender.daten / "faelle/a.toml").write_text(
        'nummer = "0001"\nmangel = "x"\ntreffer = ["x"]\n', "utf-8",
    )
    return anwender


def _hoehere_nummer(daten):
    mit_sqlite3(daten, "PRAGMA user_version = 99")


def _keine_datenbank(daten):
    (daten / "bewerbung.sqlite").write_text("Streng geheim.\n" * 99, "utf-8")


def _ordner(daten):
    (daten / "bewerbung.sqlite").unlink()
    (daten / "bewerbung.sqlite").mkdir()


FEHLER = [
    (_hoehere_nummer, "Schema-Nummer 99 ist höher als die des Pakets"),
    (_keine_datenbank, "bewerbung.sqlite: ist keine SQLite-Datenbank"),
    (_ordner, "bewerbung.sqlite: unable to open database file"),
]


@pytest.mark.parametrize("befehl", BEFEHLE, ids=KENNUNGEN)
@pytest.mark.parametrize(("stoeren", "meldung"), FEHLER)
def test_unlesbare_datenbank_haelt_und_bleibt(ablage, befehl, stoeren, meldung):
    stoeren(ablage.daten)
    vorher = ablage.stand()

    ergebnis = ablage.rufe(*befehl)

    assert ergebnis.returncode == 1
    assert meldung in ergebnis.stderr
    assert "geheim" not in ergebnis.stderr
    assert ablage.stand() == vorher


@pytest.mark.parametrize("befehl", ABLAUF_BEFEHLE, ids=lambda b: b[0])
@pytest.mark.parametrize(("stoeren", "meldung"), FEHLER[:2])
def test_unlesbare_datenbank_haelt_vor_der_bewerbung(
    anwender, befehl, stoeren, meldung,
):
    datei = anwender.daten / "bewerbung.sqlite"
    gut = datei.read_bytes()
    stoeren(anwender.daten)
    vorher = anwender.stand()
    try:
        argumente = [*befehl, anwender.stelle] if befehl == ["start"] else befehl
        ergebnis = anwender.rufe(*argumente)

        assert ergebnis.returncode == 1
        assert meldung in ergebnis.stderr
        assert "Traceback" not in ergebnis.stderr
        assert anwender.stand() == vorher
    finally:
        datei.write_bytes(gut)


# Anheben
@pytest.fixture
def zweites_schema(tmp_path, monkeypatch):
    """Das Paket kennt danach auch die Schema-Nummer 2."""
    ordner = tmp_path / "schema"
    shutil.copytree(object_database.SCHEMA_FOLDER, ordner)
    (ordner / "002_note.sql").write_text(
        "ALTER TABLE quelle ADD COLUMN note TEXT;\n"
        "CREATE TABLE note (id TEXT NOT NULL PRIMARY KEY);\n", "utf-8",
    )
    monkeypatch.setattr(object_database, "SCHEMA_FOLDER", ordner)
    return ordner


def _nummer(daten):
    return mit_sqlite3(daten, "PRAGMA user_version")[0][0]


@pytest.mark.parametrize("befehl", BEFEHLE[:-1], ids=KENNUNGEN[:-1])
def test_niedrigere_nummer_wird_angehoben(ablage, befehl, monkeypatch, request):
    monkeypatch.setenv("XDG_CONFIG_HOME", str(ablage.wurzel / "config"))
    vorher = gespeichert(ablage.daten)
    assert _nummer(ablage.daten) == 1
    request.getfixturevalue("zweites_schema")

    assert main(befehl) == 0

    assert _nummer(ablage.daten) == 2
    nachher = gespeichert(ablage.daten)
    # projekte liest das Repo neu, uebernehmen nimmt den Eingang dazu.
    geaendert = {"projekt:kiesel"} if befehl == ["projekte"] else set()
    assert {n: nachher[n] for n in vorher if n not in geaendert} == {
        n: o for n, o in vorher.items() if n not in geaendert
    }


@pytest.mark.parametrize("befehl", ABLAUF_BEFEHLE, ids=lambda b: b[0])
def test_auch_der_ablauf_hebt_an(anwender, befehl, monkeypatch, request):
    for name in ("HOME", *(n for n in anwender.env if n.startswith(("XDG_", "GIT_")))):
        monkeypatch.setenv(name, anwender.env[name])
    datei = anwender.daten / "bewerbung.sqlite"
    alt, vorher = datei.read_bytes(), gespeichert(anwender.daten)
    request.getfixturevalue("zweites_schema")

    try:
        main([*befehl, str(anwender.stelle)] if befehl == ["start"] else befehl)

        assert _nummer(anwender.daten) == 2
        assert gespeichert(anwender.daten) == vorher
    finally:
        datei.write_bytes(alt)


def test_gescheitertes_anheben_laesst_nummer_und_inhalt(ablage, zweites_schema):
    (zweites_schema / "002_note.sql").write_text(
        "DROP TABLE aussage_frueher;\nCREATE TABLE aussage (id TEXT);\n", "utf-8",
    )
    vorher = ablage.stand()

    with pytest.raises(ValueError, match="^bewerbung.sqlite: table aussage already"):
        read_objects(ablage.daten, "aussage")

    assert ablage.stand() == vorher


# Datei
def test_name_des_datenordners_mit_sonderzeichen(tmp_path):
    ordner = tmp_path / "a?b#c%20 ü"
    ordner.mkdir()

    write_objects(ordner, [VOLL["projekt"]])

    assert [p.name for p in ordner.iterdir()] == ["bewerbung.sqlite"]
    assert gespeichert(ordner) == {"projekt:kiesel": VOLL["projekt"]}


def test_kein_utf8_nennt_den_text_nicht(ablage):
    mit_sqlite3(
        ablage.daten, "UPDATE aussage SET text = CAST(x'67656865696dff' AS TEXT)",
    )

    ergebnis = ablage.rufe("zeigen", "aussage:deploy")

    assert ergebnis.returncode == 1
    assert ergebnis.stderr.endswith(
        "Fehler: bewerbung.sqlite: enthält Text, der kein UTF-8 ist\n"
    )


def test_projekte_und_uebernehmen_legen_die_datenbank_an(ablage):
    (ablage.daten / "bewerbung.sqlite").unlink()

    ablage.gut("projekte")
    ablage.gut("uebernehmen")

    assert _zahlen(ablage.rufe("objekte")) == {"quelle": 1, "aussage": 1, "projekt": 1}
    kennung = ablage.aussage("Neu.")["id"]
    ablage.gut("urteil", kennung, "--abgelehnt", "--grund", "Nein.")
    # Kein Objekt liegt als YAML-Datei da.
    dateien = {str(p.relative_to(ablage.daten)) for p in ablage.daten.rglob("*.*")}
    assert dateien == {"bewerbung.sqlite", "confirmed/a.yaml"}


# Paket
def test_im_paket_liegt_keine_datenbank():
    namen = subprocess.run(
        ["git", "ls-files", "-z", "--cached", "--others", "--exclude-standard"],
        cwd=WURZEL, capture_output=True, text=True, check=True, timeout=30,
    ).stdout.split("\0")
    dateien = [WURZEL / n for n in namen if n and (WURZEL / n).is_file()]

    assert dateien
    for datei in dateien:
        with datei.open("rb") as offen:
            assert offen.read(15) != b"SQLite format 3", datei
