"""Hinweis nur zum Brief: brief_aendern geht von der Freigabe an den Schreiber."""

import json
import subprocess

import pytest
import yaml
from ablauf_beispiele import (
    ERSTER,
    ERSTER_BRIEF,
    FREIGABE_TEXT,
    _aendere,
    _befund,
    _brief_text,
    _ersetzung,
    _hinweisblock,
    _wege,
)
from ablauf_hilfen import (
    ABLAUF,
    BOGEN,
    OHNE_BEFUND,
    ROLLENTEXT,
    SCHREIBER_TEXT,
    _abgelegt,
    _antwort,
    _brief,
    _ohne_bogen,
)
from blind_hilfen import _blind_read, _einwand, freigabe_meldung

from bewerbung_ops.anschreiben import plaetze

ZWEITER = "Bezug zur Stelle zuerst."


def _brief_aendern(fall, hinweis):
    return fall.rufe(
        "resume", "lauf", "--answer",
        json.dumps({"event": "brief_aendern", "hinweis": hinweis}),
    )


def _lebenslauf(fall):
    return (fall.ausgabe / "lebenslauf.yaml").read_bytes()


def _hinweise(fall):
    datei = fall.ausgabe / "hinweise.yaml"
    return yaml.safe_load(datei.read_text("utf-8"))


def _aufrufe(status):
    return status["usage"]["calls"]


def test_brief_aendern_geht_ohne_auswahl_an_den_schreiber(gross):
    gross.starte(
        _antwort("Erste Auswahl."),
        schreiber=(_brief(text="Erster Brief."), _brief(text="Zweiter.")),
        pruefer=(OHNE_BEFUND,) * 2,
    )
    lebenslauf = _lebenslauf(gross)
    vorher = _aufrufe(gross.rufe("status", "lauf"))

    status = _brief_aendern(gross, ERSTER)

    assert status["state"] == "freigabe"
    # Schreiber, Prüfer, Brief-Leser und Leser ohne Vorwissen, keine Auswahl.
    assert _aufrufe(status) - vorher == 4
    assert len(gross.uebergaben(ROLLENTEXT)) == 1
    wege = _wege(gross)
    assert ("freigabe", "brief_aendern", "confirm_letter") in wege
    assert ("confirm_letter", "done", "letter_hint") in wege
    assert ("letter_hint", "gemerkt", "brief") in wege
    assert ("hinweise", "gemerkt", "auswahl") not in wege
    # Der Lebenslauf bleibt bytegleich, der Brief ist neu.
    assert _lebenslauf(gross) == lebenslauf
    assert "Zweiter." in _abgelegt(gross)[1]
    assert _hinweise(gross) == [ERSTER]


def test_schreiber_sieht_hinweis_und_letzten_brief(gross):
    gross.starte(
        _antwort(),
        schreiber=(_brief(text="Erster Brief."), _brief(text="Zweiter.")),
        pruefer=(OHNE_BEFUND,) * 2,
    )

    _brief_aendern(gross, ERSTER)

    vorher, nachher = gross.uebergaben(SCHREIBER_TEXT)
    assert "## Hinweis des Menschen" not in vorher
    assert ERSTER in _hinweisblock(nachher)
    assert "Erster Brief." in nachher.partition("## Dein letzter Brief")[2]
    assert "## E-Mail des Briefs" in nachher


def test_spaeteres_aendern_zeigt_beide_hinweise_der_auswahl(gross):
    gross.starte(
        _antwort("Erste Auswahl."), _antwort("Zweite Auswahl."),
        schreiber=(_brief(text="Eins."), _brief(text="Zwei."),
                   _brief(text="Drei.")),
        pruefer=(OHNE_BEFUND,) * 3,
    )
    _brief_aendern(gross, ERSTER)

    status = _aendere(gross, ZWEITER)

    assert status["state"] == "freigabe"
    assert ("hinweise", "gemerkt", "auswahl") in _wege(gross)
    assert _hinweise(gross) == [ERSTER, ZWEITER]
    zweite_auswahl = gross.uebergaben(ROLLENTEXT)[-1]
    block = _hinweisblock(zweite_auswahl)
    assert ERSTER in block
    assert ZWEITER in block


@pytest.mark.parametrize(
    "antwort",
    [{"event": "brief_aendern"}, {"event": "brief_aendern", "hinweis": ""},
     {"event": "brief_aendern", "hinweis": "  "},
     {"event": "brief_aendern", "hinweis": "x" * 2001}],
    ids=["ohne", "leer", "nur-leerzeichen", "zu-lang"],
)
def test_brief_aendern_ohne_gueltigen_hinweis_wird_abgewiesen(fall, antwort):
    erster = _antwort()
    fall.starte(erster)

    abgewiesen = subprocess.run(
        ["ki-dev", "-f", str(ABLAUF), "resume", "lauf",
         "--answer", json.dumps(antwort), "--runs-dir", str(fall.laeufe)],
        cwd=fall.ordner, env=fall.env, capture_output=True, text=True,
        check=False, timeout=120,
    )

    assert abgewiesen.returncode != 0
    assert "hinweis" in abgewiesen.stdout + abgewiesen.stderr
    assert len(fall.uebergaben(SCHREIBER_TEXT)) == 1
    assert not (fall.ausgabe / "hinweise.yaml").exists()
    assert fall.antworte("freigeben")["state"] == "finished"


def test_brief_aendern_ohne_anschreiben_haelt_mit_meldung(fall):
    fall.starte(_ohne_bogen())
    vorher = _aufrufe(fall.rufe("status", "lauf"))

    status = _brief_aendern(fall, ERSTER)

    assert status["state"] == "freigabe"
    assert _aufrufe(status) == vorher
    assert not (fall.ausgabe / "hinweise.yaml").exists()
    assert ("letter_hint", "no_letter", "freigabe") in _wege(fall)
    meldung = fall.uebergaben(FREIGABE_TEXT)[-1]
    assert "## Meldung zur letzten Antwort" in meldung
    assert "brief_aendern: Es gibt kein Anschreiben" in meldung
    # Die Meldung steht als eigener Block, danach folgen die Zeilen
    # zum Anschreiben.
    assert "Mit aendern geht der Hinweis an die Auswahl.\n\nDiesmal" in meldung
    erste = fall.uebergaben(FREIGABE_TEXT)[0]
    assert "## Meldung zur letzten Antwort" not in erste


def test_meldung_erscheint_nach_aendern_nicht_erneut(fall):
    fall.starte(_ohne_bogen(), _ohne_bogen(), pruefer=(OHNE_BEFUND,) * 2)
    _brief_aendern(fall, ERSTER)

    status = _aendere(fall, ZWEITER)

    assert status["state"] == "freigabe"
    assert _hinweise(fall) == [ZWEITER]
    assert "## Meldung zur letzten Antwort" not in (
        fall.uebergaben(FREIGABE_TEXT)[-1]
    )


def _brief_je_platz(praefix):
    """Jeder Platz mit eigenem Text, damit eine Ersetzung ihn genau trifft."""
    namen = plaetze(BOGEN)
    return _brief(
        {name: f"{praefix} {nummer}." for nummer, name in enumerate(namen)}
    )


def _korrektur(alt, neu):
    return {
        "event": "done", "ersetzungen": [{"alt": alt, "neu": neu}],
        "email_neu": None, "kept": [],
    }


def test_nach_brief_aendern_geht_erster_befund_zum_schreiber(fall):
    befund = _befund("brief", "Satz stimmt nicht.")
    fall.starte(
        _antwort(),
        schreiber=(
            _brief_je_platz("Eins"), _korrektur("Eins 0.", "Eins A."),
            _brief_je_platz("Zwei"), _korrektur("Zwei 0.", "Zwei A."),
        ),
        pruefer=(befund, OHNE_BEFUND, befund, OHNE_BEFUND),
    )
    # Eine Korrekturrunde des Schreibers ist vorbei: runde = 1.
    assert _wege(fall).count(
        ("auswertung", "ueberarbeiten", "ueberarbeitung")
    ) == 1

    status = _brief_aendern(fall, ERSTER)

    assert status["state"] == "freigabe"
    wege = _wege(fall)
    assert wege.count(("auswertung", "ueberarbeiten", "ueberarbeitung")) == 2
    assert not [w for w in wege if w[1] == "nachbessern"]
    assert "Zwei A." in _abgelegt(fall)[1]


def test_nach_brief_aendern_behebt_der_schreiber_einwaende_genau_einmal(fall):
    nach_hinweis = {**ERSTER_BRIEF, "bezug": "Ich leitete Teams. Ich mag Python."}
    einwaende = [
        _einwand("Zur KI steht nichts da.", "Ich mag Python."),
        _einwand("Ohne Gewicht.", "Ich prüfe gern.", kind="weight"),
        _einwand("Kein Grund genannt."),
    ]
    fall.starte(
        _antwort(),
        schreiber=(
            _brief(ERSTER_BRIEF), _brief(nach_hinweis),
            _ersetzung(
                ("Ich mag Python.", "Ich baue KI mit Python."),
                ("Ich prüfe gern.", ""),
                kept=[{"number": 3, "reason": "Dazu fehlt eine Tatsache."}],
            ),
        ),
        pruefer=(OHNE_BEFUND,) * 3,
        blind_reader=(
            _blind_read(), *(_blind_read(einwaende=einwaende),) * 2,
        ),
    )
    vorher = len(_wege(fall))

    status = _brief_aendern(fall, ERSTER)

    assert status["state"] == "freigabe"
    nachher = _wege(fall)[vorher:]
    assert [w for w in nachher if w[0] == "blind_read"] == [
        ("blind_read", "done", "blind_result"),
    ] * 2
    assert [w for w in nachher if w[0] == "blind_result"] == [
        ("blind_result", "ueberarbeiten", "ueberarbeitung"),
        ("blind_result", "done", "open_findings"),
    ]
    assert not [w for w in nachher if w[1] == "nachbessern"]
    # Die ersatzlose Streichung gilt nicht, die andere Ersetzung schon.
    assert _abgelegt(fall)[1] == _brief_text({
        **nach_hinweis, "bezug": "Ich leitete Teams. Ich baue KI mit Python.",
    })
    oben, _, funde = freigabe_meldung(fall).partition("## Offene Funde")
    assert (
        "Änderung 1:\nAlt:\n    Ich mag Python.\n"
        "Neu:\n    Ich baue KI mit Python.\n"
        "Befund:\n    Einwand 1 eines HR-Lesers: Zur KI steht nichts da."
    ) in oben
    assert "Änderung 2" not in oben
    assert "Sie streicht nach deinem Hinweis einen Satz ersatzlos." in funde
    for text in ("Zur KI steht nichts da.", "Ohne Gewicht.",
                 "Kein Grund genannt. Grund: Dazu fehlt eine Tatsache."):
        assert text in funde
