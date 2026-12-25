"""Fragenliste im Ablauf: Rolle letter_checker, eine Korrektur, Freigabe."""

import json
import tomllib
from types import SimpleNamespace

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
    ABLAUF,
    KORREKTUR_TEXT,
    OHNE_BEFUND,
    VORLAGEN,
    _abgelegt,
    _antwort,
    _brief,
    _letter_check,
    _ohne_bogen,
    _pruefung,
    _unsupported,
)
from blind_hilfen import freigabe_meldung, offene_funde

from bewerbung_ops import letter_gate
from bewerbung_ops.letter_check import read_letter_questions
from bewerbung_ops.letter_check_blocks import letter_questions

LETTER_TEXT = (VORLAGEN / "letter-check.txt").read_text("utf-8")
WIEDERHOLUNG = "Ich mag Python."
ERSATZ = "Ich arbeite mit Python."
ALARM = "same_facts"
NUR_FASSUNG = "Webdienste in Python entwickelt"
FINDING = {f["id"]: f["finding"] for f in read_letter_questions()}[ALARM]
KANTE = ("letter_check_result", "ueberarbeiten", "ueberarbeitung")


def _alarm(zitat=WIEDERHOLUNG):
    """Antwort des Brief-Lesers mit dem Alarm ``same_facts`` und Zitat."""
    return _letter_check(ALARM, zitat=zitat)


def _korrektur():
    return _ersetzung((WIEDERHOLUNG, ERSATZ))


def _anzahl(fall, kante=KANTE):
    return _wege(fall).count(kante)


def _lauf_mit_alarm(fall, **rollen):
    """Ein Alarm führt zur Korrektur; danach gibt es keinen mehr."""
    return fall.starte(
        _antwort(), *rollen.pop("auswahl", ()),
        schreiber=rollen.pop("schreiber", (_brief(ERSTER_BRIEF), _korrektur())),
        pruefer=(OHNE_BEFUND,) * 4,
        letter_checker=rollen.pop("letter_checker", (_alarm(), _letter_check())),
        **rollen,
    )


def test_ohne_alarm_ruft_die_rolle_einmal_und_haelt_in_freigabe(fall):
    status = fall.starte(_antwort())

    assert (status["status"], status["state"]) == (
        "awaiting_input", "freigabe",
    )
    assert len(fall.uebergaben(LETTER_TEXT)) == 1
    wege = _wege(fall)
    assert ("pruefung", "done", "auswertung") in wege
    assert ("auswertung", "ok", "letter_gate") in wege
    assert ("letter_gate", "with_letter", "letter_check") in wege
    assert wege[-5:] == [
        ("letter_check", "done", "letter_check_result"),
        ("letter_check_result", "ok", "blind_read"),
        ("blind_read", "done", "blind_result"),
        ("blind_result", "done", "open_findings"),
        ("open_findings", "done", "freigabe"),
    ]
    assert FINDING not in freigabe_meldung(fall)


def test_alarm_fuehrt_zu_einer_korrektur_mit_befund_und_zitat(fall):
    status = _lauf_mit_alarm(fall)

    assert status["state"] == "freigabe"
    assert _anzahl(fall) == 1
    (korrektur,) = fall.uebergaben(KORREKTUR_TEXT)
    assert f"- {FINDING} Fundstelle im Brief: „{WIEDERHOLUNG}“" in korrektur
    # Der Brief wurde geändert und ging erneut durch die Fragenliste.
    assert ERSATZ in _abgelegt(fall)[1]
    assert WIEDERHOLUNG not in _abgelegt(fall)[1]
    zweite = fall.uebergaben(LETTER_TEXT)[1]
    assert ERSATZ in zweite
    assert FINDING not in offene_funde(fall)
    # Der Befund steht bei der Änderung, die er auslöste.
    assert (
        f"Änderung 1:\nAlt:\n    {WIEDERHOLUNG}\nNeu:\n    {ERSATZ}\n"
        f"Befund:\n    {FINDING}"
    ) in freigabe_meldung(fall)


def test_alarm_nur_aus_der_fassung_fuehrt_einmal_in_die_korrektur(fall):
    alarm = _letter_check()
    for eintrag in alarm["letter_answers"]:
        if eintrag["id"] == ALARM:
            eintrag.update(answer="yes", quote=NUR_FASSUNG)

    status = _lauf_mit_alarm(fall, letter_checker=(alarm, _letter_check()))

    assert status["state"] == "freigabe"
    assert _anzahl(fall) == 1
    (korrektur,) = fall.uebergaben(KORREKTUR_TEXT)
    assert f"Fundstelle im Lebenslauf: „{NUR_FASSUNG}“" in korrektur
    assert "ändere den Brief, nicht den Lebenslauf" in korrektur
    assert FINDING not in offene_funde(fall)


def test_bleibt_der_alarm_haelt_der_lauf_ohne_weitere_korrektur(fall):
    status = _lauf_mit_alarm(
        fall, letter_checker=(_alarm(), _alarm(ERSATZ)),
    )

    assert status["state"] == "freigabe"
    assert _anzahl(fall) == 1
    assert len(fall.uebergaben(LETTER_TEXT)) == 2
    assert ("letter_check_result", "ok", "blind_read") in _wege(fall)
    meldung = freigabe_meldung(fall)
    assert "## Offene Funde" in meldung
    assert f"    {FINDING} Fundstelle im Brief: „{ERSATZ}“" in meldung
    assert f"    Zitat: {ERSATZ}" in meldung


def test_uebergabe_zeigt_jede_frage_mit_id_aber_nicht_den_alarm(fall):
    fall.starte(_antwort())

    (uebergabe,) = fall.uebergaben(LETTER_TEXT)

    for frage in read_letter_questions():
        assert f"- {frage['id']}: {frage['question']}" in uebergabe
        assert frage["finding"] not in uebergabe
    assert "## Fragen zu Brief und Lebenslauf" in uebergabe
    assert "alarm_on" not in uebergabe
    assert "finding" not in uebergabe
    assert "Text." in uebergabe


def test_nach_aendern_ist_wieder_eine_korrektur_moeglich(fall):
    _lauf_mit_alarm(
        fall, auswahl=(_antwort("Zweiter."),),
        schreiber=(_brief(ERSTER_BRIEF), _korrektur()) * 2,
        letter_checker=(_alarm(), _alarm(ERSATZ), _alarm(), _letter_check()),
    )
    assert _anzahl(fall) == 1

    status = _aendere(fall, ERSTER)

    assert status["state"] == "freigabe"
    assert _anzahl(fall) == 2
    assert len(fall.uebergaben(LETTER_TEXT)) == 4
    assert FINDING not in offene_funde(fall)


def test_nach_brief_aendern_korrigiert_der_schreiber_den_alarm_einmal(
    fall,
):
    _lauf_mit_alarm(
        fall, schreiber=(_brief(ERSTER_BRIEF), _korrektur()) * 2,
        letter_checker=(_alarm(), _alarm(ERSATZ)) * 2,
    )
    assert _anzahl(fall) == 1

    status = fall.rufe(
        "resume", "lauf", "--answer",
        json.dumps({"event": "brief_aendern", "hinweis": ERSTER}),
    )

    assert status["state"] == "freigabe"
    assert _anzahl(fall) == 2
    assert len(fall.uebergaben(LETTER_TEXT)) == 4
    oben, _, funde = freigabe_meldung(fall).partition("## Offene Funde")
    assert f"Alt:\n    {WIEDERHOLUNG}\nNeu:\n    {ERSATZ}\n" in oben
    assert f"    {FINDING} Fundstelle im Brief: „{ERSATZ}“" in funde


def test_unbelegte_aussagen_halten_die_fragenliste_nicht_auf(fall):
    status = fall.starte(
        _antwort(), schreiber=(_brief(ERSTER_BRIEF),),
        pruefer=(_pruefung(unsupported=[_unsupported("brief", UNBELEGT)]),),
    )

    assert status["state"] == "freigabe"
    assert len(fall.uebergaben(LETTER_TEXT)) == 1
    assert ("auswertung", "ok", "letter_gate") in _wege(fall)
    assert ("letter_check_result", "ok", "blind_read") in _wege(fall)


def test_erfundenes_zitat_loest_keine_korrektur_aus(fall):
    antwort = _letter_check()
    for eintrag in antwort["letter_answers"]:
        if eintrag["id"] == ALARM:
            eintrag.update(answer="yes", quote="Satz, den der Brief nicht hat.")

    status = fall.starte(_antwort(), letter_checker=(antwort,))

    assert status["state"] == "freigabe"
    assert _anzahl(fall) == 0
    assert len(fall.uebergaben(LETTER_TEXT)) == 1
    assert FINDING not in freigabe_meldung(fall)


def test_ohne_anschreiben_entfaellt_die_fragenliste(fall):
    status = fall.starte(_ohne_bogen())

    assert status["state"] == "freigabe"
    assert fall.uebergaben(LETTER_TEXT) == []
    assert _wege(fall)[-3:] == [
        ("auswertung", "ok", "letter_gate"),
        ("letter_gate", "no_letter", "open_findings"),
        ("open_findings", "done", "freigabe"),
    ]


@pytest.mark.parametrize("zustand", ["pruefung", "freigabe"])
def test_bogen_ist_ohne_anschreiben_eine_freiwillige_eingabe(zustand):
    ablauf = tomllib.loads(ABLAUF.read_text("utf-8"))
    (state,) = (s for s in ablauf["state"] if s["id"] == zustand)

    (operation,) = state["operation"]

    assert operation["input"]["bogen"] == {
        "from": ["auswahl", "previous"], "optional": True,
    }


@pytest.mark.parametrize(
    ("bogen", "ereignis"),
    [(None, "no_letter"), ("de/web", "with_letter")],
)
def test_letter_gate_nach_bogen(bogen, ereignis):
    context = SimpleNamespace(inputs={"bogen": bogen})

    assert letter_gate(context) == {"event": ereignis}


def test_block_letter_questions_nennt_id_und_frage_ohne_alarm():
    zeilen = letter_questions(SimpleNamespace(data={}))

    fragen = read_letter_questions()
    assert len(zeilen) == len(fragen) + 3
    assert all(f["id"] in "\n".join(zeilen) for f in fragen)
    assert not any(f["finding"] in "\n".join(zeilen) for f in fragen)


def test_rollentext_nennt_brief_und_fassung_als_gegenstand_und_beide_zitatquellen():
    text = " ".join(LETTER_TEXT.split())

    assert "Brief" in text
    assert "gebaute Fassung des Lebenslaufs" in text
    assert "wörtlich und unverändert: aus einem einzelnen Platz des Briefs "  \
        "oder aus der gebauten Fassung" in text
