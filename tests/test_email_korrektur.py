"""E-Mail in Korrekturrunden."""

import tomllib

import pytest
import yaml
from ablauf_beispiele import (
    ERSTER_BRIEF,
    MIT_EMAIL,
    UNBELEGT,
    ZWEITE_EMAIL,
    ZWEITER_SATZ,
    _aendere,
    _befund,
    _brief_text,
    _email_md,
    _ersetzung,
    _Kontext,
    _stelle_mit_adresse,
    _wege,
)
from ablauf_hilfen import (
    ABLAUF,
    KORREKTUR_TEXT,
    OHNE_BEFUND,
    PRUEFER_TEXT,
    SCHREIBER_TEXT,
    _abgelegt,
    _antwort,
    _brief,
    _ereignisse,
)

DRITTE_EMAIL = {
    **MIT_EMAIL,
    "text": (
        "Guten Tag,\n\nim Anhang finden Sie meine Bewerbung.\n\n"
        "Freundliche Grüße\n{{kontakt.name}}\n{{kontakt.telefon}}"
    ),
}


EMAILBLOCK = "## E-Mail des Briefs: email"

# Kein Einwand des HR-Lesers ist im Spiel.
OHNE_EINWAND = {
    "kept": [], "brief_befunde": [], "reader_findings": [],
    "kept_objections": [], "pre_answers": [], "protected_findings": [],
    "hinweise": [], "earlier_hints": [],
    "checker_findings": [], "letter_changes": [], "after_letter_hint": False,
}

def _email_text(email):
    from bewerbung_ops.email import email_text

    return email_text(email)


def _emailblock(uebergabe):
    """Die E-Mail aus dem Block email einer Übergabe, sonst ``None``."""
    if EMAILBLOCK not in uebergabe:
        return None
    teil = uebergabe.partition(EMAILBLOCK)[2].partition("\n## ")[0]
    return yaml.safe_load(teil)


@pytest.mark.parametrize(
    ("paare", "email_neu"),
    [
        (((UNBELEGT, "Ich arbeite gern im Team."),), ZWEITE_EMAIL),
        (((UNBELEGT, "Ich arbeite gern im Team."),), None),
        ((), ZWEITE_EMAIL),
    ],
    ids=["objekt", "null", "nur-email"],
)
def test_korrekturrunde_zeigt_und_uebernimmt_die_email(fall, paare,
                                                       email_neu):
    _stelle_mit_adresse(fall.ordner)

    status = fall.starte(
        _antwort(),
        schreiber=(
            _brief(ERSTER_BRIEF, email=MIT_EMAIL),
            _ersetzung(*paare, email_neu=email_neu),
        ),
        pruefer=(_befund("brief", "Erster."), OHNE_BEFUND),
    )

    assert status["state"] == "freigabe"
    assert ("anwenden", "done", "brief_ablage") in _wege(fall)
    (brief,) = fall.uebergaben(SCHREIBER_TEXT)
    (korrektur,) = fall.uebergaben(KORREKTUR_TEXT)
    assert EMAILBLOCK not in brief
    assert _emailblock(korrektur) == MIT_EMAIL
    erwartet = MIT_EMAIL if email_neu is None else email_neu
    assert _email_md(fall).read_text("utf-8") == _email_text(erwartet)
    plaetze = dict(ERSTER_BRIEF)
    for alt, neu in paare:
        plaetze["bezug"] = plaetze["bezug"].replace(alt, neu)
    assert _abgelegt(fall)[1] == _brief_text(plaetze)


def test_email_eines_neuen_briefs_gilt_nach_spaeterer_runde_mit_null(gross):
    _stelle_mit_adresse(gross.ordner)
    gross.starte(
        _antwort(), _antwort(),
        schreiber=(
            _brief(ERSTER_BRIEF, email=MIT_EMAIL),
            _ersetzung((UNBELEGT, "Neu."), email_neu=ZWEITE_EMAIL),
            _brief(ERSTER_BRIEF, email=DRITTE_EMAIL),
            _ersetzung((UNBELEGT, "Neu."), email_neu=None),
        ),
        pruefer=(
            _befund("brief", "Erster."), OHNE_BEFUND,
            _befund("brief", "Zweiter."), OHNE_BEFUND,
        ),
    )
    assert _email_md(gross).read_text("utf-8") == _email_text(ZWEITE_EMAIL)

    status = _aendere(gross, "Kürzer.")

    assert status["state"] == "freigabe"
    wege = _wege(gross)
    assert [w[0] for w in wege].count("anwenden") == 2
    assert "nachbesserung" not in [w[0] for w in wege]
    assert _email_md(gross).read_text("utf-8") == _email_text(DRITTE_EMAIL)
    # Nach dem Hinweis zeigt der Brief die E-Mail, die zuletzt galt.
    erster, zweiter = gross.uebergaben(SCHREIBER_TEXT)
    assert _emailblock(erster) is None
    assert _emailblock(zweiter) == ZWEITE_EMAIL
    _, spaetere = gross.uebergaben(KORREKTUR_TEXT)
    assert _emailblock(spaetere) == DRITTE_EMAIL


def test_runde_ohne_ersetzung_und_ohne_email_ist_befund(fall):
    from bewerbung_ops import KEINE_AENDERUNG

    _stelle_mit_adresse(fall.ordner)

    # Ohne dritte Antwort des Schreibers hält der mock-Executor; mit
    # gezählter Runde stünde er in nachbesserung (korrekturrunden 1).
    status = fall.starte(
        _antwort(),
        schreiber=(_brief(ERSTER_BRIEF, email=MIT_EMAIL), _ersetzung()),
        pruefer=(_befund("brief", "Erster."),),
    )

    assert status["state"] == "ueberarbeitung"
    wege = _wege(fall)
    assert ("anwenden", "ueberarbeiten", "ueberarbeitung") in wege
    assert "nachbesserung" not in [w[0] for w in wege]
    assert _abgelegt(fall)[1] == _brief_text(ERSTER_BRIEF)
    assert _email_md(fall).read_text("utf-8") == _email_text(MIT_EMAIL)
    erste, zweite = fall.uebergaben(KORREKTUR_TEXT)
    assert KEINE_AENDERUNG not in erste
    fehler = zweite.partition("## Befunde zu deinen letzten Ersetzungen")[2]
    assert KEINE_AENDERUNG in fehler
    assert _emailblock(zweite) == MIT_EMAIL
    plaetze = zweite.partition("## Plätze des Briefs")[2]
    assert yaml.safe_load(plaetze.partition("\n## ")[0]) == ERSTER_BRIEF
    assert len(fall.uebergaben(PRUEFER_TEXT)) == 1


@pytest.mark.parametrize(
    ("ersetzungen", "email_neu", "plaetze", "email"),
    [
        ([], ZWEITE_EMAIL, ERSTER_BRIEF, ZWEITE_EMAIL),
        ([{"alt": UNBELEGT, "neu": "Neu."}], None,
         {**ERSTER_BRIEF, "bezug": "Neu. Ich mag Python."}, MIT_EMAIL),
        ([{"alt": UNBELEGT, "neu": "Neu."}], ZWEITE_EMAIL,
         {**ERSTER_BRIEF, "bezug": "Neu. Ich mag Python."}, ZWEITE_EMAIL),
    ],
    ids=["nur-email", "nur-ersetzung", "beides"],
)
def test_anwenden_uebernimmt_email_neu_sonst_die_geltende(
    ersetzungen, email_neu, plaetze, email,
):
    from bewerbung_ops import anwenden

    ergebnis = anwenden(_Kontext({
        "plaetze": ERSTER_BRIEF, "runde": 1, "korrekturrunden": 1,
        "email": MIT_EMAIL, "email_neu": email_neu, **OHNE_EINWAND,
        "ersetzungen": ersetzungen,
    }))

    assert len(ergebnis.pop("letter_changes")) == len(ersetzungen)
    assert ergebnis == {
        "event": "done", "plaetze": plaetze, "email": email,
        "ersetzung_befunde": [], "reader_findings": [], "kept_objections": [],
        "protected_findings": [], "checker_findings": [],
        "pre_answers": [], "earlier_hints": [],
    }


@pytest.mark.parametrize(
    ("ersetzungen", "email_neu", "befund"),
    [
        ([], None, "ersetzungen ist leer und email_neu null"),
        ([{"alt": "Fehlt.", "neu": "x"}], ZWEITE_EMAIL, "alt steht 0-mal"),
    ],
    ids=["nichts", "fehler-mit-email"],
)
@pytest.mark.parametrize(
    ("runde", "ereignis"), [(1, "ueberarbeiten"), (2, "nachbessern")],
)
def test_anwenden_mit_befund_laesst_plaetze_und_email(
    ersetzungen, email_neu, befund, runde, ereignis,
):
    from bewerbung_ops import anwenden

    ergebnis = anwenden(_Kontext({
        "plaetze": ERSTER_BRIEF, "runde": runde, "korrekturrunden": 1,
        "email": MIT_EMAIL, "email_neu": email_neu, **OHNE_EINWAND,
        "ersetzungen": ersetzungen,
    }))

    assert ergebnis["event"] == ereignis
    assert (ergebnis["plaetze"], ergebnis["email"]) == (
        ERSTER_BRIEF, MIT_EMAIL,
    )
    (gefunden,) = ergebnis["ersetzung_befunde"]
    assert befund in gefunden


def test_korrekturrunden_verlangen_email_neu_wie_email_oder_null():
    ablauf = tomllib.loads(ABLAUF.read_text("utf-8"))
    zustaende = {z["id"]: z for z in ablauf["state"]}
    email = zustaende["brief"]["answer_schema"]["properties"]["email"]

    for name in ("ueberarbeitung", "nachbesserung"):
        zustand = zustaende[name]
        neu = zustand["answer_schema"]["properties"]["email_neu"]
        assert "email_neu" in zustand["answer_schema"]["required"]
        assert neu["type"] == ["object", "null"]
        assert {k: v for k, v in neu.items() if k != "type"} == {
            k: v for k, v in email.items() if k != "type"
        }
        operation = zustand["operation"][0]
        assert {"use": "email"} in operation["context"]
        assert operation["input"]["email"] == ["brief", "previous"]
    anwenden = ablauf["op"]["anwenden"]
    assert {"email", "email_neu"} <= set(anwenden["input"])
    assert anwenden["output"]["email"] == ["email"]
    text = " ".join(KORREKTUR_TEXT.split())
    assert ("Betrifft ein Befund die E-Mail, gib sie in email_neu ganz neu "
            "an") in text
    assert "Sonst ist email_neu null." in text


ERSETZUNG_NULL = (UNBELEGT, "Ich arbeite gern im Team.")


PRUEFERFOLGE = (_befund("brief", "Erster."), OHNE_BEFUND)


def test_ueberarbeitung_mit_email_neu_null_laesst_ausgeschlossene_email_aus(
        fall):
    status = fall.starte(
        _antwort(),
        schreiber=(_brief(ERSTER_BRIEF), _ersetzung(ERSETZUNG_NULL)),
        pruefer=PRUEFERFOLGE,
    )

    assert status["state"] == "freigabe"
    assert ("anwenden", "done", "brief_ablage") in _wege(fall)
    assert not _email_md(fall).exists()
    assert "Ich arbeite gern im Team." in _abgelegt(fall)[1]


def test_ueberarbeitung_mit_email_neu_null_behaelt_die_email_md(fall):
    _stelle_mit_adresse(fall.ordner)

    status = fall.starte(
        _antwort(),
        schreiber=(
            _brief(ERSTER_BRIEF, email=MIT_EMAIL),
            _ersetzung(ERSETZUNG_NULL),
        ),
        pruefer=PRUEFERFOLGE,
    )

    assert status["state"] == "freigabe"
    assert _email_md(fall).read_text("utf-8") == _email_text(MIT_EMAIL)


def test_ueberarbeitung_mit_neuer_email_legt_sie_ab(fall):
    _stelle_mit_adresse(fall.ordner)

    status = fall.starte(
        _antwort(),
        schreiber=(
            _brief(ERSTER_BRIEF, email=MIT_EMAIL),
            _ersetzung(ERSETZUNG_NULL, email_neu=ZWEITE_EMAIL),
        ),
        pruefer=PRUEFERFOLGE,
    )

    assert status["state"] == "freigabe"
    assert _email_md(fall).read_text("utf-8") == _email_text(ZWEITE_EMAIL)


def test_korrektor_mit_email_neu_null_behaelt_die_email_der_runde_davor(fall):
    _stelle_mit_adresse(fall.ordner)

    status = fall.starte(
        _antwort(),
        schreiber=(
            _brief(ERSTER_BRIEF, email=MIT_EMAIL),
            _ersetzung(ERSETZUNG_NULL, email_neu=ZWEITE_EMAIL),
        ),
        korrektor=(_ersetzung((ZWEITER_SATZ, "Ich prüfe genau.")),),
        pruefer=(
            _befund("brief", "Erster."), _befund("brief", "Zweiter."),
            OHNE_BEFUND,
        ),
    )

    assert status["state"] == "freigabe"
    assert ("nachbesserung", "done", "anwenden") in _wege(fall)
    assert _email_md(fall).read_text("utf-8") == _email_text(ZWEITE_EMAIL)


@pytest.mark.parametrize("rolle", ["schreiber", "korrektor"])
def test_antwort_ohne_email_neu_lehnt_die_antwortpruefung_ab(fall, rolle):
    ohne = _ersetzung(ERSETZUNG_NULL)
    del ohne["email_neu"]
    runden = {
        "schreiber": {
            "schreiber": (_brief(ERSTER_BRIEF), ohne),
            "pruefer": PRUEFERFOLGE,
        },
        "korrektor": {
            "schreiber": (_brief(ERSTER_BRIEF), _ersetzung(ERSETZUNG_NULL)),
            "korrektor": (ohne,),
            "pruefer": (
                _befund("brief", "Erster."), _befund("brief", "Zweiter."),
                OHNE_BEFUND,
            ),
        },
    }[rolle]

    status = fall.starte(_antwort(), **runden)

    assert status["state"] == (
        "ueberarbeitung" if rolle == "schreiber" else "nachbesserung"
    )
    abgelehnt = [
        zeile for zeile in _ereignisse(fall)
        if zeile["event"] == "protocol_error"
    ]
    assert "email_neu" in abgelehnt[0]["reason"]
    # Die abgelehnte Antwort erreicht anwenden nicht.
    assert [w[0] for w in _wege(fall)].count("anwenden") == (
        0 if rolle == "schreiber" else 1
    )
