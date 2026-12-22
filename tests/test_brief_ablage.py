"""Anschreiben-Bögen: Ablage und Freigabe des Anschreibens."""

import json
import shlex
import subprocess
from pathlib import Path

import yaml
from ablauf_beispiele import (
    FREIGABE_TEXT,
    MEHRBOEGEN,
    _aendere,
    _gemischt,
    _mit_bausteinen,
)
from ablauf_hilfen import (
    BEISPIELE,
    OHNE_BEFUND,
    PRUEFER_TEXT,
    SCHREIBER_TEXT,
    WURZEL,
    _abgelegt,
    _antwort,
    _ohne_bogen,
)

ZWEI_PLAETZE = (
    "{{kontakt.name}}\n\n# Bewerbung: {{frei.stelle}}\n\n"
    "Fester Absatz, *unverändert*.\n\n{{frei.bezug}}\n\n"
    "Grüße\n{{kontakt.name}}\n"
)


def test_bogen_mit_zwei_plaetzen_ergibt_das_anschreiben(fall):
    (fall.ordner / "anschreiben.md").write_text(ZWEI_PLAETZE, "utf-8")
    antwort = _antwort(anschreiben={
        "bogen": "anschreiben",
        "plaetze": {"bezug": "Ihr Team baut Werkzeuge.", "stelle": "Dev"},
    })

    status = fall.starte(antwort)

    assert status["state"] == "freigabe"
    assert _abgelegt(fall)[1] == (
        "{{kontakt.name}}\n\n# Bewerbung: Dev\n\n"
        "Fester Absatz, *unverändert*.\n\nIhr Team baut Werkzeuge.\n\n"
        "Grüße\n{{kontakt.name}}\n"
    )
    (pruefung,) = fall.uebergaben(PRUEFER_TEXT)
    gebaut = pruefung.partition("## Anschreiben")[2]
    assert gebaut.strip() == _abgelegt(fall)[1].strip()


def test_ohne_bogen_kein_anschreiben_und_freigabe(fall):
    status = fall.starte(_ohne_bogen())

    assert (status["status"], status["state"]) == (
        "awaiting_input", "freigabe",
    )
    assert sorted(p.name for p in fall.ausgabe.iterdir()) == [
        "lebenslauf.yaml", "restliste.yaml", "vorschlag.yaml",
    ]
    (meldung,) = fall.uebergaben(FREIGABE_TEXT)
    assert "kein Anschreiben" in meldung.removeprefix(FREIGABE_TEXT)
    (pruefung,) = fall.uebergaben(PRUEFER_TEXT)
    assert "kein Anschreiben" in pruefung.partition("## Anschreiben")[2]
    assert fall.uebergaben(SCHREIBER_TEXT) == []

    assert fall.antworte("freigeben")["state"] == "finished"
    assert not (fall.ausgabe / "anschreiben.md").exists()


def test_freigabe_nennt_den_gewaehlten_bogen(fall):
    fall.starte(_antwort())

    (meldung,) = fall.uebergaben(FREIGABE_TEXT)
    rest = meldung.removeprefix(FREIGABE_TEXT.rstrip())
    assert "aus dem Bogen anschreiben" in rest
    assert "kein Anschreiben" not in rest


def test_freigabe_nennt_den_markdown_befehl_dieser_bewerbung(gross):
    fall = gross
    # ki-dev läuft aus einem fremden Ordner, wie start.py und der Mensch
    # beim Fortsetzen; der Pfad ist trotzdem der des Fallordners.
    woanders = fall.ordner.parent / "woanders"
    woanders.mkdir()
    fall.starte(
        _antwort(), _antwort(text="Kürzer."),
        pruefer=(OHNE_BEFUND,) * 2, ordner=woanders,
    )
    status = fall.rufe(
        "resume", "lauf", "--answer",
        json.dumps({"event": "aendern", "hinweis": "Kürzer."}),
        ordner=woanders,
    )
    assert status["state"] == "freigabe"

    meldungen = fall.uebergaben(FREIGABE_TEXT)
    assert len(meldungen) == 2
    lebenslauf = fall.ausgabe.resolve() / "lebenslauf.yaml"
    for meldung in meldungen:
        (befehl,) = [
            zeile for zeile in meldung.splitlines()
            if "python -m bewerbung markdown" in zeile
        ]
        assert Path(shlex.split(befehl)[-1].removesuffix(")")).resolve() == (
            lebenslauf
        )
        assert "--sprache" in meldung
    # Der Befehl läuft so, wie er dasteht, aus einem fremden Ordner.
    ergebnis = subprocess.run(
        ["sh", "-c", befehl], cwd=woanders, env=fall.env,
        capture_output=True, text=True, check=False, timeout=60,
    )
    assert ergebnis.returncode == 0, ergebnis.stderr
    for schluessel in yaml.safe_load(lebenslauf.read_text("utf-8")):
        assert f"# {schluessel}" in ergebnis.stdout.splitlines()


def test_readme_beschreibt_den_markdown_befehl():
    readme = (WURZEL / "docs" / "bedienung.md").read_text("utf-8")
    assert "python -m bewerbung markdown" in readme
    assert "--sprache" in readme


def test_null_nach_hinweis_entfernt_das_alte_anschreiben(gross):
    gross.starte(_antwort(), _ohne_bogen(), pruefer=(OHNE_BEFUND,) * 2)
    assert (gross.ausgabe / "anschreiben.md").exists()

    status = _aendere(gross, "Ohne Anschreiben.")

    assert status["state"] == "freigabe"
    assert not (gross.ausgabe / "anschreiben.md").exists()


def test_mehrere_boegen_stehen_je_name_in_der_uebergabe(mehrere):
    fall = mehrere

    fall.starte(_gemischt())

    (uebergabe,) = fall.uebergaben()
    boegen = uebergabe.partition("## Anschreiben-Bögen")[2]
    zeilen = [z for z in boegen.splitlines() if z.startswith("- ")]
    assert [z.split(" (")[1].split(",")[0] for z in zeilen] == [
        "Name: de/web", "Name: en/web",
    ]
    assert _abgelegt(fall)[1] == _mit_bausteinen(_gemischt())


def test_kein_beispielordner_enthaelt_vorlage():
    assert list(BEISPIELE.rglob("vorlage.md")) == []
    assert len(MEHRBOEGEN) == 2
