"""Leser ohne Vorwissen im Ablauf: Rolle blind_reader, Freigabe, Abweisung."""

import json

import pytest
from ablauf_beispiele import (
    ERSTER,
    ERSTER_BRIEF,
    UNBELEGT,
    _aendere,
    _ersetzung,
    _wege,
)
from ablauf_hilfen import (
    OHNE_BEFUND,
    _antwort,
    _brief,
    _letter_check,
    _ohne_bogen,
    _pruefung,
    _unsupported,
)
from blind_hilfen import BLIND_TEXT, _blind_read, freigabe_meldung

from bewerbung_ops.blind_read import read_blind_questions
from bewerbung_ops.letter_check import read_letter_questions

UEBERSCHRIFT = "## Eindruck eines Lesers ohne Vorwissen"
ZITAT = "Ich mag Python."
IM_LEBENSLAUF = "Webdienste in Python entwickelt"
ERSATZ = "Ich arbeite mit Python."
BELEG = "Belegsatz Nordlicht 4711"
HINWEIS = "Hinweis zum Ton 8472"
KOMMENTAR = "Das klingt nach Eigenlob."
NICHT_GEFUNDEN = "Dieser Satz steht nirgends."


def _brief_aendern(fall, hinweis):
    return fall.rufe(
        "resume", "lauf", "--answer",
        json.dumps({"event": "brief_aendern", "hinweis": hinweis}),
    )


def test_leser_wird_einmal_nach_der_fragenliste_gerufen_und_haelt_in_freigabe(
    fall,
):
    antwort = _blind_read(
        zitate={"first_paragraph": [ZITAT]},
        first_paragraph="Eine Person, die Python mag.",
    )

    status = fall.starte(
        _antwort(), schreiber=(_brief(ERSTER_BRIEF),), blind_reader=(antwort,),
    )

    assert (status["status"], status["state"]) == (
        "awaiting_input", "freigabe",
    )
    assert len(fall.uebergaben(BLIND_TEXT)) == 1
    assert _wege(fall)[-5:] == [
        ("letter_check", "done", "letter_check_result"),
        ("letter_check_result", "ok", "blind_read"),
        ("blind_read", "done", "blind_result"),
        ("blind_result", "done", "open_findings"),
        ("open_findings", "done", "freigabe"),
    ]
    meldung = freigabe_meldung(fall)
    assert UEBERSCHRIFT in meldung
    assert "keine Befunde" in meldung
    assert "Eine Person, die Python mag." in meldung
    assert f"Zitat: {ZITAT}" in meldung
    assert "Zitat nicht gefunden" not in meldung


def test_eindruck_steht_nach_den_uebrigen_alarmen_vor_dem_lebenslauf(fall):
    alarm = _letter_check("same_facts", zitat=ZITAT)
    status = fall.starte(
        _antwort(), schreiber=(_brief(ERSTER_BRIEF), _ersetzung((ZITAT, ERSATZ))),
        pruefer=(OHNE_BEFUND,) * 2,
        letter_checker=(alarm, _letter_check("same_facts", zitat=ERSATZ)),
    )

    meldung = freigabe_meldung(fall)

    assert status["state"] == "freigabe"
    assert (
        meldung.index("## Offene Funde")
        < meldung.index(UEBERSCHRIFT)
        < meldung.index("Den Lebenslauf als Markdown zeigt")
    )


def test_uebergabe_zeigt_stelle_brief_fassung_und_die_offenen_fragen(fall):
    fall.starte(_antwort(), schreiber=(_brief(ERSTER_BRIEF),))

    (uebergabe,) = fall.uebergaben(BLIND_TEXT)

    assert "Softwareentwicklung (w/m/d) bei der Beispielwerk GmbH" in uebergabe
    assert ZITAT in uebergabe.partition("## Anschreiben")[2]
    assert "{{kontakt.name}}" in uebergabe
    assert "## Lebenslauf (gebaute Fassung)" in uebergabe
    assert "Webdienste in Python entwickelt" in uebergabe
    for frage in read_blind_questions():
        assert f"- {frage['id']}: {frage['question']}" in uebergabe


def test_rollentext_nennt_keine_beispiele_fuer_fehler():
    text = BLIND_TEXT.lower()

    for wort in ("beleg", "fehler", "floskel", "übertrieb", "wiederhol"):
        assert wort not in text, wort


def test_uebergabe_zeigt_nichts_von_belegen_bestaetigtem_hinweisen_und_alarmen(
    gross,
):
    gross.starte(
        _antwort(BELEG),
        schreiber=(
            _brief(ERSTER_BRIEF), _ersetzung((ZITAT, ERSATZ)),
            _brief(text="Zweiter Brief."),
        ),
        pruefer=(
            OHNE_BEFUND,
            _pruefung(unsupported=[_unsupported("brief", UNBELEGT)]),
            OHNE_BEFUND,
        ),
        letter_checker=(
            _letter_check("same_facts", zitat=ZITAT),
            _letter_check("same_facts", zitat=ERSATZ), _letter_check(),
        ),
    )
    gross.rufe("resume", "lauf", "--answer", json.dumps(
        {"event": "brief_aendern", "hinweis": HINWEIS, "confirmed": [1]}
    ))

    ersterer, zweiter = gross.uebergaben(BLIND_TEXT)

    verboten = [
        BELEG, "lebenslauf:kenntnisse.0.wert", "## Belege",
        "## Vom Menschen bestätigte Angaben", "## Hinweis des Menschen",
        HINWEIS, "## Fragen zu Brief und Lebenslauf", "## Offene Funde",
        "Fundstelle",
        "## Befunde", "## Fragen an den Menschen",
        *(f["question"] for f in read_letter_questions()),
        *(f["finding"] for f in read_letter_questions()),
    ]
    for uebergabe in (ersterer, zweiter):
        assert uebergabe.startswith(BLIND_TEXT.rstrip())
        for text in verboten:
            assert text not in uebergabe, text
        # Der Brief des Lesers ist der zusammengesetzte.
        assert "## Anschreiben" in uebergabe
    assert ERSATZ in ersterer
    assert "Zweiter Brief." in zweiter


def test_kritischer_eindruck_loest_keine_korrektur_und_keine_runde_aus(fall):
    kritisch = _blind_read(
        invite="Nein, der Brief ist leer.", stumbles="Alles klingt seltsam.",
        zitate={"invite": [ZITAT], "stumbles": [IM_LEBENSLAUF]},
    )

    status = fall.starte(
        _antwort(), schreiber=(_brief(ERSTER_BRIEF),), blind_reader=(kritisch,),
    )

    assert status["state"] == "freigabe"
    # Auswahl, Vorabfragen, Schreiber, Prüfer, Brief-Leser, Leser: keine
    # Korrekturrunde.
    assert status["usage"]["calls"] == 6
    zustaende = {z for kante in _wege(fall) for z in (kante[0], kante[2])}
    assert not zustaende & {"ueberarbeitung", "nachbesserung"}
    assert "Nein, der Brief ist leer." in freigabe_meldung(fall)


def test_nach_brief_aendern_zeigt_die_freigabe_nur_die_neuen_eindruecke(gross):
    gross.starte(
        _antwort(),
        schreiber=(_brief(text="Erster Brief."), _brief(text="Zweiter.")),
        pruefer=(OHNE_BEFUND,) * 2,
        blind_reader=(
            _blind_read(invite="ALTER EINDRUCK"),
            _blind_read(invite="NEUER EINDRUCK"),
        ),
    )
    assert "ALTER EINDRUCK" in freigabe_meldung(gross)

    status = _brief_aendern(gross, ERSTER)

    assert status["state"] == "freigabe"
    meldung = freigabe_meldung(gross)
    assert "NEUER EINDRUCK" in meldung
    assert "ALTER EINDRUCK" not in meldung
    alt, neu = gross.uebergaben(BLIND_TEXT)
    # Eine frische Sitzung: Die zweite Übergabe kennt den alten Eindruck nicht.
    assert "ALTER EINDRUCK" not in neu
    assert "Zweiter." in neu
    assert "Erster Brief." in alt


def test_aendern_zu_einer_auswahl_ohne_anschreiben_zeigt_keine_eindruecke(
    gross,
):
    gross.starte(
        _antwort(), _ohne_bogen(), schreiber=(_brief(text="Brief."),),
        pruefer=(OHNE_BEFUND,) * 2,
        blind_reader=(_blind_read(invite="ALTER EINDRUCK"),),
    )
    assert "ALTER EINDRUCK" in freigabe_meldung(gross)

    status = _aendere(gross, ERSTER)

    assert status["state"] == "freigabe"
    assert UEBERSCHRIFT not in freigabe_meldung(gross)
    assert len(gross.uebergaben(BLIND_TEXT)) == 1


def test_ohne_anschreiben_wird_der_leser_nicht_gerufen(fall):
    status = fall.starte(_ohne_bogen())

    assert status["state"] == "freigabe"
    assert not fall.uebergaben(BLIND_TEXT)
    assert "blind_read" not in {z for kante in _wege(fall) for z in kante}
    assert UEBERSCHRIFT not in freigabe_meldung(fall)


def _ohne(frage):
    antwort = _blind_read()
    antwort["blind_answers"] = [
        a for a in antwort["blind_answers"] if a["id"] != frage
    ]
    return antwort, f"Frage {frage}: 0-mal beantwortet statt genau einmal."


def _doppelt(frage):
    antwort = _blind_read()
    antwort["blind_answers"].append(
        {"id": frage, "text": "Nochmal.", "quotes": []}
    )
    return antwort, f"Frage {frage}: 2-mal beantwortet statt genau einmal."


def _unbekannt():
    antwort = _blind_read()
    antwort["blind_answers"].append(
        {"id": "gibt_es_nicht", "text": "Hm.", "quotes": []}
    )
    return antwort, "blind_answers.4.id: unbekannte id"


@pytest.mark.parametrize(
    "fehlerhaft",
    [_ohne("invite"), _doppelt("stumbles"), _unbekannt()],
    ids=["fehlt", "doppelt", "unbekannt"],
)
def test_fehlerhafte_antwort_wird_mit_meldung_abgewiesen(fall, fehlerhaft):
    antwort, meldung = fehlerhaft

    status = fall.starte(
        _antwort(), schreiber=(_brief(ERSTER_BRIEF),),
        blind_reader=(antwort, _blind_read(invite="GÜLTIG")),
    )

    assert status["state"] == "freigabe"
    assert ("blind_result", "rejected", "blind_read") in _wege(fall)
    erste, zweite = fall.uebergaben(BLIND_TEXT)
    assert "## Meldung zur letzten Antwort" not in erste
    assert f"- {meldung}" in zweite.partition("## Meldung zur letzten Antwort")[2]
    freigabe = freigabe_meldung(fall)
    assert "GÜLTIG" in freigabe
    assert "Nochmal." not in freigabe


def test_zitat_ohne_fundstelle_erscheint_als_nicht_gefunden_und_haelt_nicht_an(
    fall,
):
    antwort = _blind_read(
        zitate={"invite": [NICHT_GEFUNDEN, ZITAT]},
    )

    status = fall.starte(
        _antwort(), schreiber=(_brief(ERSTER_BRIEF),), blind_reader=(antwort,),
    )

    assert status["state"] == "freigabe"
    assert len(fall.uebergaben(BLIND_TEXT)) == 1
    meldung = freigabe_meldung(fall)
    assert f"Zitat: {NICHT_GEFUNDEN}\n    (Zitat nicht gefunden)" in meldung
    assert f"Zitat: {ZITAT}\n" in meldung
    assert meldung.count("Zitat nicht gefunden") == 1


def _ungueltig():
    return _ohne("invite")[0]


def test_zweite_abgewiesene_antwort_geht_ohne_eindruecke_mit_meldung_zur_freigabe(
    fall,
):
    status = fall.starte(
        _antwort(), schreiber=(_brief(ERSTER_BRIEF),),
        blind_reader=(_ungueltig(), _ungueltig()),
    )

    assert status["state"] == "freigabe"
    assert len(fall.uebergaben(BLIND_TEXT)) == 2
    wege = _wege(fall)
    assert ("blind_result", "rejected", "blind_read") in wege
    assert ("blind_result", "gave_up", "open_findings") in wege
    zustaende = {z for kante in wege for z in (kante[0], kante[2])}
    assert not zustaende & {"ueberarbeitung", "nachbesserung"}
    meldung = freigabe_meldung(fall)
    assert f"{UEBERSCHRIFT}: keine Eindrücke" in meldung
    assert "- Frage invite: 0-mal beantwortet statt genau einmal." in meldung
    assert "Zitat:" not in meldung


def test_nach_brief_aendern_zaehlt_die_neufrage_neu(gross):
    gross.starte(
        _antwort(),
        schreiber=(_brief(text="Erster Brief."), _brief(text="Zweiter.")),
        pruefer=(OHNE_BEFUND,) * 2,
        blind_reader=(
            _ungueltig(), _ungueltig(),
            _ungueltig(), _blind_read(invite="NEUER EINDRUCK"),
        ),
    )
    assert f"{UEBERSCHRIFT}: keine Eindrücke" in freigabe_meldung(gross)

    status = _brief_aendern(gross, ERSTER)

    assert status["state"] == "freigabe"
    assert len(gross.uebergaben(BLIND_TEXT)) == 4
    meldung = freigabe_meldung(gross)
    assert "NEUER EINDRUCK" in meldung
    assert "keine Eindrücke" not in meldung
    assert "Frage invite" not in meldung


def test_zitat_aus_leerraum_erscheint_als_nicht_gefunden(fall):
    antwort = _blind_read(zitate={"invite": [" \t "]})

    status = fall.starte(
        _antwort(), schreiber=(_brief(ERSTER_BRIEF),), blind_reader=(antwort,),
    )

    assert status["state"] == "freigabe"
    assert "(Zitat nicht gefunden)" in freigabe_meldung(fall)
