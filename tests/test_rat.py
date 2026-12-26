"""``rat passung``: Stelle gegen die Daten des Bewerbers, Bericht unter rat/.

ki-dev ist ersetzt wie in ``test_untersuchen``: Mocks ohne Container.
"""

import json
import os
import shutil
import subprocess
import sys
import tomllib
from datetime import datetime

import pytest
from ki_dev.runner.profile import load_profile
from test_start import WURZEL
from test_untersuchen import GEHEIM, HALT, PASS, Untersucher

BERICHT = "Pflicht: Python. Belegt, lebenslauf/web.yaml. Urteil: bewerben.\n"
UNBESTAETIGT = "Er leitete ein Team von zwölf Leuten."
KONTAKT = "+49 30 1234567"


class Ratsuchender(Untersucher):
    """Zwei Fassungen, eine bestätigte und eine unbestätigte Angabe."""

    def __init__(self, wurzel):
        super().__init__(wurzel)
        (self.daten / "lebenslauf").mkdir()
        (self.daten / "lebenslauf.yaml").rename(
            self.daten / "lebenslauf" / "web.yaml"
        )
        self.lege_ab("lebenslauf/test.yaml", "titel: Softwaretest\n")
        self.lege_ab("confirmed/0003.yaml", "- text: Er schrieb Kiesel.\n")
        self.lege_ab("angaben/0004.yaml", f"- text: {UNBESTAETIGT}\n")
        self.lege_ab("kontakt.yaml", f"telefon: '{KONTAKT}'\n")
        self.schreibe("kontakt.yaml", f"telefon: '{KONTAKT}'\n")
        self.rat = self.daten / "rat"
        self.lauf = self.daten / "laeufe" / "rat-0001"

    def lege_ab(self, name, text):
        datei = self.daten / name
        datei.parent.mkdir(exist_ok=True)
        datei.write_text(text, "utf-8")

    def frage(self, *argumente, worker=({"feedback": BERICHT},), review=(PASS,)):
        return self.rufe("rat", *argumente, **self.antworten(worker, review))

    @staticmethod
    def antworten(worker, review):
        return {
            f"ERSATZ_{rolle}": json.dumps([json.dumps(a) for a in liste])
            for rolle, liste in (("WORKER", worker), ("REVIEW", review))
        }

    def argv(self):
        return json.loads((self.ablage / "argv.json").read_text())


@pytest.fixture
def anwender(tmp_path):
    return Ratsuchender(tmp_path)


def _vorgang(anwender):
    basis = anwender.rat / "0001"
    ausgabe = subprocess.run(
        ["bd", "show", anwender.argv()[3], "--json"], cwd=basis,
        env={**anwender.env, "BEADS_DIR": str(basis / ".beads")},
        capture_output=True, text=True, check=True,
    ).stdout
    return json.loads(ausgabe)[0]


def test_stellendatei_legt_alles_an_und_startet_den_ablauf(anwender):
    ergebnis = anwender.frage("passung", anwender.stelle)

    assert ergebnis.returncode == 0, ergebnis.stderr
    argv = anwender.argv()
    assert argv[:3] == ["-f", "investigate", "start"]
    assert argv[argv.index("--run-id") + 1] == "rat-0001"
    assert (anwender.rat / "0001" / ".git").is_dir()
    profil = load_profile(anwender.rat / "0001.toml")
    assert profil.access_profile == "read"
    assert profil.workdir == anwender.rat / "0001"
    assert profil.container["references"] == [
        str(anwender.rat / "0001" / "lesemappe")
    ]
    uebergabe = anwender.lauf / "handoffs" / "turns" / "op-00000001-worker.md"
    text = uebergabe.read_text("utf-8")
    assert "/references/lesemappe/stelle.md: Stelle, letzte Änderung" in text


def test_vorgang_verlangt_einstufung_fundstelle_und_urteil(anwender):
    assert anwender.frage("passung", anwender.stelle).returncode == 0

    vorgang = _vorgang(anwender)

    kriterien = vorgang["acceptance_criteria"]
    for verlangt in (
        "belegt, teilweise belegt oder nicht belegt", "Fundstelle",
        "Nähe gilt nicht als Beleg", "genau ein Urteil mit Grund",
    ):
        assert verlangt in kriterien
    assert "Pflichtanforderungen" in vorgang["description"]


def test_bericht_steht_mit_art_und_ziel_unter_rat(anwender):
    ergebnis = anwender.frage("passung", anwender.stelle)

    assert ergebnis.returncode == 0, ergebnis.stderr
    datei = anwender.rat / "0001.md"
    assert datei.read_text("utf-8") == (
        f"# Rat 0001\n\n- Art: passung\n- Ziel: {anwender.stelle}\n\n{BERICHT}"
    )
    assert f"Ergebnis: {datei}" in ergebnis.stdout
    assert "Urteil: bewerben" not in ergebnis.stdout + ergebnis.stderr


def test_nummer_nimmt_die_stelle_und_laesst_die_bewerbung(anwender):
    arbeit = anwender.daten / "bewerbungen" / "0001"
    arbeit.mkdir(parents=True)
    (arbeit / "stelle.md").write_text("Stelle als Gärtner\n", "utf-8")
    vorher = anwender.stand(anwender.daten / "bewerbungen")

    ergebnis = anwender.frage("passung", "0001")

    assert ergebnis.returncode == 0, ergebnis.stderr
    kopie = anwender.rat / "0001" / "lesemappe" / "stelle.md"
    assert kopie.read_text("utf-8") == "Stelle als Gärtner\n"
    assert "- Ziel: Bewerbung 0001\n" in (
        (anwender.rat / "0001.md").read_text("utf-8")
    )
    assert anwender.stand(anwender.daten / "bewerbungen") == vorher


def test_lesemappe_enthaelt_nur_die_erlaubten_quellen_mit_tag(anwender):
    alt = datetime(2024, 3, 5, 12).astimezone().timestamp()
    os.utime(anwender.daten / "lebenslauf" / "test.yaml", (alt, alt))

    assert anwender.frage("passung", anwender.stelle).returncode == 0

    mappe = anwender.rat / "0001" / "lesemappe"
    dateien = {
        str(p.relative_to(mappe)): p for p in mappe.rglob("*") if p.is_file()
    }
    unterlagen = {
        "stelle.md", "lebenslauf/test.yaml", "lebenslauf/web.yaml",
        "confirmed/0003.yaml",
    }
    assert set(dateien) == {*unterlagen, "index.md"}
    inhalt = "".join(p.read_text("utf-8") for p in dateien.values())
    assert "Er schrieb Kiesel." in inhalt
    assert UNBESTAETIGT not in inhalt
    assert KONTAKT not in inhalt
    zeilen = dateien["index.md"].read_text("utf-8").splitlines()
    assert (
        "- `lebenslauf/test.yaml`: Lebenslauf-Fassung, letzte Änderung "
        "2024-03-05"
    ) in zeilen
    for name in unterlagen:
        (zeile,) = [z for z in zeilen if f"`{name}`" in z]
        assert "letzte Änderung 20" in zeile


def test_ungueltige_bestaetigte_angabe_haelt_ohne_ihren_text(anwender):
    anwender.lege_ab("confirmed/0005.yaml", f"- wert: {UNBESTAETIGT}\n")

    ergebnis = anwender.frage("passung", anwender.stelle)

    assert ergebnis.returncode == 1
    assert "confirmed/0005.yaml: " in ergebnis.stderr
    assert "confirmed.0.text: fehlt" in ergebnis.stderr
    assert UNBESTAETIGT not in ergebnis.stderr
    assert not anwender.rat.exists()


@pytest.mark.parametrize(("argumente", "meldung"), [
    (("lesen", "{stelle}"), "unbekannte ART 'lesen'; vorhanden: passung"),
    (("../passung", "{stelle}"), "vorhanden: passung"),
    (("passung", "{wurzel}/weg.md"), "{wurzel}/weg.md fehlt"),
    (("passung", "0007"), "Bewerbung 0007 fehlt: {daten}/bewerbungen/0007"),
    (("passung", "--weiter", "0007"), "Rat 0007 fehlt: {daten}/rat/0007"),
    (("passung", "--weiter", "7"), "NNNN '7': vierstellige Nummer erwartet"),
])
def test_unbekanntes_haelt_und_legt_nichts_an(anwender, argumente, meldung):
    orte = {
        "stelle": anwender.stelle, "wurzel": anwender.wurzel,
        "daten": anwender.daten,
    }
    vorher = anwender.stand()

    ergebnis = anwender.frage(*(a.format(**orte) for a in argumente))

    assert ergebnis.returncode == 1
    assert meldung.format(**orte) in ergebnis.stderr
    assert anwender.stand() == vorher
    assert not (anwender.ablage / "argv.json").exists()


@pytest.mark.parametrize(("worker", "review", "stand"), [
    (({"feedback": BERICHT},), (HALT,),
     "status awaiting_input, state investigate.decision"),
    (({"event": "blocked", "feedback": GEHEIM},), (), "status "),
])
def test_halt_nennt_lauf_status_und_befehl(anwender, worker, review, stand):
    ergebnis = anwender.frage(
        "passung", anwender.stelle, worker=worker, review=review,
    )

    assert ergebnis.returncode == 1
    assert f"Lauf rat-0001 hält: {stand}" in ergebnis.stderr
    assert "fortsetzen: ki-dev -f investigate resume rat-0001" in ergebnis.stderr
    assert "danach: python -m bewerbung rat passung --weiter 0001" in (
        ergebnis.stderr
    )
    assert not (anwender.rat / "0001.md").exists()
    for text in (GEHEIM, BERICHT.strip()):
        assert text not in ergebnis.stdout + ergebnis.stderr


@pytest.mark.parametrize("worker", [{"feedback": None}, {"feedback": " "}])
def test_fehlender_bericht_nennt_lauf_status_und_befehl(anwender, worker):
    ergebnis = anwender.frage("passung", anwender.stelle, worker=(worker,))

    assert ergebnis.returncode == 1
    assert "Lauf rat-0001" in ergebnis.stderr
    assert "status " in ergebnis.stderr
    assert "python -m bewerbung rat passung " in ergebnis.stderr
    assert not (anwender.rat / "0001.md").exists()


def test_fertiger_lauf_ohne_bericht_nennt_lauf_status_und_befehl(anwender):
    assert anwender.frage("passung", anwender.stelle).returncode == 0
    (anwender.rat / "0001.md").unlink()
    shutil.rmtree(anwender.lauf / "artifacts")

    ergebnis = anwender.frage("passung", "--weiter", "0001")

    assert ergebnis.returncode == 1
    assert (
        f"Lauf rat-0001 ({anwender.lauf}): status finished, state finished, "
        "aber kein Bericht: "
    ) in ergebnis.stderr
    assert (
        f"neuer Lauf: python -m bewerbung rat passung {anwender.stelle}"
    ) in ergebnis.stderr
    assert not (anwender.rat / "0001.md").exists()


def test_weiter_liest_den_fertigen_lauf(anwender):
    assert anwender.frage("passung", anwender.stelle).returncode == 0
    datei = anwender.rat / "0001.md"
    ungestoert = datei.read_text("utf-8")

    nochmal = anwender.frage("passung", "--weiter", "0001")
    datei.unlink()
    ergebnis = anwender.frage("passung", "--weiter", "0001")

    assert nochmal.returncode == 1
    assert f"{datei} gibt es schon" in nochmal.stderr
    assert ergebnis.returncode == 0, ergebnis.stderr
    assert datei.read_text("utf-8") == ungestoert


def test_ablauf_und_frage_stehen_in_der_vorlage(anwender, tmp_path):
    """Eine Kopie des Pakets mit geänderter Vorlage, der Code unverändert."""
    paket = tmp_path / "paket"
    for name in ("bewerbung", "bewerbung_ops", "beispiele"):
        shutil.copytree(WURZEL / name, paket / name)
    vorlage = paket / "bewerbung" / "advice_kinds" / "passung"
    (vorlage / "advice.toml").write_text('flow = "advise-probe"\n', "utf-8")

    ergebnis = subprocess.run(
        [sys.executable, "-m", "bewerbung", "rat", "passung",
         str(anwender.stelle)],
        cwd=paket, env={**anwender.env, **anwender.antworten((), ())},
        capture_output=True, text=True, check=False, timeout=180,
    )

    assert "-f advise-probe start" in ergebnis.stdout, ergebnis.stderr
    assert anwender.argv()[:3] == ["-f", "advise-probe", "start"]
    # Diesen Ablauf kennt ki-dev nicht: kein Lauf, also bleibt nichts liegen.
    assert ergebnis.returncode == 1
    assert "kein Lauf angelegt" in ergebnis.stderr
    assert not anwender.rat.exists()


def test_vorlage_nennt_grenzen_der_rollen_und_des_laufs():
    vorlage = WURZEL / "bewerbung" / "advice_kinds" / "passung"
    profil = tomllib.loads((vorlage / "profile.toml").read_text("utf-8"))

    kosten = [profil[r]["max_budget_usd"] for r in ("worker", "review")]
    runden = profil["limits"]["max_agent_calls"] // len(kosten)
    assert profil["limits"]["max_claude_cost_usd"] >= runden * sum(kosten)
