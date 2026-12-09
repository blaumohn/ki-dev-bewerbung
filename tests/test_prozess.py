"""Externe Programme in bewerbung/start.py laufen über Plumbum."""

import os
import shutil
import signal
import stat
from pathlib import Path

import pytest
from plumbum import local

from bewerbung import start
from bewerbung.daten import StartFehler
from bewerbung.start import Programme

WURZEL = Path(__file__).resolve().parent.parent


def _skript(ordner, name, text):
    pfad = ordner / name
    pfad.write_text(f"#!/bin/sh\n{text}\n", encoding="utf-8")
    pfad.chmod(pfad.stat().st_mode | stat.S_IXUSR)
    return str(pfad)


def _programme(ordner, text, **env):
    pfade = {"x": _skript(ordner, "x", text)}
    return Programme(pfade, {"PATH": "/usr/bin:/bin", **env})


def test_start_importiert_kein_subprocess():
    quelle = (WURZEL / "bewerbung" / "start.py").read_text("utf-8")

    assert "subprocess" not in quelle


def test_echtes_git_liefert_seine_ausgabe(tmp_path):
    programme = Programme.finden()
    git = ("-c", "core.hooksPath=/dev/null")
    programme.rufe("git", *git, "init", "--quiet", ordner=tmp_path)

    ausgabe = programme.rufe(
        "git", "rev-parse", "--show-toplevel", ordner=tmp_path
    )

    assert Path(ausgabe.strip()).resolve() == tmp_path.resolve()


def test_programm_ohne_ausfuehrbare_datei_ist_startfehler(tmp_path):
    programme = Programme({"x": str(tmp_path / "fehlt")}, {})

    with pytest.raises(StartFehler, match="x startet nicht"):
        programme.rufe("x")


def test_datei_ohne_ausfuehrrecht_ist_startfehler(tmp_path):
    datei = tmp_path / "x"
    datei.write_text("#!/bin/sh\n", encoding="utf-8")

    with pytest.raises(StartFehler, match="x startet nicht"):
        Programme({"x": str(datei)}, {}).rufe("x")


def test_zeitueberschreitung_ist_startfehler(tmp_path, monkeypatch):
    monkeypatch.setattr(start, "AUFRUF_ZEITGRENZE_S", 0.5)
    programme = _programme(tmp_path, "exec sleep 5")

    with pytest.raises(StartFehler, match="überschreitet die Zeitgrenze"):
        programme.rufe("x")


def test_exitcode_ungleich_0_ist_startfehler_mit_dem_ende_von_stderr(tmp_path):
    zeilen = "; ".join(f"echo zeile{i} >&2" for i in range(9))
    programme = _programme(tmp_path, f"echo raus; {zeilen}; exit 3")

    with pytest.raises(StartFehler) as fehler:
        programme.rufe("x")

    meldung = str(fehler.value)
    assert "x endet mit Exitcode 3" in meldung
    assert "zeile8" in meldung
    assert "zeile3" not in meldung
    assert "raus" not in meldung


def test_exitcode_ohne_stderr_nennt_nur_den_code(tmp_path):
    programme = _programme(tmp_path, "exit 4")

    with pytest.raises(StartFehler) as fehler:
        programme.rufe("x")

    assert str(fehler.value) == "x endet mit Exitcode 4"


def test_umgebung_gilt_nur_aus_programme_und_aufruf(tmp_path):
    programme = _programme(tmp_path, 'echo "$A:$B:$LOKAL"', A="a", B="b")
    vorher = dict(local.env)

    with local.env(LOKAL="1"):
        ausgabe = programme.rufe("x", B="neu")

    assert ausgabe.strip() == "a:neu:"
    assert dict(local.env) == vorher


def test_arbeitsordner_gilt_fuer_den_aufruf(tmp_path):
    ordner = tmp_path / "hier"
    ordner.mkdir()
    programme = _programme(tmp_path, "pwd")

    ausgabe = programme.rufe("x", ordner=ordner)

    assert Path(ausgabe.strip()).resolve() == ordner.resolve()


def _ersatz_path(ordner, git_text):
    for name in ("ki-dev", "bd"):
        _skript(ordner, name, "exit 0")
    _skript(ordner, "git", git_text)
    return f"{ordner}{os.pathsep}{os.environ['PATH']}"


def test_scheitert_git_rev_parse_bricht_finden_ab(tmp_path, monkeypatch):
    path = _ersatz_path(
        tmp_path, 'echo "kaputt" >&2; [ "$1" = rev-parse ] && exit 1; exit 0'
    )
    monkeypatch.setenv("PATH", path)

    with pytest.raises(StartFehler, match="git endet mit Exitcode 1.*kaputt"):
        Programme.finden()


def test_git_rev_parse_wird_mit_der_eigenen_umgebung_gelesen(
    tmp_path, monkeypatch
):
    monkeypatch.setenv("BEADS_DIR", "/fremd")
    monkeypatch.setenv("GIT_AUTHOR_NAME", "Test")
    git = shutil.which("git")

    umgebung = start._umgebung(git)

    assert "BEADS_DIR" not in umgebung
    assert umgebung["GIT_AUTHOR_NAME"] == "Test"
    assert "GIT_DIR" not in umgebung


def test_ki_dev_endet_durch_signal_mit_128_plus_nummer(tmp_path):
    programme = Programme(
        {"ki-dev": _skript(tmp_path, "ki-dev", "kill -TERM $$")}, {}
    )

    code = start._ablauf_starten(programme, ["start"])

    assert code == 128 + signal.SIGTERM


def test_ki_dev_gibt_seinen_exitcode_zurueck_und_erbt_die_ausgabe(
    tmp_path, capfd
):
    programme = Programme(
        {"ki-dev": _skript(tmp_path, "ki-dev", 'echo "hallo $1"; exit 7')}, {}
    )

    code = start._ablauf_starten(programme, ["start"])

    assert code == 7
    assert capfd.readouterr().out == "hallo start\n"


def test_ki_dev_ohne_ausfuehrbare_datei_ist_startfehler(tmp_path):
    programme = Programme({"ki-dev": str(tmp_path / "fehlt")}, {})

    with pytest.raises(StartFehler, match="ki-dev startet nicht"):
        start._ablauf_starten(programme, ["start"])
