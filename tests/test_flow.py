"""Grundlauf des Ablaufs: Freigabe, Korrektur und Ablage nach Befund."""

import re

import pytest
from ablauf_hilfen import (
    PLATZHALTER,
    PRUEFER_TEXT,
    _abgelegt,
    _antwort,
    _bogen,
    _ereignisse,
    _gefundene_kontaktwerte,
    _text,
)


def test_lauf_haelt_zur_freigabe_mit_abgelegtem_ergebnis(fall):
    antwort = _antwort()

    status = fall.starte(antwort)

    assert (status["status"], status["state"]) == (
        "awaiting_input", "freigabe",
    )
    vorschlag, anschreiben = _abgelegt(fall)
    assert vorschlag == antwort["vorschlag"]
    assert anschreiben == _text(antwort)
    assert "{{kontakt.telefon}}" in PLATZHALTER
    assert re.findall(r"\{\{[^{}]*\}\}", anschreiben) == PLATZHALTER


@pytest.mark.parametrize("ereignis", ["freigeben", "ablehnen"])
def test_antwort_beendet_den_lauf(fall, ereignis):
    antwort = _antwort()
    fall.starte(antwort)

    status = fall.antworte(ereignis)

    assert status["state"] == "finished"
    assert _abgelegt(fall)[0] == antwort["vorschlag"]
    assert _gefundene_kontaktwerte(fall.laufordner, fall.ausgabe) == []


@pytest.mark.parametrize(
    ("schlecht", "befund"),
    [
        (_antwort(beleg="lebenslauf:kenntnisse.0.jahre_java"),
         "lebenslauf:kenntnisse.0.jahre_java fehlt"),
        (_antwort(wert=7), "nicht 7"),
    ],
    ids=["beleg-fehlt", "wert-falsch"],
)
def test_korrektur_geht_mit_befund_zur_auswahl(fall, schlecht, befund):
    gut = _antwort("Zweiter Entwurf.")

    status = fall.starte(schlecht, gut, vorab_nach=1)

    assert status["state"] == "freigabe"
    assert _abgelegt(fall) == (gut["vorschlag"], _text(gut))
    erste, zweite = fall.uebergaben()
    assert befund not in erste
    assert befund in zweite
    # Nur der zweite Entwurf kam zum Prüfer.
    (pruefung,) = fall.uebergaben(PRUEFER_TEXT)
    assert "Zweiter Entwurf." in pruefung
    assert _gefundene_kontaktwerte(fall.laufordner, fall.ausgabe) == []


@pytest.mark.parametrize(
    "schlecht",
    [_antwort(wert=7), _bogen("fehlt")],
    ids=["wert-falsch", "unbekannter-bogen"],
)
def test_bei_korrektur_schreibt_die_ablage_nichts(fall, schlecht):
    # Ohne zweite Antwort hält der mock-Executor im Zustand auswahl.
    status = fall.starte(schlecht)

    assert status["state"] == "auswahl"
    assert not fall.ausgabe.exists()
    assert fall.uebergaben(PRUEFER_TEXT) == []


def _liste_als_wert():
    # Der Wert gleicht dem Eintrag; nur die Listenform ist unzulässig.
    return _antwort(
        beleg="lebenslauf:kenntnisse.0.tags", wert=["PostgreSQL", "SQLite"]
    )


def test_liste_als_wert_wird_nicht_abgelegt(fall):
    status = fall.starte(_liste_als_wert())

    assert status["state"] == "auswahl"
    assert not fall.ausgabe.exists()
    abgelehnt = [
        zeile for zeile in _ereignisse(fall)
        if zeile["event"] == "protocol_error"
    ]
    assert "wert" in abgelehnt[0]["reason"]


def test_listenelement_ist_als_wert_belegbar(fall):
    element = _antwort(
        beleg="lebenslauf:kenntnisse.0.tags.0", wert="PostgreSQL"
    )

    status = fall.starte(_liste_als_wert(), element, vorab_nach=1)

    assert status["state"] == "freigabe"
    assert _abgelegt(fall)[0] == element["vorschlag"]
