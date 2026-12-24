"""Bausteine je Sprachordner."""

import json
import shutil
import subprocess
import sys
import tomllib
from pathlib import Path

from ablauf_beispiele import (
    BAUSTEINE,
    FREIGABE_TEXT,
    _baustein,
    _heute,
    _lies_und_lege_ab,
    _mit_bausteinen,
    _sprachantwort,
    _sprachordner,
)
from ablauf_hilfen import (
    ABLAUF,
    BEISPIELE,
    BOGEN,
    PRUEFER_TEXT,
    SCHREIBER_TEXT,
    WURZEL,
    _abgelegt,
    _antwort,
    _bogen,
    _text,
)
from doku_hilfen import doku_text
from eingabe_hilfen import _ablauf_schreiben, _sprachen_schreiben

from bewerbung_ops.anschreiben import zusammensetzen

VERMERK_KENNUNG = "example.org/bewerbung-vermerk"


def test_lauf_mit_bausteinen_haelt_zur_freigabe_mit_bausteinen(mehrere):
    fall = mehrere
    antwort = _sprachantwort("de/web")

    status = fall.starte(antwort)

    assert (status["status"], status["state"]) == (
        "awaiting_input", "freigabe",
    )
    anschreiben = _abgelegt(fall)[1]
    assert anschreiben == _mit_bausteinen(antwort)
    kopf = _baustein("de", "kopf").strip("\n")
    assert anschreiben.startswith(f"{kopf}\n\n# Bewerbung: Text.")
    assert BAUSTEINE["de"]["gruss"].strip("\n") in anschreiben
    assert anschreiben.endswith(BAUSTEINE["de"]["vermerk"])
    assert "{{baustein." not in anschreiben
    assert "{{bewerbung." not in anschreiben
    assert _heute("de") in anschreiben
    # Kontakt- und Link-Platzhalter aus den Bausteinen bleiben stehen.
    for platzhalter in ("{{kontakt.name}}", "{{kontakt.telefon}}",
                        "{{link.ablauf}}", "{{link.geruest}}"):
        assert platzhalter in anschreiben
    auswahl = fall.uebergaben()
    schreiber = fall.uebergaben(SCHREIBER_TEXT)
    pruefer = fall.uebergaben(PRUEFER_TEXT)
    assert auswahl and schreiber and pruefer
    assert "- anschreiben/de/web.md (Name: de/web, " in auswahl[0]
    assert "- anschreiben/en/web.md (Name: en/web, " in auswahl[0]
    for uebergabe in (*auswahl, *schreiber, *pruefer):
        assert VERMERK_KENNUNG not in uebergabe
        assert "{{link." not in uebergabe
        for sprache in BAUSTEINE.values():
            for text in sprache.values():
                assert text.strip() not in uebergabe
    (meldung,) = fall.uebergaben(FREIGABE_TEXT)
    assert "aus dem Bogen de/web" in meldung

    # Das Kontakt-Skript ersetzt sie dort wie bisher.
    ziel = fall.ordner.parent / "ziel"
    env = {**fall.env, "XDG_CONFIG_HOME": str(fall.ordner.parent / "leer")}
    ergebnis = subprocess.run(
        [sys.executable, str(WURZEL / "kontakt" / "einsetzen.py"),
         str(fall.ausgabe), "--ziel", str(ziel),
         "--link", "ablauf=https://example.org/ablauf",
         "--link", "geruest=https://example.org/geruest"],
        env=env, capture_output=True, text=True, check=False, timeout=60,
    )
    assert ergebnis.returncode == 0, ergebnis.stderr
    (fertig,) = ziel.rglob("anschreiben.md")
    text = fertig.read_text("utf-8")
    assert "{{" not in text
    assert "https://example.org/ablauf" in text
    assert text.startswith("Demo Beispielname\n")


def test_bogen_ohne_vermerk_ergibt_keinen_vermerk(tmp_path):
    ordner = _sprachordner(tmp_path)
    antwort = _sprachantwort("en/web")

    eingelesen, anschreiben = _lies_und_lege_ab(ordner, antwort)

    assert "vermerk" in eingelesen["bausteine"]["en"]
    assert anschreiben == _mit_bausteinen(antwort)
    assert "example.org/application-note" not in anschreiben
    assert anschreiben.startswith(_baustein("en", "kopf"))
    assert anschreiben.endswith(BAUSTEINE["en"]["gruss"])


def test_bausteine_nach_dem_einlesen_wirken_nicht(tmp_path):
    ordner = _sprachordner(tmp_path)
    datei = ordner / "anschreiben" / "de" / "bausteine" / "vermerk.md"
    antwort = _sprachantwort("de/web")

    _, anschreiben = _lies_und_lege_ab(
        ordner, antwort, lambda: datei.write_text("Anders.\n", "utf-8")
    )

    assert anschreiben.endswith(BAUSTEINE["de"]["vermerk"])
    assert "Anders" not in anschreiben


def test_baustein_ohne_rand_zeilenenden(tmp_path):
    ordner = _sprachordner(tmp_path)
    datei = ordner / "anschreiben" / "de" / "bausteine" / "gruss.md"
    datei.write_text("\n\n  Grüße\n{{kontakt.name}}\r\n\n", "utf-8")
    antwort = _sprachantwort("de/web")

    _, anschreiben = _lies_und_lege_ab(ordner, antwort)

    assert "\n\n  Grüße\n{{kontakt.name}}\n\n" in anschreiben
    assert "\n\n\n" not in anschreiben


def test_fehlender_baustein_haelt_vor_dem_ersten_aufruf(mehrere):
    fall = mehrere
    (fall.ordner / "anschreiben" / "de" / "bausteine" / "kopf.md").unlink()

    status = fall.starte(_sprachantwort("de/web"))

    assert (status["status"], status["state"]) == ("stopped", "einlesen")
    meldung = json.dumps(status, ensure_ascii=False)
    assert "anschreiben/de/web.md: Baustein kopf fehlt" in meldung
    assert fall.uebergaben() == []
    assert not fall.ausgabe.exists()


def test_bisherige_ablage_ist_bytegleich(fall):
    antwort = _antwort()

    fall.starte(antwort)

    datei = fall.ausgabe / "anschreiben.md"
    assert datei.read_bytes() == _text(antwort).encode("utf-8")
    assert datei.read_bytes() == zusammensetzen(
        {"anschreiben": BOGEN}, antwort["anschreiben"]
    ).encode("utf-8")


def test_bausteine_nur_bei_einlesen_und_ablage():
    """Die Ablage der Auswahl liest sie nur, um Übersetzungsbedarf zu finden."""
    text = ABLAUF.read_text("utf-8")
    assert "vermerk" not in text
    ablauf = tomllib.loads(text)
    for name, op in ablauf["op"].items():
        ausgabe = op.get("output", {})
        if name == "einlesen":
            assert ausgabe["bausteine"] == ["bausteine"]
        else:
            assert "bausteine" not in json.dumps(ausgabe), name
        if name in ("brief_ablage", "auswahl_ablage"):
            assert "bausteine" in op["input"]
        else:
            assert "bausteine" not in op["input"], name
    for zustand in ablauf["state"]:
        assert "bausteine" not in json.dumps(zustand), zustand["id"]
    assert "bausteine" not in json.dumps(ablauf["vocabulary"])


def test_readme_beschreibt_bausteine_und_vermerk():
    readme = (WURZEL / "docs" / "daten.md").read_text("utf-8")
    abschnitt = readme.split("## Bausteine\n")[1].split("\n## ")[0]
    abschnitt = " ".join(abschnitt.split())
    for teil in ("{{baustein.NAME}}", "anschreiben/<sprache>/bausteine/",
                 "{{link.NAME}}", "--link", "Bogen `null`",
                 "der Prüfer sieht den Vermerk also nicht",
                 "Baustein `vermerk`", "{{baustein.vermerk}}"):
        assert teil in abschnitt, teil
    boegen = readme.split("## Anschreiben-Bögen\n")[1].split("\n## ")[0]
    for teil in ("Sprachordner", "`de/`", "`de/web`", "{{baustein.NAME}}"):
        assert teil in boegen, teil
    assert "ohne die [Bausteine](#bausteine)" in " ".join(readme.split())
    assert "vermerk =" not in doku_text()
    for zeile in readme.splitlines():
        assert not ("config.toml" in zeile and "vermerk" in zeile), zeile


def test_flacher_ordner_ergibt_bytegleich_das_anschreiben(tmp_path):
    ordner = Path(shutil.copytree(BEISPIELE / "fall", tmp_path / "flach"))
    _ablauf_schreiben(ordner)
    _sprachen_schreiben(ordner)
    (ordner / "anschreiben").mkdir()
    (ordner / "anschreiben.md").rename(ordner / "anschreiben" / "web.md")
    (ordner / "anschreiben" / "alt").mkdir()
    (ordner / "anschreiben" / "alt" / "x.md").write_text("X", "utf-8")
    antwort = _bogen("web")

    eingelesen, anschreiben = _lies_und_lege_ab(ordner, antwort)

    assert eingelesen["bausteine"] == {}
    assert anschreiben.encode("utf-8") == zusammensetzen(
        {"web": BOGEN}, antwort["anschreiben"]
    ).encode("utf-8")
