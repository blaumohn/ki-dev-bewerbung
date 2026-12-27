"""Nicht bestätigte Aussagen bleiben an der Freigabe, solange ihr Zitat steht."""

from types import SimpleNamespace

import pytest
from ablauf_beispiele import ERSTER_BRIEF, UNBELEGT, _ersetzung, _wege
from ablauf_hilfen import (
    OHNE_BEFUND,
    PRUEFER_TEXT,
    WURZEL,
    _antwort,
    _brief,
    _pruefung,
    _unsupported,
)
from test_confirmation import _answer, _entries, _message
from test_findings import IM_LEBENSLAUF

from bewerbung_ops import collect_findings
from bewerbung_ops.claim_sources import ANSCHREIBEN, EMAIL, standing_claims

HEADING = "## Unbelegte Aussagen"
IM_BRIEF = _unsupported("brief", UNBELEGT)
ANDERER_LEERRAUM = "Ich leitete\n  zehn Teams."
OHNE_AUSSAGE = {**ERSTER_BRIEF, "bezug": "Ich mag Python."}


def _start(fall, *weitere, aussagen=(IM_BRIEF,), erste=None, **rollen):
    """Lauf bis zur ersten Freigabe mit ``aussagen``; dann ``weitere`` Prüfer."""
    status = fall.starte(
        erste or _antwort(), *rollen.pop("auswahl", ()),
        pruefer=(_pruefung(unsupported=aussagen), *weitere),
        **{"schreiber": (_brief(ERSTER_BRIEF),) * 3, **rollen},
    )
    assert status["state"] == "freigabe"


def _change(fall, nummern=None, event="brief_aendern"):
    """Hinweis geben; der nächste Prüfer läuft, der Lauf hält wieder."""
    pruefungen = len(fall.uebergaben(PRUEFER_TEXT))
    assert _answer(fall, nummern, event)["state"] == "freigabe"
    assert len(fall.uebergaben(PRUEFER_TEXT)) == pruefungen + 1
    return _message(fall)


def test_unconfirmed_claim_returns_with_target_quote_and_source(fall):
    _start(fall, OHNE_BEFUND)

    meldung = _change(fall)

    assert (
        f"1. Anschreiben oder E-Mail:\n\n    {UNBELEGT}\n" in meldung
    )
    assert "Quelle: Anschreiben." in meldung


def test_claim_stays_open_over_several_reviews(fall):
    _start(fall, OHNE_BEFUND, OHNE_BEFUND)

    _change(fall)

    assert _change(fall).count(f"    {UNBELEGT}\n") == 1


def test_claim_left_only_in_the_evidence_is_dropped(fall):
    _start(
        fall, OHNE_BEFUND, erste=_antwort(UNBELEGT),
        schreiber=(_brief(ERSTER_BRIEF), _brief(OHNE_AUSSAGE)),
    )
    assert "Quelle: Belege, Fundstelle" in _message(fall)

    assert HEADING not in _change(fall)
    assert _answer(fall, None)["status"] == "finished"


def test_claim_reported_again_with_other_whitespace_stands_once(fall):
    wieder = _pruefung(unsupported=[_unsupported("brief", ANDERER_LEERRAUM)])
    _start(fall, wieder)

    meldung = _change(fall)

    assert "1. Anschreiben oder E-Mail:" in meldung
    assert "2. Anschreiben oder E-Mail:" not in meldung


def test_new_claims_stand_before_the_earlier_ones(fall):
    neu = _unsupported("brief", "Ich baute Dienste.")
    _start(fall, _pruefung(unsupported=[neu]))

    meldung = _change(fall)

    assert f"1. Anschreiben oder E-Mail:\n\n    {neu['quote']}\n" in meldung
    assert f"2. Anschreiben oder E-Mail:\n\n    {UNBELEGT}\n" in meldung


def test_rejected_claim_does_not_return_even_if_its_wording_stays(fall):
    andere = _ersetzung(("Ich mag Python.", "Ich mag Dienste."))
    _start(
        fall, OHNE_BEFUND, OHNE_BEFUND,
        schreiber=(*(_brief(ERSTER_BRIEF),) * 2, andere),
    )
    assert HEADING in _change(fall)

    status = _answer(fall, [], rejected=[1])

    assert status["state"] == "freigabe"
    assert ("release", "ueberarbeiten", "ueberarbeitung") in _wege(fall)
    brief = (fall.ausgabe / "anschreiben.md").read_text("utf-8")
    assert UNBELEGT in brief
    assert HEADING not in _message(fall)


def test_confirmed_claim_does_not_return_even_if_its_wording_stays(fall):
    _start(fall, OHNE_BEFUND, OHNE_BEFUND)
    assert HEADING in _change(fall)

    meldung = _change(fall, [1])

    assert UNBELEGT in (fall.ausgabe / "anschreiben.md").read_text("utf-8")
    assert HEADING not in meldung
    assert _entries(fall) == [{"text": UNBELEGT}]


def test_returned_claim_needs_an_answer_on_release(fall):
    _start(fall, OHNE_BEFUND)
    _change(fall)

    assert _answer(fall, None)["state"] == "freigabe"
    meldung = _message(fall)
    assert "- freigeben braucht confirmed und rejected" in meldung
    assert f"1. Anschreiben oder E-Mail:\n\n    {UNBELEGT}\n" in meldung

    assert _answer(fall, [1], rejected=[])["status"] == "finished"
    assert _entries(fall) == [{"text": UNBELEGT}]


def test_claim_in_the_resume_stays_open_after_a_new_selection(fall):
    _start(
        fall, OHNE_BEFUND, auswahl=(_antwort("Zweiter."),),
        aussagen=[_unsupported("auswahl", IM_LEBENSLAUF)],
    )

    meldung = _change(fall, event="aendern")

    assert f"1. Belege oder Lebenslauf:\n\n    {IM_LEBENSLAUF}\n" in meldung
    assert "Quelle: Lebenslauf." in meldung


BELEG = {"text": UNBELEGT, "beleg": "lebenslauf:titel", "wert": "Titel"}


def _standing(current=(), confirmed=(), aussagen=(), fassung=None, brief=None):
    return standing_claims(
        [IM_BRIEF], list(current), list(confirmed),
        {"aussagen": list(aussagen)}, fassung or {}, brief or {},
    )


@pytest.mark.parametrize("orte", [
    {"brief": {ANSCHREIBEN: f"Guten Tag. {ANDERER_LEERRAUM}"}},
    {"brief": {ANSCHREIBEN: "Guten Tag.", EMAIL: UNBELEGT}},
    {"fassung": {"motivation": f"{UNBELEGT} Gern."}},
])
def test_claim_stands_with_its_quote_in_letter_email_or_resume(orte):
    assert _standing(**orte) == [IM_BRIEF]


@pytest.mark.parametrize("orte", [
    {},
    {"aussagen": [BELEG]},
    {"brief": {ANSCHREIBEN: "Ich leitete elf Teams."}, "aussagen": [BELEG]},
])
def test_claim_without_its_quote_in_the_result_is_dropped(orte):
    assert _standing(**orte) == []


@pytest.mark.parametrize("beantwortet", [
    {"current": [_unsupported("brief", ANDERER_LEERRAUM)]},
    {"current": [_unsupported("auswahl", UNBELEGT)]},
    {"confirmed": [ANDERER_LEERRAUM]},
])
def test_reported_or_confirmed_claim_is_not_repeated(beantwortet):
    assert _standing(brief={ANSCHREIBEN: UNBELEGT}, **beantwortet) == []


def test_op_aborts_without_earlier_claims(tmp_path):
    eingaben = {
        "letter_alarms": [], "blind_objections": [], "kept_objections": [],
        "blind_notes": [], "decided_objections": [], "earlier_findings": [],
        "sent_to_correction": [], "protected_findings": [], "pre_answers": [],
        "fassung": {}, "vorschlag": {"aussagen": []}, "bogen": None,
        "unsupported": [], "confirmed_claims": [],
    }

    with pytest.raises(KeyError, match="earlier_claims"):
        collect_findings(SimpleNamespace(workdir=tmp_path, inputs=eingaben))


@pytest.mark.parametrize("name", ["bedienung.md", "rollen.md"])
def test_docs_describe_that_an_unconfirmed_claim_stays(name):
    text = " ".join((WURZEL / "docs" / name).read_text("utf-8").split())

    assert "an der Freigabe, solange ihr Zitat" in text
    assert "in Anschreiben, E-Mail oder Lebenslauf steht" in text
