"""Textstellen, Sprachen und Paketdateien aus Pfaden und Text."""

import pytest

from bewerbung.project_scan import packages, parts, passages, readme


def _stellen(text):
    return [(p["source"], p["section"], p["text"]) for p in passages("R.md", text)]


def test_absaetze_stehen_zeilengenau_unter_ihrer_ueberschrift():
    text = (
        "Vorweg.\n\n# Kiesel #\nSortiert  Steine\n  nach Größe. \n\n\n"
        "- Punkt\n- C#\n\n## Bau mit C#\n\nBuild in Python."
    )

    assert _stellen(text) == [
        ("R.md:1", None, "Vorweg."),
        ("R.md:4-5", "Kiesel", "Sortiert  Steine\n  nach Größe. "),
        ("R.md:8-9", "Kiesel", "- Punkt\n- C#"),
        ("R.md:13", "Bau mit C#", "Build in Python."),
    ]


@pytest.mark.parametrize("zaun", ["```", "~~~~"])
def test_codeblock_ist_mit_zaun_und_leerzeilen_eine_stelle(zaun):
    block = f"{zaun}sh\n# kein Titel\n\npython deploy.py\n{zaun}"

    assert _stellen(f"# A\nAufruf:\n{block}\nDanach.\n") == [
        ("R.md:2", "A", "Aufruf:"),
        ("R.md:3-7", "A", block),
        ("R.md:8", "A", "Danach."),
    ]


@pytest.mark.parametrize("block", [
    "1. ```sh\n   # kein Titel\n\n   make\n   ```",
    "> ```\n> # kein Titel\n>\n> make\n> ```",
    "      ```\n      # kein Titel\n\n      make\n      ```",
    "````\n```\n\n# kein Titel\n```\n````",
], ids=["liste", "zitat", "eingerueckt", "laengerer-zaun"])
def test_codeblock_in_liste_zitat_und_mit_laengerem_zaun(block):
    assert _stellen(f"{block}\n\n# B\n\nText.\n") == [
        ("R.md:1-5" if "````" not in block else "R.md:1-6", None, block),
        (f"R.md:{block.count(chr(10)) + 5}", "B", "Text."),
    ]


def test_codeblock_ohne_endzaun_reicht_bis_zum_dateiende():
    assert _stellen("A.\n\n```\nx\n\n# y\n") == [
        ("R.md:1", None, "A."), ("R.md:3-6", None, "```\nx\n\n# y"),
    ]


def test_code_in_der_zeile_ist_kein_zaun():
    assert _stellen("```make``` baut.\n\n# B\n\nText.\n") == [
        ("R.md:1", None, "```make``` baut."), ("R.md:5", "B", "Text."),
    ]


def test_unterstrichene_ueberschrift_ist_section_und_eigene_stelle():
    assert _stellen("Kiesel\n======\nText.\n\nBau\n---\n\nPython.\n") == [
        ("R.md:1-2", None, "Kiesel\n======"), ("R.md:3", "Kiesel", "Text."),
        ("R.md:5-6", "Kiesel", "Bau\n---"), ("R.md:8", "Bau", "Python."),
    ]


def test_absatz_vor_einer_trennlinie_geht_nicht_verloren():
    assert _stellen("Der Build läuft in Python.\n---\n\n# Web\n\nPHP.\n") == [
        ("R.md:1-2", None, "Der Build läuft in Python.\n---"),
        ("R.md:6", "Web", "PHP."),
    ]


@pytest.mark.parametrize("text", [
    "- Punkt\n---", "  - Punkt\n---", "1. Punkt\n---", "| a |\n---",
    "---\ntitel: x\n---", "#hashtag\nText", "    # Code",
])
def test_text_der_nur_wie_eine_ueberschrift_aussieht_bleibt_stelle(text):
    ende = text.count("\n") + 1
    ort = "R.md:1" if ende == 1 else f"R.md:1-{ende}"

    assert _stellen(text) == [(ort, None, text)]


def test_crlf_wird_lf_und_ergibt_dieselben_stellen_und_zeilen():
    text = "# A\n\nx\n  y \n\n```\n\nz\n```\n\nBau\n---\n"

    assert _stellen(text.replace("\n", "\r\n")) == _stellen(text) == [
        ("R.md:3-4", "A", "x\n  y "), ("R.md:6-9", "A", "```\n\nz\n```"),
        ("R.md:11-12", "A", "Bau\n---"),
    ]


def test_zeilentrenner_im_text_verschiebt_keine_zeile():
    # Python trennte bei splitlines auch am Zeilentrenner U+2028.
    assert _stellen("x\u2028y\nz\n") == [("R.md:1-2", None, "x\u2028y\nz")]


@pytest.mark.parametrize("text", ["", "\n\n", "# Nur Titel\n"])
def test_readme_ohne_text_hat_keine_stelle(text):
    assert _stellen(text) == []


def test_teile_je_oberstem_ordner_und_sprache():
    dateien = [
        "web/b.ts", "build/tief/z.py", "setup.py", "build/a.PY", "web/a.php",
        "README.md", "daten/x.json", "Makefile", "build/run.sh",
    ]

    assert parts(dateien) == [
        {"path": ".", "language": "Python", "files": 1, "source": "setup.py"},
        {"path": "build", "language": "Bash/Shell", "files": 1,
         "source": "build/run.sh"},
        {"path": "build", "language": "Python", "files": 2,
         "source": "build/a.PY"},
        {"path": "web", "language": "PHP", "files": 1, "source": "web/a.php"},
        {"path": "web", "language": "TypeScript", "files": 1,
         "source": "web/b.ts"},
    ]


def test_paketdateien_in_jedem_ordner():
    genannt = [
        "Cargo.toml", "Gemfile", "a/b/requirements-dev.txt", "build.gradle",
        "composer.json", "go.mod", "pom.xml", "pyproject.toml",
        "requirements.txt", "web/package.json",
    ]

    assert packages([
        *reversed(genannt), "package.json.bak", "web/package-lock.json",
        "requirements/liste.md",
    ]) == genannt


@pytest.mark.parametrize(("dateien", "erwartet"), [
    (["README", "README.txt", "README.rst", "readme.MD"], "readme.MD"),
    (["README", "README.txt", "Readme.rst"], "Readme.rst"),
    (["README", "README.txt"], "README.txt"),
    (["README"], "README"),
    (["docs/README.md", "README.html"], None),
])
def test_readme_nur_aus_der_wurzel_in_fester_reihenfolge(dateien, erwartet):
    assert readme(dateien) == erwartet
