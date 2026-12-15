"""Der schlanke Renderer: python -m bewerbung markdown DATEI."""

import subprocess
import sys
from pathlib import Path

import pytest
import yaml

from bewerbung.markdown import markdown

WURZEL = Path(__file__).resolve().parent.parent
BEISPIEL = WURZEL / "beispiele" / "fall" / "lebenslauf.yaml"


def _rufe(*argumente, ordner=WURZEL):
    return subprocess.run(
        [sys.executable, "-m", "bewerbung", "markdown", *argumente],
        cwd=ordner, capture_output=True, text=True, check=False, timeout=60,
    )


def _listeneintraege(wert):
    """Anfang des Punkts je Listeneintrag; eine Zuordnung in der Liste
    beginnt mit ihrem ersten Schlüssel und Wert."""
    if isinstance(wert, dict):
        for unter in wert.values():
            yield from _listeneintraege(unter)
    elif isinstance(wert, list):
        for eintrag in wert:
            if isinstance(eintrag, dict):
                schluessel, erster = next(iter(eintrag.items()))
                yield f"{schluessel}: {erster}"
            else:
                yield str(eintrag)
            yield from _listeneintraege(eintrag)


def test_beispiel_lebenslauf_als_markdown():
    ergebnis = _rufe(str(BEISPIEL))

    assert ergebnis.returncode == 0, ergebnis.stderr
    assert ergebnis.stderr == ""
    zeilen = ergebnis.stdout.splitlines()
    daten = yaml.safe_load(BEISPIEL.read_text("utf-8"))
    for schluessel in daten:
        assert f"# {schluessel}" in zeilen
    punkte = [z.lstrip() for z in zeilen if z.lstrip().startswith("- ")]
    for eintrag in _listeneintraege(daten):
        assert any(p.startswith(f"- {eintrag}") for p in punkte), eintrag


def test_befehl_mit_cd_laeuft_aus_jedem_ordner(tmp_path):
    (tmp_path / "ausgabe").mkdir()
    datei = tmp_path / "ausgabe" / "lebenslauf.yaml"
    datei.write_text("titel: Test\n", "utf-8")

    befehl = f"cd {WURZEL} && {sys.executable} -m bewerbung markdown {datei}"
    ergebnis = subprocess.run(
        ["sh", "-c", befehl],
        cwd=tmp_path, capture_output=True, text=True, check=False,
        timeout=60,
    )

    assert ergebnis.returncode == 0, ergebnis.stderr
    assert ergebnis.stdout == "# titel\n\nTest\n"


MEHRSPRACHIG = {
    "titel": {"default": "R&D", "de": "Entwicklung", "en": "Development"},
    "punkte": [
        {"default": "QA", "de": "Tests", "en": "Testing", "de-at": "Prüfungen"}
    ],
    "ort": {"stadt": "Musterstadt", "en": "Sample City"},
    "kontakt": {"default": "info@example.org", "de": "Büro"},
    "sprachlos": {"default": "info@example.org"},
}


@pytest.mark.parametrize(
    ("sprache", "titel", "punkt", "kontakt"),
    [
        ("en", "Development", "Testing", "info@example.org"),
        ("de", "Entwicklung", "Tests", "Büro"),
        ("fr", "R&D", "QA", "info@example.org"),
        (None, "R&D", "QA", "info@example.org"),
        ("de-AT", "R&D", "Prüfungen", "info@example.org"),
    ],
)
def test_mehrsprachige_werte(sprache, titel, punkt, kontakt):
    text = markdown(MEHRSPRACHIG, sprache)

    assert f"# titel\n\n{titel}\n" in text
    assert f"# punkte\n\n- {punkt}\n" in text
    assert f"# kontakt\n\n{kontakt}\n" in text
    assert "# sprachlos\n\ninfo@example.org\n" in text
    # Andere Schlüssel als default und Sprachkürzel: nicht mehrsprachig.
    assert "## stadt" not in text
    assert "stadt: Musterstadt\n\nen: Sample City" in text


def test_mehrsprachig_ohne_default_gilt_der_einzige_wert():
    assert markdown({"a": {"de": "Haus"}}, "en") == "# a\n\nHaus\n"


def test_mehrere_sprachen_ohne_treffer_und_default_bleiben_zuordnung():
    text = markdown({"a": {"de": "Haus", "en": "House"}}, "fr")

    assert text == "# a\n\nde: Haus\n\nen: House\n"


def test_anzeige_importiert_keine_eigene_erkennung():
    quelle = (WURZEL / "bewerbung" / "markdown.py").read_text("utf-8")

    assert "SPRACHKUERZEL" not in quelle
    assert "a-z]{2}" not in quelle


def test_sprache_als_argument(tmp_path):
    datei = tmp_path / "lebenslauf.yaml"
    datei.write_text(yaml.safe_dump(MEHRSPRACHIG), "utf-8")

    mit_en = _rufe(str(datei), "--sprache", "en")
    mit_fr = _rufe(str(datei), "--sprache", "fr")
    ohne = _rufe(str(datei))

    assert "# titel\n\nDevelopment\n" in mit_en.stdout
    assert "# titel\n\nR&D\n" in mit_fr.stdout
    assert "# titel\n\nR&D\n" in ohne.stdout
    assert "stadt: Musterstadt" in ohne.stdout


def test_aufbau_ohne_schema():
    daten = {
        "person": {
            "name": "Erika",
            "aktiv": True,
            "adresse": {"ort": "Musterstadt"},
            "tags": ["a", "b"],
        },
        "geheim": False,
        "zahl": 3,
    }

    assert markdown(daten) == (
        "# person\n\nname: Erika\n\n## adresse\n\nort: Musterstadt\n\n"
        "## tags\n\n- a\n- b\n\n# zahl\n\n3\n"
    )


def test_text_wird_nicht_zu_html():
    assert markdown({"m": "<Motivation>"}) == "# m\n\n\\<Motivation>\n"


@pytest.mark.parametrize(
    ("inhalt", "teil"),
    [
        (None, "No such file"),
        ("a: [1, 2\n", "while parsing"),
        ("- nur\n- eine Liste\n", "keine Zuordnung"),
        ("", "keine Zuordnung"),
        (b"\xff\xfe", "decode"),
    ],
    ids=["fehlt", "kein-yaml", "liste", "leer", "kein-utf8"],
)
def test_fehlende_oder_ungueltige_datei(tmp_path, inhalt, teil):
    datei = tmp_path / "lebenslauf.yaml"
    if isinstance(inhalt, bytes):
        datei.write_bytes(inhalt)
    elif inhalt is not None:
        datei.write_text(inhalt, "utf-8")

    ergebnis = _rufe(str(datei))

    assert ergebnis.returncode == 1
    assert ergebnis.stdout == ""
    assert ergebnis.stderr.startswith(f"Fehler: {datei}: ")
    assert teil in ergebnis.stderr
    assert "Traceback" not in ergebnis.stderr


def test_ordner_statt_datei(tmp_path):
    ergebnis = _rufe(str(tmp_path))

    assert ergebnis.returncode == 1
    assert ergebnis.stderr.startswith("Fehler: ")
    assert "Traceback" not in ergebnis.stderr
