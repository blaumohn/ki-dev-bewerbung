"""Prüfung der Fassungen: Nummern, gleiche Texte, Zitat der Anzeige, Auftrag."""

import tomllib

import pytest
from ablauf_beispiele import _wege
from ablauf_hilfen import ABLAUF
from jsonschema import Draft202012Validator
from test_confirmation import _message
from wording_hilfen import (
    ABSICHT,
    ABSTIMMUNG_TEXT,
    ANFORDERUNG,
    AUFGABE,
    BEIDE,
    FASSUNG,
    LESER_TEXT,
    _context,
    _lesung_eins,
    _stimme_ab,
    _urteil,
    _wording,
    _zum_zweiten_halt,
)

from bewerbung_ops.wordings import check_wordings


def test_wording_for_wrong_numbers_is_asked_once_more(fall):
    _zum_zweiten_halt(fall, _urteil(_wording(1)), BEIDE)

    erste, zweite = fall.uebergaben(ABSTIMMUNG_TEXT)
    assert "Zu Frage 2 fehlt die Antwort." not in erste
    assert "Zu Frage 2 fehlt die Antwort." in zweite
    assert ("wording_check", "rejected", "wording") in _wege(fall)


def test_wording_for_wrong_numbers_twice_is_an_error():
    context = _context(
        wordings=[], pre_drafts=[{"own": True}], stelle="",
        wording_rejections=1,
    )

    with pytest.raises(ValueError, match="zweimal unbrauchbar"):
        check_wordings(context)


def test_job_quote_may_differ_in_whitespace_but_not_be_blank():
    stelle = "Gesucht:\n\nLange  Erfahrung\nmit Clustern."

    def ereignis(zitat):
        return check_wordings(_context(
            wordings=[_wording(1, zitate=(zitat, "Gesucht:"))],
            pre_drafts=[{"own": True}], stelle=stelle, wording_rejections=0,
        ))["event"]

    assert ereignis("Lange Erfahrung\n mit  Clustern.") == "done"
    assert ereignis("lange Erfahrung in Clustern") == "rejected"
    assert ereignis(" ") == "rejected"


def test_both_versions_may_serve_the_same_requirement(fall):
    status = _stimme_ab(
        fall, _lesung_eins(), _lesung_eins(),
        urteile=(_urteil(_wording(1, zitate=(AUFGABE, AUFGABE))),),
    )

    assert status["state"] == "pre_wording"
    assert _message(fall).count(f"Anzeige: „{AUFGABE}“") == 2


# Nur Leerraum unterscheidet nicht; das Zitat steht nicht in der Stelle.
UNBRAUCHBARE = [
    (_wording(1, FASSUNG, f" {FASSUNG}\n"), "Frage 1: Die Fassungen sind gleich."),
    (_wording(1, absichten=(ABSICHT, ABSICHT.replace(" ", "  "))),
     "Frage 1: Die Absichten sind gleich."),
    (_wording(1, zitate=(ANFORDERUNG, "Leitung des Planungsteams")),
     "Frage 1: job_quote der Fassung 2 steht nicht wörtlich in der Stelle."),
]
UNBRAUCHBAR_IDS = ["fassungen", "absichten", "zitat"]


@pytest.mark.parametrize(
    ("unbrauchbar", "befund"), UNBRAUCHBARE, ids=UNBRAUCHBAR_IDS,
)
def test_unusable_versions_are_asked_once_more(fall, unbrauchbar, befund):
    status = _stimme_ab(
        fall, _lesung_eins(), _lesung_eins(),
        urteile=(_urteil(unbrauchbar), _urteil(_wording(1))),
    )

    assert status["state"] == "pre_wording"
    erste, zweite = fall.uebergaben(ABSTIMMUNG_TEXT)
    assert befund not in erste
    assert befund in zweite


@pytest.mark.parametrize(
    ("unbrauchbar", "befund"), UNBRAUCHBARE, ids=UNBRAUCHBAR_IDS,
)
def test_unusable_versions_twice_halt_with_error(fall, unbrauchbar, befund):
    # Eine dritte, gültige Antwort wird nicht mehr geholt.
    status = _stimme_ab(
        fall, _lesung_eins(), _lesung_eins(),
        urteile=(_urteil(unbrauchbar), _urteil(unbrauchbar), _urteil(_wording(1))),
    )

    assert (status["status"], status["state"]) == ("stopped", "wording_check")
    assert befund in status["reason"]
    assert len(fall.uebergaben(ABSTIMMUNG_TEXT)) == 2
    assert fall.uebergaben(LESER_TEXT) == []


@pytest.mark.parametrize("aendern", [
    lambda w: w["versions"].pop(),
    lambda w: w["versions"].append(
        {"intent": "C", "job_quote": "c", "wording": "Ich c."}
    ),
    lambda w: w["versions"][0].pop("intent"),
    lambda w: w["versions"][1].pop("job_quote"),
    lambda w: w.pop("versions"),
    lambda w: w.update(verdict="carries"),
], ids=["eine", "drei", "ohne-absicht", "ohne-zitat", "ohne-fassungen",
        "mit-urteil"])
def test_answer_schema_wants_two_versions_with_intent_and_quote(aendern):
    zustand = next(
        s for s in tomllib.loads(ABLAUF.read_text("utf-8"))["state"]
        if s["id"] == "wording"
    )
    pruefer = Draft202012Validator(zustand["answer_schema"])
    antwort = _urteil(_wording(1))
    assert pruefer.is_valid(antwort)

    aendern(antwort["wordings"][0])

    assert not pruefer.is_valid(antwort)


def test_task_starts_at_the_job_ad_and_guards_the_own_share():
    auftrag = " ".join(ABSTIMMUNG_TEXT.split())
    for teil in (
        "Die Antwort ist Auskunft an dich, kein Wortlaut für den Brief.",
        "Beginne bei der Anzeige:",
        "Was soll der Leser für diese Stelle über die Person schließen?",
        "Der Satz darf den eigenen Anteil nicht kleiner klingen lassen",
        "die Anforderung oder Aufgabe der Anzeige, der die Fassung dient",
        "wörtlich und unverändert aus der Stelle",
        "keine Wendungen der Anzeige",
    ):
        assert teil in auftrag
