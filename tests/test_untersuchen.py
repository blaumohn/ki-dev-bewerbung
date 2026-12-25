"""``untersuchen``: Frage an investigate, Ergebnis unter angaben/.

ki-dev ist ersetzt: Der Ersatz legt das Profil des Befehls ab, setzt für
die Rollen mocks ohne Container ein und ruft dann das echte ki-dev.
"""

import json
import os
import shlex
import shutil
import subprocess
import sys
import tomllib

import yaml
from ki_dev.runner.profile import load_profile
from test_start import PRUEFER, Anwender, _rolle

from bewerbung_ops.confirmed_entries import CONFIRMED_SCHEMA
from bewerbung_ops.validierung import pruefen

ERSATZ = '''\
import json, os, shutil, subprocess, sys, tomllib
from pathlib import Path

args = sys.argv[1:]
if args[:1] == ["-f"] and args[2:3] == ["start"]:
    ablage = Path(os.environ["ERSATZ_ABLAGE"])
    stelle = args.index("--profile") + 1
    profil = Path(args[stelle])
    (ablage / "profil.toml").write_bytes(profil.read_bytes())
    (ablage / "argv.json").write_text(json.dumps(args))
    inhalt = tomllib.loads(profil.read_text("utf-8"))
    ziel = inhalt["finalization"]
    zeilen = [
        f"workdir = {json.dumps(inhalt['workdir'])}",
        f"access_profile = {json.dumps(inhalt['access_profile'])}",
        "[finalization]",
        *(f"{k} = {json.dumps(v)}" for k, v in ziel.items()),
    ]
    for rolle in ("worker", "review"):
        antworten = json.loads(os.environ[f"ERSATZ_{rolle.upper()}"])
        zeilen += [f"[{rolle}]", 'executor = "mock"',
                   f"answers = {json.dumps(antworten)}"]
    mock = ablage / "mock.toml"
    mock.write_text("\\n".join(zeilen) + "\\n", "utf-8")
    args[stelle] = str(mock)
elif args[:1] == ["-f"] and args[2:3] == ["resume"]:
    # Fortsetzen mit dem Profil der Untersuchung: wie beim Start gilt das
    # Mock-Profil; das gemeldete Profil hält ablage/resume-profil fest.
    ablage = Path(os.environ["ERSATZ_ABLAGE"])
    stelle = args.index("--profile") + 1
    (ablage / "resume-profil").write_text(args[stelle], "utf-8")
    args[stelle] = str(ablage / "mock.toml")
elif args[:2] == ["workdir", "init"] and "ERSATZ_CONFIG" in os.environ:
    # Wie der alte (leer) oder der neue ki-dev-Stand, gleich welcher da ist.
    subprocess.run([os.environ["ERSATZ_KI_DEV"], *args], check=True)
    ordner = Path(args[2], ".ki-dev")
    shutil.rmtree(ordner, ignore_errors=True)
    if os.environ["ERSATZ_CONFIG"]:
        ordner.mkdir()
        (ordner / "config.toml").write_text(os.environ["ERSATZ_CONFIG"])
    sys.exit()
os.execv(os.environ["ERSATZ_KI_DEV"], ["ki-dev", *args])
'''

PASS = {"event": "PASS", "requirement_ref": None, "detail": "Belegt."}
# Erfundenes Urteil; KI-Text aus privaten Quellen darf nie ausgegeben werden.
GEHEIM = "Quelle a.md nennt Kontonummer 4711"
HALT = {"event": "decision", "requirement_ref": None, "detail": GEHEIM}
BERICHT = """\
Gefunden in zwei Transkripten.

Aussage: Er entwarf den Ablauf selbst.
Projekt: ki-dev
Quelle: /references/quellen/a.md Zeilen 3-4
Zitat: Ich will den Ablauf als Daten.
Umfang: grundentwurf

Aussage: Er prüfte die Tests.
Projekt: bewerbung
Quelle: /references/quellen/b.md Zeile 7
Zitat: Prüf die Tests nochmal.
Umfang: einzelbeispiel
"""


class Untersucher(Anwender):
    """Anwender mit einem Quellordner und ersetztem ki-dev."""

    def __init__(self, wurzel):
        super().__init__(wurzel)
        self.quelle = wurzel / "quellen"
        self.quelle.mkdir()
        (self.quelle / "a.md").write_text("Ich will den Ablauf als Daten.\n")
        self.quellen(self.quelle)
        self.ablage = wurzel / "ablage"
        self.ablage.mkdir()
        ersatz = wurzel / "ersatz-ki-dev"
        ersatz.mkdir()
        skript = ersatz / "ki-dev"
        skript.write_text(f"#!{sys.executable}\n{ERSATZ}", "utf-8")
        skript.chmod(0o755)
        self.env.update(
            PATH=f"{ersatz}{os.pathsep}{self.env['PATH']}",
            ERSATZ_KI_DEV=shutil.which("ki-dev"),
            ERSATZ_ABLAGE=str(self.ablage),
        )

    def quellen(self, *ordner):
        config = self.config / "config.toml"
        text = config.read_text("utf-8").split("\n[quellen]\n")[0]
        zeilen = [f'q{n} = "{o}"' for n, o in enumerate(ordner)]
        self.schreibe("config.toml", "\n".join([text, "[quellen]", *zeilen, ""]))

    def untersuche(self, worker, review=(PASS,), **env):
        return self.rufe(
            "untersuchen", "Was hat er selbst entworfen?",
            ERSATZ_WORKER=json.dumps([json.dumps(a) for a in worker]),
            ERSATZ_REVIEW=json.dumps([json.dumps(a) for a in review]), **env,
        )

    def weiter(self, nummer):
        return self.rufe("untersuchen", "--weiter", nummer)


def test_profil_liest_nur_die_quellen_und_startet_investigate(tmp_path):
    anwender = Untersucher(tmp_path)

    ergebnis = anwender.untersuche([{"feedback": BERICHT}])

    assert ergebnis.returncode == 0, ergebnis.stderr
    argv = json.loads((anwender.ablage / "argv.json").read_text())
    assert argv[:3] == ["-f", "investigate", "start"]
    assert argv[argv.index("--run-id") + 1] == "untersuchung-0001"
    assert argv[argv.index("--runs-dir") + 1] == str(anwender.daten / "laeufe")
    profil = load_profile(anwender.ablage / "profil.toml")
    assert profil.access_profile == "read"
    assert profil.container["references"] == [str(anwender.quelle.resolve())]
    assert profil.workdir == anwender.daten / "untersuchungen" / "0001"
    uebergabe = anwender.daten / "laeufe" / "untersuchung-0001" / "handoffs"
    text = (uebergabe / "turns" / "op-00000001-worker.md").read_text("utf-8")
    assert "- q0: /references/quellen" in text


def test_zwei_aussagen_landen_unbestaetigt_unter_angaben(tmp_path):
    anwender = Untersucher(tmp_path)

    ergebnis = anwender.untersuche([{"feedback": BERICHT}])

    assert ergebnis.returncode == 0, ergebnis.stderr
    angaben = yaml.safe_load(
        (anwender.daten / "angaben" / "0001.yaml").read_text("utf-8")
    )
    pruefen(CONFIRMED_SCHEMA, angaben)
    assert angaben == [
        {"text": "Er entwarf den Ablauf selbst.", "projekt": "ki-dev",
         "quelle": "/references/quellen/a.md Zeilen 3-4",
         "zitat": "Ich will den Ablauf als Daten.", "umfang": "grundentwurf"},
        {"text": "Er prüfte die Tests.", "projekt": "bewerbung",
         "quelle": "/references/quellen/b.md Zeile 7",
         "zitat": "Prüf die Tests nochmal.", "umfang": "einzelbeispiel"},
    ]
    assert not (anwender.daten / "confirmed").exists()


def test_fehlender_quellordner_haelt_vor_dem_start(tmp_path):
    anwender = Untersucher(tmp_path)
    fehlt = tmp_path / "weg"
    anwender.quellen(anwender.quelle, fehlt)
    vorher = anwender.stand()

    ergebnis = anwender.untersuche([{"feedback": BERICHT}])

    assert ergebnis.returncode == 1
    assert f"quellen.q1: Ordner fehlt: {fehlt}" in ergebnis.stderr
    assert anwender.stand() == vorher
    assert not (anwender.ablage / "argv.json").exists()


def test_nicht_lesbarer_bericht_legt_keine_angaben_an(tmp_path):
    anwender = Untersucher(tmp_path)
    kaputt = BERICHT.replace("Zitat: Ich will den Ablauf als Daten.\n", "")

    ergebnis = anwender.untersuche([{"feedback": kaputt}])

    assert ergebnis.returncode == 1
    lauf = anwender.daten / "laeufe" / "untersuchung-0001"
    assert f"Lauf untersuchung-0001 ({lauf})" in ergebnis.stderr
    assert "Bericht nicht lesbar: Aussage 1: Zeile Zitat fehlt" in (
        ergebnis.stderr
    )
    assert "Er entwarf" not in ergebnis.stdout + ergebnis.stderr
    assert not (anwender.daten / "angaben").exists()
    bericht = anwender.daten / "untersuchungen" / "0001" / "bericht.md"
    assert bericht.read_text("utf-8") == f"{kaputt}\n"


def test_haltender_lauf_legt_keine_angaben_an(tmp_path):
    anwender = Untersucher(tmp_path)

    ergebnis = anwender.untersuche([{"feedback": BERICHT}], review=(HALT,))

    assert ergebnis.returncode == 1
    lauf = anwender.daten / "laeufe" / "untersuchung-0001"
    bericht = anwender.daten / "untersuchungen" / "0001" / "bericht.md"
    assert (
        "Lauf untersuchung-0001 hält: status awaiting_input, state "
        f"investigate.decision; Laufordner: {lauf}; Bericht: {bericht}"
    ) in ergebnis.stderr
    ausgabe = ergebnis.stdout + ergebnis.stderr
    assert GEHEIM not in ausgabe
    assert "Er entwarf den Ablauf selbst." not in ausgabe
    assert not (anwender.daten / "angaben").exists()
    assert bericht.read_text("utf-8") == f"{BERICHT}\n"


def test_bericht_ohne_aussage_endet_ohne_angaben(tmp_path):
    anwender = Untersucher(tmp_path)
    leer = "Die Quellen belegen keinen eigenen Entwurf.\n"

    ergebnis = anwender.untersuche([{"feedback": leer}])

    assert ergebnis.returncode == 0, ergebnis.stderr
    bericht = anwender.daten / "untersuchungen" / "0001" / "bericht.md"
    assert f"keine belegte Aussage; Bericht: {bericht}" in ergebnis.stdout
    assert "belegen keinen" not in ergebnis.stdout + ergebnis.stderr
    assert not (anwender.daten / "angaben").exists()
    assert bericht.read_text("utf-8") == f"{leer}\n"


def test_profil_eines_bewerbungslaufs_enthaelt_die_quellen_nicht(tmp_path):
    anwender = Anwender(tmp_path)
    quelle = tmp_path / "quellen"
    quelle.mkdir()
    config = (anwender.config / "config.toml").read_text("utf-8")
    anwender.schreibe("config.toml", f'{config}\n[quellen]\nq = "{quelle}"\n')
    # Ohne Antwort der Auswahl endet der Lauf früh; das Profil steht schon.
    anwender.schreibe("profil.toml", _rolle("auswaehler") + PRUEFER)

    ergebnis = anwender.starte()

    assert "Läufe:" in ergebnis.stdout, ergebnis.stderr
    text = (anwender.daten / "profile" / "0001.toml").read_text("utf-8")
    assert str(quelle) not in text
    assert "references" not in tomllib.loads(text).get("container", {})


def test_profil_nennt_grenzen_der_rollen_und_des_laufs(tmp_path):
    anwender = Untersucher(tmp_path)

    ergebnis = anwender.untersuche([{"feedback": BERICHT}])

    assert ergebnis.returncode == 0, ergebnis.stderr
    profil = load_profile(anwender.daten / "untersuchungen" / "0001.toml")
    grenzen = ("max_turns", "max_budget_usd", "max_context_tokens", "timeout_s")
    roh = tomllib.loads(
        (anwender.daten / "untersuchungen" / "0001.toml").read_text("utf-8")
    )
    for rolle in ("worker", "review"):
        assert set(grenzen) <= roh[rolle].keys()
        assert profil.roles[rolle]["max_turns"] > 12
        assert profil.roles[rolle]["max_budget_usd"] > 1.0
    assert set(roh["limits"]) == {
        "max_agent_calls", "max_claude_cost_usd", "max_fresh_tokens",
    }
    assert profil.limits["run"]["max_fresh_tokens"] == 3_000_000
    assert profil.limits["run"]["max_claude_cost_usd"] >= (
        profil.roles["worker"]["max_budget_usd"]
        + profil.roles["review"]["max_budget_usd"]
    )


def test_weiter_auf_fertigen_lauf_legt_dieselben_angaben_an(tmp_path):
    anwender = Untersucher(tmp_path)
    assert anwender.untersuche([{"feedback": BERICHT}]).returncode == 0
    angaben = anwender.daten / "angaben" / "0001.yaml"
    ungestoert = angaben.read_text("utf-8")
    angaben.unlink()

    ergebnis = anwender.weiter("0001")

    assert ergebnis.returncode == 0, ergebnis.stderr
    assert angaben.read_text("utf-8") == ungestoert
    assert f"Angaben (unbestätigt, 2): {angaben}" in ergebnis.stdout


def test_weiter_auf_haltenden_lauf_legt_nichts_an(tmp_path):
    anwender = Untersucher(tmp_path)
    assert anwender.untersuche(
        [{"feedback": BERICHT}], review=(HALT,)
    ).returncode == 1
    untersuchungen = anwender.daten / "untersuchungen"
    vorher = anwender.stand(untersuchungen)

    ergebnis = anwender.weiter("0001")

    assert ergebnis.returncode == 1
    lauf = anwender.daten / "laeufe" / "untersuchung-0001"
    bericht = untersuchungen / "0001" / "bericht.md"
    assert (
        "Lauf untersuchung-0001 hält: status awaiting_input, state "
        f"investigate.decision; Laufordner: {lauf}; Bericht: {bericht}; "
        "fortsetzen: ki-dev -f investigate resume untersuchung-0001 "
        f"--answer ANTWORT_JSON --profile {untersuchungen / '0001.toml'} "
        f"--runs-dir {lauf.parent}, danach: python -m bewerbung untersuchen "
        "--weiter 0001"
    ) in ergebnis.stderr
    ausgabe = ergebnis.stdout + ergebnis.stderr
    assert GEHEIM not in ausgabe
    assert "Er entwarf den Ablauf selbst." not in ausgabe
    assert not (anwender.daten / "angaben").exists()
    assert anwender.stand(untersuchungen) == vorher


def test_gemeldeter_befehl_setzt_den_lauf_fort(tmp_path):
    anwender = Untersucher(tmp_path)
    gehalten = anwender.untersuche(
        [{"feedback": BERICHT}, {"feedback": BERICHT}], review=(HALT, PASS),
    )
    zeile = gehalten.stderr.split("fortsetzen: ")[1].split(", danach: ")[0]
    befehl = [
        json.dumps({"event": "correct", "decision_text": "Bitte prüfen."})
        if teil == "ANTWORT_JSON" else teil
        for teil in shlex.split(zeile)
    ]

    fortgesetzt = subprocess.run(
        befehl, env=anwender.env, capture_output=True, text=True, check=False,
    )

    assert fortgesetzt.returncode == 0, fortgesetzt.stderr
    profil = anwender.daten / "untersuchungen" / "0001.toml"
    assert (anwender.ablage / "resume-profil").read_text("utf-8") == str(profil)
    ergebnis = anwender.weiter("0001")
    assert ergebnis.returncode == 0, ergebnis.stderr
    assert (anwender.daten / "angaben" / "0001.yaml").is_file()


def test_weiter_ohne_untersuchung_haelt_mit_dem_pfad(tmp_path):
    anwender = Untersucher(tmp_path)
    vorher = anwender.stand()

    ergebnis = anwender.weiter("0007")

    assert ergebnis.returncode == 1
    ordner = anwender.daten / "untersuchungen" / "0007"
    assert f"Untersuchung 0007 fehlt: {ordner}" in ergebnis.stderr
    assert anwender.stand() == vorher


def test_weiter_ohne_laufordner_haelt_mit_dem_pfad(tmp_path):
    anwender = Untersucher(tmp_path)
    (anwender.daten / "untersuchungen" / "0001").mkdir(parents=True)
    vorher = anwender.stand()

    ergebnis = anwender.weiter("0001")

    assert ergebnis.returncode == 1
    lauf = anwender.daten / "laeufe" / "untersuchung-0001"
    assert f"Lauf untersuchung-0001 fehlt: {lauf}" in ergebnis.stderr
    assert anwender.stand() == vorher


def test_weiter_mit_ungueltiger_nummer_haelt(tmp_path):
    anwender = Untersucher(tmp_path)
    vorher = anwender.stand()

    ergebnis = anwender.weiter("../x")

    assert ergebnis.returncode == 1
    assert "NNNN '../x': vierstellige Nummer erwartet" in ergebnis.stderr
    assert anwender.stand() == vorher


def test_halt_ohne_befehl_von_ki_dev_sagt_das(tmp_path):
    from bewerbung.investigate import _resume_hint

    class Orte:
        laeufe = tmp_path / "laeufe"

    status = {"status": "finished", "state": "finished", "reason": "x"}

    hinweis = _resume_hint(status, Orte, tmp_path / "0001")

    assert hinweis == "ki-dev status nennt keinen Befehl zum Fortsetzen"
