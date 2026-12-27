"""Befehl ``projekte`` mit echten Git-Repos."""

import os
import re
import subprocess
from types import SimpleNamespace

import pytest
import yaml
from objekt_hilfen import ablegen, gespeichert
from projekt_hilfen import projekt
from test_start import Anwender, anwender  # noqa: F401  (Fixture)

from bewerbung.projects import scan
from bewerbung_ops import project_git
from bewerbung_ops.project_git import GitError

README = (
    "# Kiesel\n\nKiesel sortiert Steine: „nach Größe“.\n  Zweite Zeile. \n\n"
    "## Deploy\n\n```sh\n# Aufruf\n\npython build/deploy.py\n```\n"
)
STELLEN = [
    {"source": "README.md:3-4", "section": "Kiesel",
     "text": "Kiesel sortiert Steine: „nach Größe“.\n  Zweite Zeile. "},
    {"source": "README.md:8-12", "section": "Deploy",
     "text": "```sh\n# Aufruf\n\npython build/deploy.py\n```"},
]
DATEIEN = {
    "README.md": README, "build/deploy.py": "", "build/requirements.txt": "",
    "web/index.php": "", "web/composer.json": "{}",
}
GEHEIM = "Streng vertraulicher Absatz"


def _git(ordner, *argumente, **env):
    umgebung = {n: w for n, w in os.environ.items() if not n.startswith("GIT_")}
    return subprocess.run(
        ["git", "-C", str(ordner), "-c", "user.name=Test",
         "-c", "user.email=test@example.org", "-c", "commit.gpgsign=false",
         "-c", "core.hooksPath=/dev/null", *argumente],
        env={**umgebung, **env}, check=True, capture_output=True, text=True,
    ).stdout.strip()


def _committen(ordner, dateien, tag="2026-11-03"):
    for name, inhalt in dateien.items():
        pfad = ordner / name
        pfad.parent.mkdir(parents=True, exist_ok=True)
        if isinstance(inhalt, bytes):
            pfad.write_bytes(inhalt)
        else:
            pfad.write_text(inhalt, "utf-8")
    _git(ordner, "add", "-A")
    _git(
        ordner, "commit", "--quiet", "-m", "x",
        GIT_AUTHOR_DATE="2020-01-01T12:00:00+0000",
        GIT_COMMITTER_DATE=f"{tag}T12:00:00+0000",
    )


def _repo(ordner, dateien=None, *optionen):
    ordner.mkdir(parents=True)
    _git(ordner, "init", "--quiet", *optionen)
    _committen(ordner, DATEIEN if dateien is None else dateien)
    return ordner


def _orte(tmp_path, **quellen):
    daten = tmp_path / "daten"
    daten.mkdir(exist_ok=True)
    return SimpleNamespace(daten=daten, quellen=quellen)


def _gelesen(daten, name="kiesel"):
    return gespeichert(daten)[f"projekt:{name}"]


def _mit_quellen(anwender, **ordner):  # noqa: F811
    zeilen = [f'{name} = "{pfad}"' for name, pfad in ordner.items()]
    config = (anwender.config / "config.toml").read_text("utf-8")
    anwender.schreibe("config.toml", "\n".join([config, "[quellen]", *zeilen, ""]))


# Befehl als Prozess
def test_befehl_speichert_projekt_und_nennt_ordner_ohne_git(anwender):  # noqa: F811
    repo = _repo(anwender.wurzel / "repos" / "kiesel")
    transkripte = anwender.wurzel / "transkripte"
    transkripte.mkdir()
    _mit_quellen(anwender, transkripte=transkripte, kiesel=repo)

    ergebnis = anwender.rufe("projekte")

    assert ergebnis.returncode == 0, ergebnis.stderr
    commit = _git(repo, "rev-parse", "HEAD")
    assert _gelesen(anwender.daten) == {
        "art": "projekt", "id": "kiesel", "commit": commit, "date": "2026-11-03",
        "passages": STELLEN,
        "parts": [
            {"path": "build", "language": "Python", "files": 1,
             "source": "build/deploy.py"},
            {"path": "web", "language": "PHP", "files": 1,
             "source": "web/index.php"},
        ],
        "packages": ["build/requirements.txt", "web/composer.json"],
    }
    assert f"kiesel: projekt:kiesel (Stand {commit[:7]})\n" in ergebnis.stdout
    assert "transkripte: nicht gelesen: kein Git-Repo" in ergebnis.stdout
    assert "projekt: 1\n" in anwender.rufe("objekte").stdout
    assert not (anwender.daten / "projekte").exists()
    assert "sortiert Steine" not in ergebnis.stdout + ergebnis.stderr


def test_fehlender_ordner_haelt_die_uebrigen_nicht_auf(anwender):  # noqa: F811
    _mit_quellen(
        anwender, fehlt=anwender.wurzel / "nicht-da",
        kiesel=_repo(anwender.wurzel / "kiesel"),
    )

    ergebnis = anwender.rufe("projekte")

    assert ergebnis.returncode == 1
    assert "quellen.fehlt: Ordner fehlt: " in ergebnis.stderr
    assert "Traceback" not in ergebnis.stderr
    assert _gelesen(anwender.daten)["id"] == "kiesel"


def test_neuer_lauf_bekommt_das_projekt_aus_dem_bestand(anwender):  # noqa: F811
    _mit_quellen(anwender, kiesel=_repo(anwender.wurzel / "kiesel"))
    assert anwender.rufe("projekte").returncode == 0

    start = anwender.starte()
    assert start.returncode == 0, start.stderr
    kopie = anwender.daten / "bewerbungen/0001/eingabe/projekte/kiesel.yaml"
    assert yaml.safe_load(kopie.read_text("utf-8")) == _gelesen(anwender.daten)


def test_ohne_quellen_meldet_der_befehl_die_tabelle(anwender):  # noqa: F811
    ergebnis = anwender.rufe("projekte")

    assert ergebnis.returncode == 1
    assert "config.toml nennt keine Quellen" in ergebnis.stderr
    assert gespeichert(anwender.daten) == {}


def test_zwei_datenordner_bekommen_je_ihre_projekte(tmp_path):
    for person, name in (("eins", "kiesel"), ("zwei", "moos")):
        (tmp_path / person).mkdir()
        einer = Anwender(tmp_path / person)
        _mit_quellen(einer, **{name: _repo(einer.wurzel / "repo")})

        assert einer.rufe("projekte").returncode == 0
        assert list(gespeichert(einer.daten)) == [f"projekt:{name}"]


def test_start_laeuft_mit_fehlendem_quellordner_ohne_projektdatei(anwender):  # noqa: F811
    _mit_quellen(anwender, fehlt=anwender.wurzel / "nicht-da")

    ergebnis = anwender.starte()

    assert ergebnis.returncode == 0, ergebnis.stderr
    assert not (anwender.daten / "bewerbungen/0001/eingabe/projekte").exists()


def test_unzulaessiger_commit_als_prozess_speichert_nichts(anwender):  # noqa: F811
    repo = _repo(anwender.wurzel / "k", None, "--object-format=sha256")
    _mit_quellen(anwender, kiesel=repo)

    ergebnis = anwender.rufe("projekte")

    assert ergebnis.returncode == 1
    assert ergebnis.stderr == (
        "Fehler: quellen.kiesel: projekt:kiesel: commit: unzulässiger Wert\n"
    )
    assert not (anwender.daten / "bewerbung.sqlite").exists()


# scan
def test_zweiter_aufruf_aendert_die_datenbank_nicht(tmp_path):
    orte = _orte(tmp_path, kiesel=_repo(tmp_path / "kiesel"))
    assert scan(orte) == 0
    vorher = (orte.daten / "bewerbung.sqlite").read_bytes()

    assert scan(orte) == 0

    assert (orte.daten / "bewerbung.sqlite").read_bytes() == vorher


def test_nur_der_stand_head_zaehlt(tmp_path):
    repo = _repo(tmp_path / "kiesel")
    (repo / "README.md").write_text("Nicht committet.\n", "utf-8")
    (repo / "neu.rb").write_text("", "utf-8")
    _git(repo, "add", "neu.rb")
    orte = _orte(tmp_path, kiesel=repo)

    assert scan(orte) == 0
    erste = _gelesen(orte.daten)
    _committen(repo, {}, tag="2026-12-01")
    assert scan(orte) == 0
    zweite = _gelesen(orte.daten)

    assert erste["passages"] == STELLEN
    assert "Ruby" not in {t["language"] for t in erste["parts"]}
    assert [p["text"] for p in zweite["passages"]] == ["Nicht committet."]
    assert (erste["date"], zweite["date"]) == ("2026-11-03", "2026-12-01")
    assert erste["commit"] != zweite["commit"]


def test_symlinks_und_submodule_zaehlen_nicht(tmp_path):
    repo = _repo(tmp_path / "kiesel")
    (repo / "link.rb").symlink_to("build/deploy.py")
    _repo(repo / "innen.go", {"README.md": "Innen."})
    _committen(repo, {"größe und mehr.py": ""})
    orte = _orte(tmp_path, kiesel=repo)

    assert scan(orte) == 0

    teile = [(t["language"], t["source"]) for t in _gelesen(orte.daten)["parts"]]
    assert teile == [
        ("Python", "größe und mehr.py"), ("Python", "build/deploy.py"),
        ("PHP", "web/index.php"),
    ]


def test_arbeitsbaum_mit_git_datei_ist_ein_projekt(tmp_path):
    repo = _repo(tmp_path / "haupt")
    _git(repo, "worktree", "add", "--quiet", str(tmp_path / "baum"))
    orte = _orte(tmp_path, kiesel=tmp_path / "baum")

    assert scan(orte) == 0
    assert _gelesen(orte.daten)["passages"] == STELLEN


@pytest.mark.parametrize("text", [
    "Tab\tund Glocke \x07 und 😀", "\x85a\n\u2028b\n\u2029c", "  vorn\n\\n: 'x' \"y\" #z",
    "Lang " * 60, "null", "2026-12-26", "- [ ] a: b\n  c",
])
def test_text_bleibt_im_bestand_wortgleich(tmp_path, text):
    orte = _orte(tmp_path, kiesel=_repo(tmp_path / "k", {"README": text}))

    assert scan(orte) == 0
    assert [p["text"] for p in _gelesen(orte.daten)["passages"]] == [text]


def _ohne_readme(tmp_path):
    return _repo(tmp_path / "x", {"docs/README.md": GEHEIM})


def _ohne_commit(tmp_path):
    (tmp_path / "x").mkdir()
    _git(tmp_path / "x", "init", "--quiet")
    return tmp_path / "x"


def _link(tmp_path):
    (tmp_path / "x").symlink_to(_repo(tmp_path / "echt"))
    return tmp_path / "x"


def _kaputtes_git(tmp_path):
    # Ein Repo darüber darf nicht als das Projekt gelten.
    repo = _repo(tmp_path / "aussen")
    (repo / "innen" / ".git").mkdir(parents=True)
    return repo / "innen"


def _kein_utf8(tmp_path):
    return _repo(tmp_path / "x", {"README.md": GEHEIM.encode() + b"\xff"})


def _sha256(tmp_path):
    return _repo(tmp_path / "x", None, "--object-format=sha256")


@pytest.mark.parametrize(("quelle", "grund"), [
    (lambda ordner: ordner / "x", "Ordner fehlt"),
    (_ohne_readme, "README fehlt im Stand HEAD"),
    (_ohne_commit, "hat noch keinen Commit"),
    (_link, "ist ein symbolischer Link"),
    (_kaputtes_git, "git rev-parse endet mit Exitcode 128"),
    (_kein_utf8, "README.md ist kein UTF-8"),
    (_sha256, "projekt:kiesel: commit: unzulässiger Wert"),
])
def test_fehler_nennt_grund_und_laesst_den_frueheren_stand(
    tmp_path, capsys, quelle, grund,
):
    orte = _orte(
        tmp_path, kiesel=quelle(tmp_path), moos=_repo(tmp_path / "moos"),
    )
    ablegen(orte.daten, projekt("kiesel"))

    assert scan(orte) == 1

    ausgabe = capsys.readouterr()
    assert re.match(r"Fehler: quellen\.kiesel: ", ausgabe.err)
    assert grund in ausgabe.err
    assert "; projekt:kiesel bleibt unverändert\n" in ausgabe.err
    assert GEHEIM not in ausgabe.out + ausgabe.err
    assert _gelesen(orte.daten) == projekt("kiesel")
    assert _gelesen(orte.daten, "moos")["id"] == "moos"


def test_name_der_kein_dateiname_ist(tmp_path, capsys):
    repo, ohne = _repo(tmp_path / "kiesel"), tmp_path / "ohne"
    ohne.mkdir()
    orte = _orte(tmp_path, **{"../kiesel": repo, "alte notizen": ohne})

    assert scan(orte) == 1

    ausgabe = capsys.readouterr()
    assert "quellen.../kiesel: der Name wird zum Dateinamen" in ausgabe.err
    assert "alte notizen: nicht gelesen" in ausgabe.out
    assert not list(orte.daten.iterdir())


# Git-Aufrufe
def _git_ersatz(tmp_path, monkeypatch, text):
    ordner = tmp_path / "bin"
    ordner.mkdir()
    (ordner / "git").write_text(text, "utf-8")
    (ordner / "git").chmod(0o755)
    monkeypatch.setenv("PATH", f"{ordner}{os.pathsep}{os.environ['PATH']}")


def test_startfehler_zeitgrenze_und_exitcode_melden_sich_getrennt(
    tmp_path, monkeypatch,
):
    _git_ersatz(tmp_path, monkeypatch, f"#!/bin/sh\necho {GEHEIM} >&2\nexit 7\n")
    with pytest.raises(GitError, match="rev-parse endet mit Exitcode 7$"):
        project_git.head(tmp_path)

    monkeypatch.setattr(project_git, "GIT_TIMEOUT_S", 0.3)
    (tmp_path / "bin/git").write_text("#!/bin/sh\nexec sleep 5\n", "utf-8")
    with pytest.raises(GitError, match="überschreitet die Zeitgrenze"):
        project_git.head(tmp_path)

    (tmp_path / "bin/git").write_text("#!/nicht/da\n", "utf-8")
    with pytest.raises(GitError, match="rev-parse startet nicht: "):
        project_git.head(tmp_path)

    monkeypatch.setenv("PATH", str(tmp_path))
    with pytest.raises(GitError, match="git fehlt im PATH"):
        project_git.head(tmp_path)


def test_git_variablen_des_anwenders_gelten_nicht(tmp_path, monkeypatch):
    fremd = _repo(tmp_path / "fremd", {"README.md": "Fremd."})
    repo = _repo(tmp_path / "kiesel")
    monkeypatch.setenv("GIT_DIR", str(fremd / ".git"))
    monkeypatch.setenv("GIT_OBJECT_DIRECTORY", str(fremd / ".git/objects"))

    commit, _ = project_git.head(repo)

    assert project_git.read_text(repo, commit, "README.md") == README
    assert os.environ["GIT_DIR"] == str(fremd / ".git")
