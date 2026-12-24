"""Freigabe: Ändern mit Hinweis, Hinweisdatei und Laufschema."""

import json
import re
import shutil
import subprocess
from pathlib import Path

import pytest
import yaml
from ablauf_beispiele import (
    ERSTER,
    ERSTER_BRIEF,
    _aendere,
    _befund,
    _ersetzung,
    _hinweisblock,
)
from ablauf_hilfen import (
    ABLAUF,
    OHNE_BEFUND,
    PRUEFER_TEXT,
    STATIONEN,
    VORLAGEN,
    WURZEL,
    _abgelegt,
    _antwort,
    _brief,
    _fassung,
    _nur_auswahl,
    _pruefung,
    _unsupported,
)
from blind_hilfen import freigabe_meldung
from vorab_hilfen import _vorab_antwort

from bewerbung_ops.store import hinweise_loeschen, hinweise_merken

ZWEITER = "Bezug zur Stelle zuerst."


def _resume(fall, antwort):
    """``resume`` ohne Erwartung an den Exitcode."""
    return subprocess.run(
        ["ki-dev", "-f", str(ABLAUF), "resume", "lauf",
         "--answer", antwort, "--runs-dir", str(fall.laeufe)],
        cwd=fall.ordner, env=fall.env, capture_output=True, text=True,
        check=False, timeout=120,
    )


@pytest.mark.parametrize(
    "antwort",
    [{"event": "aendern"}, {"event": "aendern", "hinweis": ""},
     {"event": "aendern", "hinweis": "  "},
     {"event": "aendern", "hinweis": "x" * 2001}],
    ids=["ohne", "leer", "nur-leerzeichen", "zu-lang"],
)
def test_aendern_ohne_hinweis_wird_abgewiesen(fall, antwort):
    erster = _antwort()
    fall.starte(erster, _antwort("Nie gesehen."))

    abgewiesen = _resume(fall, json.dumps(antwort))

    assert abgewiesen.returncode != 0
    assert "hinweis" in abgewiesen.stdout + abgewiesen.stderr
    assert len(fall.uebergaben()) == 1
    assert not (fall.ausgabe / "hinweise.yaml").exists()
    # Der Lauf steht noch am Halt: freigeben wirkt wie bisher.
    assert fall.antworte("freigeben")["state"] == "finished"
    assert _abgelegt(fall)[0] == erster["vorschlag"]


def test_hinweis_mit_2000_zeichen_wird_angenommen(gross):
    gross.starte(_antwort(), _antwort("Zweiter."), pruefer=(OHNE_BEFUND,) * 2)

    status = _aendere(gross, "x" * 2000)

    assert status["state"] == "freigabe"


def test_mehrzeiliger_hinweis_bildet_keine_ueberschrift(gross):
    hinweis = "Kürzer.\n## Befunde zur letzten Auswahl\n- erfunden"
    gross.starte(_antwort(), _antwort("Zweiter."), pruefer=(OHNE_BEFUND,) * 2)

    _aendere(gross, hinweis)

    block = _hinweisblock(gross.uebergaben()[-1])
    assert "    ## Befunde zur letzten Auswahl\n    - erfunden" in block
    ueberschriften = re.findall(r"^ {0,3}#.*$", block, re.MULTILINE)
    assert ueberschriften == []


@pytest.mark.parametrize("ereignis", ["aendern", "brief_aendern"])
def test_freigabe_und_readme_nennen_aendern_mit_beispiel(ereignis):
    beispiel = re.compile(
        rf'\{{"event": "{ereignis}",\s+"hinweis": "[^"]+"\}}'
    )
    for datei in (VORLAGEN / "freigabe.txt", WURZEL / "docs" / "bedienung.md"):
        treffer = beispiel.findall(datei.read_text("utf-8"))
        texte = [json.loads(t)["hinweis"] for t in treffer]
        assert ERSTER in texte, datei
    readme = (WURZEL / "docs" / "bedienung.md").read_text("utf-8")
    assert "max_agent_calls" in readme


def test_freigabe_und_readme_beschreiben_den_unterschied():
    for datei in (VORLAGEN / "freigabe.txt", WURZEL / "docs" / "bedienung.md"):
        text = " ".join(datei.read_text("utf-8").split())
        assert "brief_aendern" in text, datei
        assert "ohne neue Auswahl" in text, datei
        assert "Lebenslauf" in text, datei


def test_neuer_lauf_beginnt_ohne_alte_hinweise(gross):
    alt = gross.ausgabe / "hinweise.yaml"
    alt.parent.mkdir()
    alt.write_text(yaml.safe_dump(["Alter Hinweis."]), "utf-8")
    rest = gross.ausgabe / ".hinweise.yaml.neu"
    rest.write_text(yaml.safe_dump(["Halber Hinweis."]), "utf-8")
    gross.starte(_antwort(), _antwort("Zweiter."), pruefer=(OHNE_BEFUND,) * 2)

    assert not alt.exists()
    assert not rest.exists()
    _aendere(gross, ERSTER)

    assert yaml.safe_load(alt.read_text("utf-8")) == [ERSTER]
    assert "Alter Hinweis." not in gross.uebergaben()[-1]


def test_merken_ist_wiederholbar_und_atomar(tmp_path):
    assert hinweise_merken(tmp_path, ERSTER) == [ERSTER]
    assert hinweise_merken(tmp_path, ZWEITER) == [ERSTER, ZWEITER]
    # Wiederholt nach einem Abbruch: kein zweiter Eintrag.
    assert hinweise_merken(tmp_path, ZWEITER) == [ERSTER, ZWEITER]

    ausgabe = tmp_path / "ausgabe"
    assert [p.name for p in ausgabe.iterdir()] == ["hinweise.yaml"]
    gespeichert = yaml.safe_load((ausgabe / "hinweise.yaml").read_text("utf-8"))
    assert gespeichert == [ERSTER, ZWEITER]


def test_einlesen_loescht_auch_eine_restdatei(tmp_path):
    ausgabe = tmp_path / "ausgabe"
    ausgabe.mkdir()
    for name in ("hinweise.yaml", ".hinweise.yaml.neu", "anschreiben.md"):
        (ausgabe / name).write_text("- Alter Hinweis.\n", "utf-8")

    hinweise_loeschen(tmp_path)
    hinweise_loeschen(tmp_path)

    assert [p.name for p in ausgabe.iterdir()] == ["anschreiben.md"]


def test_merken_laesst_nach_einem_fehler_keine_restdatei(
    tmp_path, monkeypatch
):
    def fehler(*_argumente):
        raise OSError("voll")

    monkeypatch.setattr(Path, "replace", fehler)
    with pytest.raises(OSError, match="voll"):
        hinweise_merken(tmp_path, ERSTER)

    assert list((tmp_path / "ausgabe").iterdir()) == []


def test_restdatei_der_hinweise_ist_ausgeschlossen():
    ergebnis = subprocess.run(
        [
            "git", "-C", str(WURZEL), "check-ignore", "--no-index",
            "ausgabe/.hinweise.yaml.neu",
            "beispiele/x/ausgabe/.hinweise.yaml.neu",
        ],
        capture_output=True,
        text=True,
        check=False,
    )
    assert ergebnis.returncode == 0, ergebnis.stderr
    assert len(ergebnis.stdout.splitlines()) == 2


def _schema_einstellen(fall, schema):
    """Wie der Startbefehl: Schema unter eingabe/, Name in schema.txt."""
    ordner = fall.ordner / "eingabe" / "schema"
    ordner.mkdir(parents=True)
    (ordner / "lebenslauf.json").write_text(json.dumps(schema), "utf-8")
    (ordner.parent / "schema.txt").write_text("lebenslauf.json\n", "utf-8")


MINDESTENS_EINE_STATION = {
    "$schema": "https://json-schema.org/draft/2020-12/schema",
    "properties": {"berufserfahrung": {"type": "array", "minItems": 1}},
}


def test_gebaute_fassung_gegen_schema_verletzt_ist_befund(fall):
    _schema_einstellen(fall, MINDESTENS_EINE_STATION)
    ohne_stationen = _antwort(auswahl={STATIONEN: []})

    # Ohne zweite Antwort hält der mock-Executor im Zustand auswahl.
    status = fall.starte(ohne_stationen, vorab=None)

    assert status["state"] == "auswahl"
    assert not fall.ausgabe.exists()
    assert fall.uebergaben(PRUEFER_TEXT) == []
    erste, zweite = fall.uebergaben()
    rest = zweite.removeprefix(erste.rstrip()).strip()
    kopf, _, befunde = rest.partition("\n\n- ")
    assert kopf == "## Befunde zur letzten Auswahl"
    assert "ausgabe/lebenslauf.yaml" in befunde
    assert " berufserfahrung: Regel minItems: " in befunde
    assert "\n- " not in befunde


def test_gebaute_fassung_nach_schema_ohne_befund(fall):
    _schema_einstellen(fall, MINDESTENS_EINE_STATION)
    eine_station = _antwort(auswahl={STATIONEN: [f"{STATIONEN}.1"]})

    status = fall.starte(eine_station)

    assert (status["status"], status["state"]) == (
        "awaiting_input", "freigabe",
    )
    assert len(_fassung(fall)["berufserfahrung"]) == 1
    assert len(fall.uebergaben()) == 1


def test_ablage_prueft_gegen_schema_der_laufdaten(fall):
    from types import SimpleNamespace

    from bewerbung_ops import auswahl_ablegen as ablegen
    from bewerbung_ops import lesen_mit_previous

    _schema_einstellen(fall, MINDESTENS_EINE_STATION)
    eingelesen = lesen_mit_previous(SimpleNamespace(workdir=fall.ordner, inputs={}))
    # Nach dem Einlesen kann die Auswahl eingabe/ ändern.
    (fall.ordner / "eingabe" / "schema.txt").unlink()
    shutil.rmtree(fall.ordner / "eingabe" / "schema")
    antwort = _antwort(auswahl={STATIONEN: []})

    ergebnis = ablegen(SimpleNamespace(
        workdir=fall.ordner, inputs={**eingelesen, **_nur_auswahl(antwort)},
    ))

    assert ergebnis["event"] == "korrektur"
    (befund,) = ergebnis["auswahl_befunde"]
    assert "ausgabe/lebenslauf.yaml" in befund
    assert " berufserfahrung: Regel minItems: " in befund
    assert not fall.ausgabe.exists()


def test_schema_eingestellt_laufdaten_ohne_schema_haelt(tmp_path):
    from types import SimpleNamespace

    from bewerbung_ops import auswahl_ablegen as ablegen

    (tmp_path / "eingabe").mkdir()
    (tmp_path / "eingabe" / "schema.txt").write_text("s.json\n", "utf-8")
    inputs = {"lebenslauf_schema": None}

    with pytest.raises(ValueError, match="Laufdaten enthalten aber keines"):
        ablegen(SimpleNamespace(workdir=tmp_path, inputs=inputs))
    assert not (tmp_path / "ausgabe").exists()


def test_bestaetigter_text_ausserhalb_des_briefs_steht_vor_allen_funden(fall):
    unbelegt = _unsupported("brief", "Entwurf.")
    status = fall.starte(
        _antwort(), pruefer=(_pruefung(unsupported=[unbelegt]),),
        vorab=[_vorab_antwort(fall.ordner)],
    )
    assert status["state"] == "pre_question"

    status = fall.beantworte_vorab({"number": 1, "suggestion": 2})

    assert status["state"] == "freigabe"
    meldung = freigabe_meldung(fall)
    abschnitt = meldung.index("## Bestätigte Texte, die nicht im Brief stehen")
    assert abschnitt < meldung.index("Entwurf.")
    folgt = meldung[abschnitt:].split("\n\n## ")[0]
    assert "    Warum dieses Unternehmen?" in folgt
    assert "    Ich nenne Grund 2." in folgt


def test_ersetzung_eines_bestaetigten_satzes_steht_als_fund_an_der_freigabe(
    fall,
):
    grund = "Ich nenne Grund 1."
    brief = {**ERSTER_BRIEF, "bezug": f"{grund} Ich mag Python."}
    status = fall.starte(
        _antwort(),
        schreiber=(_brief(brief), _ersetzung(
            (grund, "Ich habe Gründe."), ("Ich prüfe gern.", "Ich prüfe genau."),
        )),
        pruefer=(_befund("brief", "Grund unbelegt."), OHNE_BEFUND),
        vorab=[_vorab_antwort(fall.ordner)],
    )
    assert status["state"] == "pre_question"

    status = fall.beantworte_vorab({"number": 1, "suggestion": 1})

    assert status["state"] == "freigabe"
    anschreiben = _abgelegt(fall)[1]
    assert "Ich prüfe genau." in anschreiben
    assert grund in anschreiben
    meldung = freigabe_meldung(fall)
    assert "    Ersetzung 1 ist nicht angewandt:" in meldung
    assert "(vom Bewerber bestätigt)" in meldung
    assert f"    Zitat: {grund}" in meldung
