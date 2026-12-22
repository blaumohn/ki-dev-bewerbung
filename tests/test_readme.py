"""Das README trägt für einen Leser ohne Rückfrage: Reihenfolge, Aufruf, Begriffe, Zahlen."""

import re
import subprocess
import tomllib

from doku_hilfen import WURZEL

README = WURZEL / "README.md"
BEGRIFFE = ("Fassung", "Bogen", "Beleg", "Restliste", "Update-Ablauf")
PYTHON_AUFRUF = re.compile(r"\bpython3?\b")
AUFRUFZAHL = re.compile(r"profil\.toml`?\s+(?:setzt|erlaubt höchstens)\s+(\d+)")


def _abschnitt(text, ueberschrift):
    """Text unter `ueberschrift` bis zur nächsten Überschrift gleicher Ebene."""
    treffer = re.search(rf"^## {re.escape(ueberschrift)}\n(.*?)(?=^## |\Z)", text, re.DOTALL | re.MULTILINE)
    return treffer.group(1) if treffer else ""


def _kopf(text):
    """Skizze und Stand: alles vor der ersten Überschrift zweiter Ebene."""
    return re.split(r"^## ", text, maxsplit=1, flags=re.MULTILINE)[0]


def begriffe_ohne_eintrag(text):
    """Begriffe aus Skizze und Stand, deren Name keine Zeile der Tabelle Begriffe eröffnet."""
    kopf = _kopf(text)
    tabelle = _abschnitt(text, "Begriffe")
    zellen = re.findall(r"^\|\s*([^|]+?)\s*\|", tabelle, re.MULTILINE)
    return [begriff for begriff in BEGRIFFE
            if re.search(rf"\b{begriff}", kopf)
            and not any(zelle.startswith(begriff) for zelle in zellen)]


def test_installation_und_voraussetzungen_stehen_vor_dem_ersten_befehl():
    text = README.read_text("utf-8")
    erster_befehl = text.index("python -m bewerbung")

    for marke in ("## Installation und Voraussetzungen", "Python ab 3.11",
                  "pip install"):
        assert text.index(marke) < erster_befehl, marke
    assert "git clone" not in text


def test_readme_ruft_python_überall_gleich_auf():
    aufrufe = set(PYTHON_AUFRUF.findall(README.read_text("utf-8")))

    assert len(aufrufe) == 1, aufrufe


def test_jeder_begriff_aus_skizze_und_stand_steht_in_der_tabelle():
    text = README.read_text("utf-8")

    assert begriffe_ohne_eintrag(text) == []
    kopf = _kopf(text)
    assert all(re.search(rf"\b{begriff}", kopf) for begriff in BEGRIFFE)


def test_begriff_ohne_tabelleneintrag_wird_genannt(tmp_path):
    datei = tmp_path / "README.md"
    datei.write_text(
        "# T\n\nWählt Fassung und Bogen, braucht Belege; Restliste und Update-Ablauf.\n\n"
        "## Begriffe\n\n| Name | Bedeutung |\n|---|---|\n"
        "| Fassung | x |\n| Beleg | y |\n\n## Ende\n\n| Bogen | steht nach der Tabelle |\n",
        "utf-8")

    assert begriffe_ohne_eintrag(datei.read_text("utf-8")) == [
        "Bogen", "Restliste", "Update-Ablauf"]


def test_doku_und_readme_nennen_die_aufrufzahl_des_beispielprofils():
    with (WURZEL / "beispiele" / "profil.toml").open("rb") as f:
        grenze = tomllib.load(f)["limits"]["max_agent_calls"]

    for datei in ("README.md", "docs/rollen.md", "docs/bedienung.md"):
        zahlen = AUFRUFZAHL.findall((WURZEL / datei).read_text("utf-8"))
        assert zahlen == [str(grenze)], datei


def test_pyproject_nennt_pyyaml_unter_den_abhängigkeiten():
    with (WURZEL / "pyproject.toml").open("rb") as f:
        abhängigkeiten = tomllib.load(f)["project"]["dependencies"]

    namen = {re.split(r"[<>=!~\[ ;]", eintrag, maxsplit=1)[0].lower()
             for eintrag in abhängigkeiten}
    assert "pyyaml" in namen


def test_antworten_des_beispielfalls_sind_ignoriert():
    ergebnis = subprocess.run(
        ["git", "check-ignore", "-q", "beispiele/fall/antworten/0001.yaml"],
        cwd=WURZEL, timeout=30, check=False)

    assert ergebnis.returncode == 0


def test_restliste_zählt_das_letzte_glied_mit_und_an():
    text = (WURZEL / "docs" / "rollen.md").read_text("utf-8")

    assert re.search(r"`state: open`,\s+jeden früheren Fund", text)
    assert re.search(r"`state: text_changed`\s+und jeden Befund von", text)


def test_readme_hat_höchstens_200_zeilen():
    assert len(README.read_text("utf-8").splitlines()) <= 200
