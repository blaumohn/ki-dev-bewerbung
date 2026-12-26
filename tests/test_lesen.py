"""Einlesen der Eingaben und Übergabe an die Auswahl."""

import json
import re

import pytest
from ablauf_hilfen import (
    BEISPIELE,
    BOGEN,
    EINGABEDATEIEN,
    ROLLENTEXT,
    VORLAGEN,
    _antwort,
    _fassung,
)
from eingabe_hilfen import SPRACHEN


@pytest.mark.parametrize("name", EINGABEDATEIEN)
def test_fehlende_eingabe_haelt_vor_dem_ersten_aufruf(fall, name):
    (fall.ordner / name).unlink()

    status = fall.starte(_antwort())

    assert (status["status"], status["state"]) == ("stopped", "einlesen")
    assert name in json.dumps(status)
    assert fall.uebergaben() == []


def test_ungueltiges_yaml_haelt_mit_dateinamen(fall):
    (fall.ordner / "lebenslauf.yaml").write_text("a: [offen", "utf-8")

    status = fall.starte(_antwort())

    assert status["status"] == "stopped"
    assert "lebenslauf.yaml" in json.dumps(status)


def test_nicht_darstellbarer_wert_haelt_mit_dateinamen(fall):
    (fall.ordner / "lebenslauf.yaml").write_text("a: .nan", "utf-8")

    status = fall.starte(_antwort())

    assert status["status"] == "stopped"
    assert "lebenslauf.yaml" in json.dumps(status)


def test_mehrdeutiger_verweis_haelt_beim_einlesen(fall):
    daten = fall.ordner / "lebenslauf.yaml"
    # Das Beispiel aus docs/daten.md.
    daten.write_text("{a: {b: [x]}, a.b: [y]}", "utf-8")

    status = fall.starte(_antwort())

    assert (status["status"], status["state"]) == ("stopped", "einlesen")
    assert "lebenslauf.yaml" in json.dumps(status)
    assert "lebenslauf:a.b " in json.dumps(status)
    assert fall.uebergaben() == []


@pytest.mark.parametrize("art", ["projekt", "aussage"])
def test_fassung_mit_namen_einer_objektart_haelt_vor_der_ersten_ki(
    mehrere, art,
):
    ordner = mehrere.ordner / "lebenslauf"
    (ordner / "web.yaml").rename(ordner / f"{art}.yaml")

    status = mehrere.starte(_antwort())

    assert (status["status"], status["state"]) == ("stopped", "einlesen")
    assert status["usage"]["calls"] == 0
    meldung = json.dumps(status, ensure_ascii=False)
    assert f"lebenslauf/{art}.yaml: Eine Fassung darf nicht {art} heißen" in (
        meldung
    )


def test_datum_im_lebenslauf_ist_als_text_belegbar(fall):
    daten = fall.ordner / "lebenslauf.yaml"
    daten.write_text("abschluss: 2020-03-01\n", "utf-8")

    status = fall.starte(
        _antwort(beleg="lebenslauf:abschluss", wert="2020-03-01", frei={})
    )

    assert status["state"] == "freigabe"
    assert _fassung(fall) == {"abschluss": "2020-03-01"}


def test_uebergabe_enthaelt_nur_rollentext_und_falldaten(fall):
    fall.starte(_antwort(wert=7), _antwort(), vorab_nach=1)

    erste, zweite = fall.uebergaben()

    stelle = (BEISPIELE / "fall" / "stelle.md").read_text("utf-8")
    rest = erste.removeprefix(ROLLENTEXT.rstrip())
    # Die Sprache gibt der Fall nicht vor: Die Auswahl wählt eine der
    # Sprachen aus eingabe/sprachen.json.
    lebenslauf = (BEISPIELE / "fall" / "lebenslauf.yaml").read_text("utf-8")
    leitlinien = (VORLAGEN / "leitlinien-auswaehler.txt").read_text("utf-8")
    assert rest.strip() == (
        f"## Leitlinien\n\n{leitlinien.strip()}\n\n"
        f"## Stelle\n\n{stelle.strip()}\n\n\n## Sprache der Bewerbung\n\n"
        "Nicht vorgegeben: Nenne in sprache die, in der die Stelle die "
        f"Bewerbung erwartet. Möglich: {', '.join(SPRACHEN)}\n\n"
        "## Lebenslauf-Fassungen\n\n"
        f"- lebenslauf.yaml (Vorsatz: lebenslauf, {len(lebenslauf)} Zeichen)"
        "\n\n## Anschreiben-Bögen\n\n"
        f"- anschreiben.md (Name: anschreiben, {len(BOGEN)} Zeichen)"
    )
    befunde = zweite.removeprefix(erste.rstrip()).strip()
    assert re.fullmatch(
        r"## Befunde zur letzten Auswahl\n\n- [^\n]+", befunde
    )
