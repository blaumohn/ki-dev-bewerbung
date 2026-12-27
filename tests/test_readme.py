"""Das README trägt für einen Leser ohne Rückfrage: Reihenfolge, Aufruf, Begriffe, Zahlen."""

import re
import subprocess
import tomllib

import pytest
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


KI_DEV_KLON = "git clone https://github.com/blaumohn/ki-dev.git ki-dev"


def test_installation_und_voraussetzungen_stehen_vor_dem_ersten_befehl():
    text = README.read_text("utf-8")
    erster_befehl = text.index("python -m bewerbung")

    for marke in ("## Installation und Voraussetzungen", "Python ab 3.12",
                  "[ki-dev](https://github.com/blaumohn/ki-dev)", KI_DEV_KLON,
                  'export PATH="$PWD/.venv/bin:$PATH"', "pip install"):
        assert text.index(marke) < erster_befehl, marke
    assert re.findall(r"git clone \S+", text) == ["git clone https://github.com/blaumohn/ki-dev.git"]


def test_readme_nennt_den_testbefehl_in_der_umgebung_von_ki_dev():
    tests = _abschnitt(README.read_text("utf-8"), "Tests")

    assert "in der Umgebung von ki-dev" in re.sub(r"\s+", " ", tests)
    assert "python -m pip install pytest\npython -m pytest\n" in tests


def test_fundstelle_und_belegter_wert_gelten_nur_bei_belegen():
    kopf = re.sub(r"\s+", " ", _abschnitt(README.read_text("utf-8"), "Drei Zusagen"))

    assert "mit Ort, bei Belegen mit Fundstelle und belegtem Wert" in kopf


def test_pyproject_verlangt_python_312_und_nennt_pytest_für_tests():
    with (WURZEL / "pyproject.toml").open("rb") as f:
        projekt = tomllib.load(f)["project"]

    assert projekt["requires-python"] == ">=3.12"
    assert projekt["optional-dependencies"]["test"] == ["pytest"]


def test_readme_ruft_python_überall_gleich_auf():
    aufrufe = set(PYTHON_AUFRUF.findall(README.read_text("utf-8")))

    assert len(aufrufe) == 1, aufrufe


def test_jeder_begriff_aus_skizze_und_stand_steht_in_der_tabelle():
    text = README.read_text("utf-8")

    assert begriffe_ohne_eintrag(text) == []
    kopf = _kopf(text)
    assert all(re.search(rf"\b{begriff}", kopf) for begriff in BEGRIFFE)


BEGRIFF_LINK = re.compile(r'<a href="#begriffe">([^<]+)</a>|\[([^\]]+)\]\(#begriffe\)')


def begriffe_ohne_link(text):
    """Begriffe, die in Skizze und Stand nirgends auf den Abschnitt Begriffe verlinken."""
    verlinkt = [a or b for a, b in BEGRIFF_LINK.findall(_kopf(text))]
    return [begriff for begriff in BEGRIFFE
            if not any(wort.startswith(begriff) for wort in verlinkt)]


def test_jeder_begriff_aus_skizze_und_stand_verlinkt_auf_seine_erklärung():
    assert begriffe_ohne_link(README.read_text("utf-8")) == []


def test_begriff_ohne_link_wird_genannt():
    text = ('# T\n\n<pre>wählt <a href="#begriffe">Fassung</a>, Bogen, '
            '<a href="#begriffe">Belege</a></pre>\n\n[Restliste](#begriffe), '
            'Update-Ablauf\n\n## Begriffe\n\n[Bogen](#begriffe)\n')

    assert begriffe_ohne_link(text) == ["Bogen", "Update-Ablauf"]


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


@pytest.mark.parametrize("name", [
    "antworten/0001.yaml", "bewerbung.sqlite", "bewerbung.sqlite-journal",
])
def test_daten_des_beispielfalls_sind_ignoriert(name):
    ergebnis = subprocess.run(
        ["git", "check-ignore", "-q", f"beispiele/fall/{name}"],
        cwd=WURZEL, timeout=30, check=False)

    assert ergebnis.returncode == 0


def test_restliste_zählt_das_letzte_glied_mit_und_an():
    text = (WURZEL / "docs" / "rollen.md").read_text("utf-8")

    assert re.search(r"`state: open`,\s+jeden früheren Fund", text)
    assert re.search(r"`state: text_changed`\s+und jeden Befund von", text)


def test_readme_hat_höchstens_230_zeilen():
    assert len(README.read_text("utf-8").splitlines()) <= 230


HILFSBEFEHLE = (("pfad", "tests/test_start.py::test_ohne_config_gilt_der_beispielordner"),
                ("markdown", "tests/test_markdown.py::test_beispiel_lebenslauf_als_markdown"),
                ("einsetzen", "tests/test_einsetzen.py::test_ohne_kontaktdatei_gelten_demo_daten"))


def _bedienung():
    return (WURZEL / "docs" / "bedienung.md").read_text("utf-8")


def test_bedienung_beschreibt_die_hilfsbefehle_ohne_konto_mit_zweck_und_beleg():
    abschnitt = _abschnitt(_bedienung(), "Ohne Konto ausprobieren")

    for befehl, testname in HILFSBEFEHLE:
        assert f"**`{befehl}`**" in abschnitt, befehl
        assert f"`{testname}`" in abschnitt, befehl
        zweck = abschnitt[abschnitt.index(f"**`{befehl}`**"):].split("```", 1)[0]
        assert "Belegt von" in zweck, befehl
        assert len(zweck.split("Belegt von")[0].split()) > 5, befehl


def test_readme_verlinkt_den_abschnitt_ohne_konto_ausprobieren():
    assert "(docs/bedienung.md#ohne-konto-ausprobieren)" in README.read_text("utf-8")
