"""Prüfung zu einem Einwand: Angaben des Auswählers, Urteile, Rückgabe."""

import pytest
from jsonschema import Draft202012Validator
from wording_hilfen import (
    ABSICHT,
    ANFORDERUNG,
    BEDENKEN,
    BEHEBUNGEN,
    BEMAENGELT,
    EINWAND_TEXT,
    FASSUNG,
    FEHLT,
    GUT,
    LESER_TEXT,
    _context,
    _einwandpruefung,
    _entwurf,
    _mit_einwand,
    _wording,
    _zum_einwand,
    _zustand,
)

from bewerbung_ops.concerns import check_concerns, concerns_to_check
from bewerbung_ops.pre_question_blocks import wording_proposals
from bewerbung_ops.wordings import check_wordings


def _ohne(wording, feld):
    """``wording`` ohne ``criticized`` oder ohne ``remedy`` der Fassung 2."""
    erste, zweite = wording["versions"]
    if feld == "remedy":
        zweite = {k: v for k, v in zweite.items() if k != feld}
    return {
        **{k: v for k, v in wording.items() if k != feld},
        "versions": [erste, zweite],
    }


def _geprueft(wording, entwurf, rejections=0):
    return check_wordings(_context(
        wordings=[wording], pre_drafts=[entwurf], stelle=(
            "Mehrjährige Erfahrung mit Python\n"
            "Automatische Tests und die Auslieferung pflegen"
        ), wording_rejections=rejections,
    ))


@pytest.mark.parametrize(("feld", "meldung"), [
    ("criticized", "Frage 1: criticized fehlt"),
    ("remedy", "Frage 1, Fassung 2: remedy fehlt"),
])
def test_missing_understanding_is_asked_once_more_then_an_error(feld, meldung):
    wording = _ohne(_zum_einwand(_wording(1)), feld)
    entwurf = _entwurf(concern=BEDENKEN)

    ergebnis = _geprueft(wording, entwurf)

    assert ergebnis["event"] == "rejected"
    (befund,) = ergebnis["wording_findings"]
    assert befund.startswith(meldung)
    with pytest.raises(ValueError, match=meldung):
        _geprueft(wording, entwurf, rejections=1)


def test_understanding_without_a_concern_is_rejected():
    ergebnis = _geprueft(_zum_einwand(_wording(1)), _entwurf(own=True))

    assert ergebnis["event"] == "rejected"
    assert [b.partition(" gehört")[0] for b in ergebnis["wording_findings"]] == [
        "Frage 1: criticized", "Frage 1, Fassung 1: remedy",
        "Frage 1, Fassung 2: remedy",
    ]


@pytest.mark.parametrize(("entwurf", "wording", "ereignis"), [
    (_entwurf(concern=BEDENKEN), _zum_einwand(_wording(1)), "with_concern"),
    (_entwurf(own=True), _wording(1), "done"),
], ids=["einwand", "eigener-text"])
def test_only_a_concern_leads_to_the_check(entwurf, wording, ereignis):
    ergebnis = _geprueft(wording, entwurf)

    assert ergebnis["event"] == ereignis
    assert ergebnis["concern_hits"] == []
    assert ergebnis["concern_check_findings"] == []
    assert ergebnis["concern_check_rejections"] == 0


def _pruefkontext(pruefung, **zaehler):
    fassungen = _geprueft(
        _zum_einwand(_wording(1)), _entwurf(concern=BEDENKEN)
    )["pre_wordings"]
    return _context(**{
        "concern_checks": pruefung["concern_checks"],
        "pre_drafts": [_entwurf(concern=BEDENKEN)], "pre_wordings": fassungen,
        "wording_rejections": 1, "concern_returns": 0,
        "concern_check_rejections": 0, **zaehler,
    })


UNBRAUCHBAR = {
    "fehlt": (
        _einwandpruefung(kennungen=("1a",)),
        "Kennung 1b: 0-mal beurteilt statt genau einmal.",
    ),
    "doppelt": (
        _einwandpruefung(kennungen=("1a", "1b", "1b")),
        "Kennung 1b: 2-mal beurteilt statt genau einmal.",
    ),
    "unbekannt": (
        _einwandpruefung(kennungen=("1a", "1b", "2a")),
        "concern_checks.2.id: unbekannte Kennung.",
    ),
    # Das Zitat steht nur in der anderen Fassung.
    "zitat": (
        _einwandpruefung(("1a", "keeps_fault", "auch nachts", "Grund.")),
        "concern_checks.0.quote: steht nicht wörtlich in 1a.",
    ),
    "zitat-leer": (
        _einwandpruefung(("1b", "repeats_concern", " ", "Grund.")),
        "concern_checks.1.quote: steht nicht wörtlich in 1b.",
    ),
}


@pytest.mark.parametrize("fehler", UNBRAUCHBAR)
def test_unusable_check_is_asked_once_more_then_an_error(fehler):
    pruefung, meldung = UNBRAUCHBAR[fehler]

    ergebnis = check_concerns(_pruefkontext(pruefung))

    assert ergebnis["event"] == "recheck"
    assert ergebnis["concern_check_findings"] == [meldung]
    assert ergebnis["concern_check_rejections"] == 1
    # Eine unbrauchbare Prüfung verbraucht keine Rückgabe.
    assert ergebnis["concern_returns"] == 0
    assert ergebnis["wording_rejections"] == 1
    with pytest.raises(ValueError, match="zweimal unbrauchbar"):
        check_concerns(_pruefkontext(pruefung, concern_check_rejections=1))


def test_unusable_check_twice_halts_the_run_before_the_readings(fall):
    unbrauchbar, meldung = UNBRAUCHBAR["fehlt"]

    # Eine dritte, gültige Antwort wird nicht mehr geholt.
    status = _mit_einwand(
        fall, unbrauchbar, unbrauchbar, _einwandpruefung(), urteile=(GUT,),
    )

    assert (status["status"], status["state"]) == (
        "stopped", "concern_read_check",
    )
    assert meldung in status["reason"]
    erste, zweite = fall.uebergaben(EINWAND_TEXT)
    assert meldung not in erste
    assert meldung in zweite
    assert fall.uebergaben(LESER_TEXT) == []


def test_first_hit_returns_and_later_hits_stay_for_the_human():
    treffer = _einwandpruefung(("1b", "keeps_fault", "auch nachts", "Grund."))

    erstes = check_concerns(_pruefkontext(treffer))
    zweites = check_concerns(_pruefkontext(treffer, concern_returns=1))

    assert erstes["event"] == "rejected"
    assert (erstes["concern_returns"], erstes["wording_rejections"]) == (1, 0)
    assert erstes["concern_hits"] == []
    assert zweites["event"] == "done"
    assert zweites["wording_findings"] == []
    assert [h["id"] for h in zweites["concern_hits"]] == ["1b"]


def test_hit_needs_a_reason():
    pruefer = Draft202012Validator(_zustand("concern_read")["answer_schema"])

    assert pruefer.is_valid(_einwandpruefung())
    assert pruefer.is_valid(_einwandpruefung(
        ("1b", "keeps_fault", "nachts", "Grund."),
    ))
    for treffer in (("1a", "keeps_fault", "nachts", ""),
                    ("1a", "wrong", "nachts", "Grund.")):
        assert not pruefer.is_valid(_einwandpruefung(treffer))


def test_check_gets_neither_understanding_nor_job_quote():
    kontext = _pruefkontext(_einwandpruefung())

    block = "\n".join(concerns_to_check(kontext))

    assert BEDENKEN in block
    for fremd in (BEMAENGELT, *BEHEBUNGEN, ABSICHT, ANFORDERUNG, FEHLT):
        assert fremd not in block


def test_halt_of_an_older_run_has_no_hits():
    kontext = _context(
        pre_drafts=[_entwurf(own=True)], wording_file="ausgabe/abstimmung.md",
        pre_wordings=_geprueft(_wording(1), _entwurf(own=True))["pre_wordings"],
        text_readings=[],
    )

    zeilen = wording_proposals(kontext)

    assert f"Fassung 1: {FASSUNG}" in zeilen
    assert not [z for z in zeilen if "Einwand" in z]
