"""Rollentext des Auswählers und Doku: gezieltes Lesen der Rohdateien."""

import re
import subprocess
import sys

from tests.ablauf_hilfen import ROLLENTEXT, WURZEL
from tests.doku_hilfen import doku_text


def _text():
    return " ".join(ROLLENTEXT.split())


def test_grundlage_wird_ganz_vor_der_antwort_gelesen():
    assert "Lies die gewählte Grundlage ganz, bevor du antwortest" in _text()


def test_beispiel_bestimmt_listenpositionen_mit_python_und_jq():
    text = _text()

    assert "yaml.safe_load" in text
    assert "python3 -c" in text
    assert "| jq " in text
    assert "to_entries" in text
    assert "ab 0" in text


def test_beispielbefehl_liefert_positionen_ab_null(tmp_path):
    zeile = next(
        z for z in ROLLENTEXT.splitlines() if z.strip().startswith("python3 -c")
    )
    python_teil = re.search(r"python3 -c '(.*?)' \S+", zeile).group(1)
    datei = tmp_path / "web.yaml"
    datei.write_text("liste:\n  - von: 2020-01-02\n  - von: 2021-03-04\n")

    ausgabe = subprocess.run(
        [sys.executable, "-c", python_teil, str(datei)],
        capture_output=True, text=True, check=True,
    ).stdout

    assert '"2020-01-02"' in ausgabe
    assert '"2021-03-04"' in ausgabe


def test_andere_fassungen_gezielt_lesen_ohne_sprachfilter():
    text = _text()

    assert "nach eigenem Urteil gezielt" in text
    assert "Filtere nicht vorab nach Sprache" in text


def test_verweise_sind_wege_in_rohdateien_mit_vorsatz_aus_der_liste():
    text = _text()

    assert "Ein Verweis ist ein Weg in der Rohdatei" in text
    assert "Vorsatz ist der Name aus der Liste" in text
    assert "unten je Name" not in text
    assert "Vor jedem Listenelement steht" not in text


def test_datumswerte_in_belegen_sind_iso_text():
    text = _text()

    assert "Datumswerte sind Text in ISO-Form" in text
    assert "typgenau" in text


def test_projektbeleg_nennt_anwendungen_vor_dem_bau_an_sich_selbst():
    text = _text()

    assert "projekt:NAME:FUNDSTELLE" in text
    assert "zuerst, wofür es benutzt wird und was damit entstand" in text
    assert text.index("wofür es benutzt wird") < text.index(
        "an sich selbst gebaut wurde, ist kein Hauptbeleg"
    )
    assert "nicht, was der Bewerber selbst getan hat" in text


def test_readme_nennt_gezieltes_lesen_unter_rollen_und_kosten():
    readme = " ".join((WURZEL / "docs" / "rollen.md").read_text("utf-8").split())
    rollen = readme.partition("## Rollen und Kosten")[2].partition(" ## ")[0]
    auswaehler = rollen.partition("- `schreiber`")[0]

    assert "liest gezielt" in auswaehler
    assert "Zeichenzahl" in auswaehler
    assert "`--max-zeichen`" in auswaehler


def test_doku_sagt_nicht_dass_die_auswahl_alle_inhalte_sieht():
    profil = (WURZEL / "beispiele/profil.toml").read_text("utf-8")
    for name, roh in (("Doku", doku_text()), ("beispiele/profil.toml", profil)):
        text = " ".join(roh.split())
        for satz in ("alle Bögen", "alle Fassungen"):
            assert satz not in text, (name, satz)
