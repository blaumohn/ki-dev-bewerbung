"""Zwei Lesungen der Fassungen: Übergabe, Anzeige am Halt, Abweisung."""

import re
import tomllib

import pytest
from ablauf_beispiele import _wege
from ablauf_hilfen import ABLAUF
from test_confirmation import _message
from test_pre_questions import EINWAND, _abgelegt
from wording_hilfen import (
    ABSICHT,
    ANDERE,
    ANDERE_ABSICHT,
    FASSUNG,
    FEHLT,
    LESER_TEXT,
    STICHWORTE,
    ZWEITE_ANDERE,
    ZWEITE_FASSUNG,
    ZWEITE_STICHWORTE,
    _entscheide,
    _gelesen,
    _lesung,
    _lesung_eins,
    _stimme_ab,
    _zum_zweiten_halt,
)

from bewerbung_ops.wording_reads import check_readings

EINIGKEIT = re.compile(
    r"^(?:Beide lesen weiter|Beide legen weg|Uneinig)$", re.MULTILINE
)


def _anzeige(leser, kennung, weiter, stelle):
    nummer = {"A": 1, "B": 2}[leser]
    return (
        f"Lesung {nummer}: {'weiterlesen' if weiter else 'weglegen'}\n\n"
        f"Schluss:\n\n    Schluss {leser} zu {kennung}.\n\n"
        f"Zweck:\n\n    Zweck {leser} zu {kennung}.\n\n"
        f"Ausschlaggebende Stelle:\n\n    {stelle}\n"
    )


@pytest.mark.parametrize(("erste", "zweite", "zeilen"), [
    ((True, False), (True, False), ["Beide lesen weiter", "Beide legen weg"]),
    ((True, False), (False, True), ["Uneinig", "Uneinig"]),
], ids=["einig", "uneinig"])
def test_halt_shows_both_readings_of_each_version(fall, erste, zweite, zeilen):
    _stimme_ab(fall, _lesung_eins(*erste), _lesung_eins(*zweite, leser="B"))

    meldung = _message(fall)
    assert EINIGKEIT.findall(meldung) == zeilen
    _, eins, zwei = meldung.split("### Frage 1, Fassung ")
    for teil, kennung, stelle, stimmen in (
        (eins, "1a", "über lange Zeit", (erste[0], zweite[0])),
        (zwei, "1b", "auch nachts", (erste[1], zweite[1])),
    ):
        for leser, weiter in zip("AB", stimmen, strict=True):
            assert _anzeige(leser, kennung, weiter, stelle) in teil


def test_two_put_aways_do_not_stop_the_run(fall):
    _stimme_ab(fall, _lesung_eins(False, False), _lesung_eins(False, False))
    assert EINIGKEIT.findall(_message(fall)) == ["Beide legen weg"] * 2

    status = _entscheide(fall, {"number": 1, "version": 2})

    assert status["state"] == "freigabe"
    assert [e["wording"] for e in _abgelegt(fall)] == [ANDERE]


def test_reader_gets_only_job_and_versions_in_fresh_sessions(fall):
    _zum_zweiten_halt(fall)

    uebergaben = fall.uebergaben(LESER_TEXT)
    assert len(uebergaben) == 2
    for uebergabe in uebergaben:
        assert "## Stelle" in uebergabe
        for kennung, fassung in (
            ("1a", FASSUNG), ("1b", ANDERE),
            ("2a", ZWEITE_FASSUNG), ("2b", ZWEITE_ANDERE),
        ):
            assert f"{kennung}:\n\n    {fassung}\n" in uebergabe
        for fremd in (
            ABSICHT, ANDERE_ABSICHT, "Der Leser soll", FEHLT, STICHWORTE,
            ZWEITE_STICHWORTE, "Warum dieses Unternehmen?", EINWAND["text"],
            "Schluss A", "Zweck A", "## Befunde",
        ):
            assert fremd not in uebergabe
    assert ("wording_read_check", "read_again", "wording_read") in _wege(fall)
    (zustand,) = [
        s for s in tomllib.loads(ABLAUF.read_text("utf-8"))["state"]
        if s["id"] == "wording_read"
    ]
    assert [o["session"] for o in zustand["operation"]] == ["fresh"]


# Je Fehler eine Lesung und die Meldung an den Leser.
FEHLER = {
    "fehlt": (
        _lesung(_gelesen("1a", "Cluster")),
        "Kennung 1b: 0-mal gelesen statt genau einmal.",
    ),
    "doppelt": (
        _lesung(
            _gelesen("1a", "Cluster"), _gelesen("1a", "Cluster"),
            _gelesen("1b", "Cluster"),
        ),
        "Kennung 1a: 2-mal gelesen statt genau einmal.",
    ),
    "unbekannt": (
        _lesung(*_lesung_eins()["readings"], _gelesen("3a", "Cluster")),
        "readings.2.id: unbekannte Kennung.",
    ),
    # Das Zitat steht nur in der anderen Fassung.
    "zitat": (
        _lesung(_gelesen("1a", "auch nachts"), _gelesen("1b", "Cluster")),
        "readings.0.quote: steht nicht wörtlich in 1a.",
    ),
}


def _context(lesung, gelesen=(), rejections=0):
    texte = [{"id": "1a", "text": FASSUNG}, {"id": "1b", "text": ANDERE}]
    inputs = {
        "texts_to_read": texte, "readings": lesung["readings"],
        "text_readings": list(gelesen), "reading_rejections": rejections,
    }
    return type("Context", (), {"inputs": inputs})()


@pytest.mark.parametrize("gelesen", [(), (_lesung_eins()["readings"],)],
                         ids=["erste", "zweite"])
@pytest.mark.parametrize("fehler", list(FEHLER))
def test_bad_reading_is_rejected_once_then_an_error(fehler, gelesen):
    lesung, meldung = FEHLER[fehler]

    ergebnis = check_readings(_context(lesung, gelesen))

    assert ergebnis == {
        "event": "rejected", "text_readings": list(gelesen),
        "reading_findings": [meldung], "reading_rejections": 1,
    }
    with pytest.raises(ValueError, match=f"^Lesung {len(gelesen) + 1} zweimal"):
        check_readings(_context(lesung, gelesen, rejections=1))


def test_quote_may_differ_in_whitespace_but_not_be_blank():
    gut = _lesung(_gelesen("1a", "über\n lange  Zeit"), _gelesen("1b", "nachts"))
    leer = _lesung(_gelesen("1a", " "), _gelesen("1b", "nachts"))

    assert check_readings(_context(gut))["event"] == "read_again"
    assert check_readings(_context(leer))["event"] == "rejected"


def test_each_reading_may_be_repeated_once(fall):
    falsch, meldung = FEHLER["zitat"]

    status = _stimme_ab(
        fall, falsch, _lesung_eins(), falsch, _lesung_eins(leser="B"),
    )

    assert status["state"] == "pre_wording"
    mit_befund = [meldung in t for t in fall.uebergaben(LESER_TEXT)]
    assert mit_befund == [False, True, False, True]
    assert "Schluss A" not in "".join(fall.uebergaben(LESER_TEXT))


@pytest.mark.parametrize("davor", [(), (_lesung_eins(),)],
                         ids=["erste", "zweite"])
def test_bad_reading_twice_halts_without_a_proposal(fall, davor):
    falsch, _ = FEHLER["fehlt"]

    # Eine weitere, gültige Lesung wird nicht mehr geholt.
    status = _stimme_ab(fall, *davor, falsch, falsch, _lesung_eins())

    assert (status["status"], status["state"]) == (
        "stopped", "wording_read_check",
    )
    assert "zweimal unbrauchbar" in status["reason"]
    assert len(fall.uebergaben(LESER_TEXT)) == len(davor) + 2
    assert all(ziel != "pre_wording" for _, _, ziel in _wege(fall))
