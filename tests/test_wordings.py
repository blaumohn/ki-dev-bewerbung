"""Abstimmung eigener Antworten: Urteil, Fassung, zweiter Halt, Ablage."""

import json

import pytest
import yaml
from ablauf_beispiele import _wege
from ablauf_hilfen import SCHREIBER_TEXT, VORLAGEN, _antwort
from test_confirmation import _message
from test_pre_questions import EINWAND, FRAGEN_TEXT, GRUND, _abgelegt
from vorab_hilfen import _vorab_antwort

from bewerbung_ops.pre_question_blocks import earlier_answers
from bewerbung_ops.pre_questions import (
    check_suggestions,
    read_answers_dir,
    store_answers,
)
from bewerbung_ops.wordings import check_wordings, store_wordings

ABSTIMMUNG_TEXT = (VORLAGEN / "wording.txt").read_text("utf-8")
STICHWORTE = "Stichworte: Cluster, lange betrieben."
FASSUNG = "Ich habe Cluster über lange Zeit betrieben."
ZWEITE_STICHWORTE = "Lücke: gelernt."
ZWEITE_FASSUNG = "Die Lücke habe ich zum Lernen genutzt."
EIGENE_FASSUNG = "Ich schreibe es selbst."


def _wording(number, wording=FASSUNG, verdict="weak"):
    return {
        "number": number, "verdict": verdict,
        "reason": "Der Zeitraum ist nicht genannt.",
        "missing": "Zeitraum des Betriebs", "wording": wording,
    }


def _urteil(*wordings):
    return {"event": "done", "wordings": list(wordings)}


BEIDE = _urteil(_wording(2, ZWEITE_FASSUNG, "carries"), _wording(1))


def _starte(fall, *urteile):
    """Lauf bis zum Halt der Vorabfragen, ``urteile`` für die Abstimmung."""
    vorab = [_vorab_antwort(fall.ordner, objection=EINWAND), *urteile]
    status = fall.starte(_antwort(), vorab=vorab)
    assert status["state"] == "pre_question"


def _zum_zweiten_halt(fall, *urteile):
    """Beide Fragen mit eigenem Text beantwortet."""
    _starte(fall, *(urteile or (BEIDE,)))
    status = fall.beantworte_vorab(
        {"number": 1, "text": STICHWORTE},
        {"number": 2, "text": ZWEITE_STICHWORTE},
    )
    assert (status["status"], status["state"]) == (
        "awaiting_input", "pre_wording",
    )


def _entscheide(fall, *antworten):
    return fall.rufe(
        "resume", "lauf", "--answer",
        json.dumps({"event": "answered", "answers": list(antworten)}),
    )


def test_own_text_halts_with_verdict_reason_missing_and_wording(fall):
    _starte(fall, _urteil(_wording(1)))

    status = fall.beantworte_vorab({"number": 1, "text": STICHWORTE})

    assert (status["status"], status["state"]) == (
        "awaiting_input", "pre_wording",
    )
    meldung = _message(fall)
    for teil in (
        STICHWORTE, "Urteil: trägt noch nicht",
        "Der Zeitraum ist nicht genannt.", "Zeitraum des Betriebs", FASSUNG,
    ):
        assert teil in meldung
    assert "(objection)" not in meldung
    assert fall.uebergaben(SCHREIBER_TEXT) == []


def test_wording_call_gets_questions_suggestions_and_answer(fall):
    _zum_zweiten_halt(fall)

    (uebergabe,) = fall.uebergaben(ABSTIMMUNG_TEXT)
    for teil in (
        "## Stelle", "## Lebenslauf (gebaute Fassung)", "## Belege",
        "## Leitlinien", "Warum dieses Unternehmen?", EINWAND["text"],
        "Fundstelle lebenslauf:kenntnisse", GRUND, STICHWORTE,
        ZWEITE_STICHWORTE,
    ):
        assert teil in uebergabe
    meldung = _message(fall)
    assert meldung.index(FASSUNG) < meldung.index(ZWEITE_FASSUNG)


def test_without_own_text_there_is_no_wording_and_no_second_halt(fall):
    _starte(fall)

    status = fall.beantworte_vorab({"number": 1, "suggestion": 1})

    assert status["state"] == "freigabe"
    assert fall.uebergaben(ABSTIMMUNG_TEXT) == []
    assert all(ziel != "pre_wording" for _, _, ziel in _wege(fall))


@pytest.mark.parametrize("antworten", [
    [{"number": 1, "suggestion": 1}, {"number": 2, "suggestion": 1}],
    [{"number": 2, "suggestion": 1}],
    [],
], ids=["vorschlaege", "teils-weggelassen", "alles-weggelassen"])
def test_only_own_text_is_tuned(tmp_path, antworten):
    frage = {"kind": "evidence", "text": "?", "suggestions": [{"text": "Ich."}]}
    context = _context(
        pre_questions=[frage, frage], answers=antworten, pre_answers=[],
        confirmed_claims=[], answers_file=str(tmp_path / "0001.yaml"),
        bewerbung=None,
    )

    assert store_answers(context)["event"] == "done"


def test_confirmed_wording_is_stored_and_reaches_writer(fall):
    _starte(fall, _urteil(_wording(2)))
    fall.beantworte_vorab(
        {"number": 1, "suggestion": 1}, {"number": 2, "text": STICHWORTE},
    )
    # Vor der Bestätigung ist nichts abgelegt, auch kein Vorschlag.
    assert not (fall.ordner.parent / "antworten" / "0001.yaml").exists()

    status = _entscheide(fall, {"number": 2, "confirm": True})

    assert status["state"] == "freigabe"
    assert _abgelegt(fall) == [
        {
            "kind": "motivation", "question": "Warum dieses Unternehmen?",
            "answer": GRUND, "title": None,
        },
        {
            "kind": "objection", "question": EINWAND["text"],
            "answer": STICHWORTE, "wording": FASSUNG, "title": None,
        },
    ]
    (uebergabe,) = fall.uebergaben(SCHREIBER_TEXT)
    assert f"    {FASSUNG}" in uebergabe
    assert STICHWORTE not in uebergabe


def test_changed_text_holds_without_round_and_omit_stores_nothing(fall):
    _zum_zweiten_halt(fall)

    status = _entscheide(
        fall, {"number": 1, "text": EIGENE_FASSUNG},
        {"number": 2, "omit": True},
    )

    assert status["state"] == "freigabe"
    assert len(fall.uebergaben(ABSTIMMUNG_TEXT)) == 1
    assert [(e["answer"], e["wording"]) for e in _abgelegt(fall)] == [
        (STICHWORTE, EIGENE_FASSUNG),
    ]
    (uebergabe,) = fall.uebergaben(SCHREIBER_TEXT)
    assert EIGENE_FASSUNG in uebergabe
    assert FASSUNG not in uebergabe
    assert ZWEITE_STICHWORTE not in uebergabe
    assert ZWEITE_FASSUNG not in uebergabe
    assert "weggelassen: nimm dazu nichts an." in uebergabe


def test_omitting_every_wording_files_nothing(fall):
    _zum_zweiten_halt(fall)

    status = _entscheide(
        fall, {"number": 1, "omit": True}, {"number": 2, "omit": True},
    )

    assert status["state"] == "freigabe"
    assert _abgelegt(fall) is None
    assert len(fall.uebergaben(FRAGEN_TEXT)) == 1


def test_missing_number_asks_again_and_writes_nothing(fall):
    _zum_zweiten_halt(fall)

    status = _entscheide(fall, {"number": 1, "confirm": True})

    assert status["state"] == "pre_wording"
    assert "Zu Frage 2 fehlt die Antwort." in _message(fall)
    assert _abgelegt(fall) is None
    assert fall.uebergaben(SCHREIBER_TEXT) == []


@pytest.mark.parametrize(("nummern", "meldung"), [
    ([1, 3], "Die Nummer 3 gibt es nicht."),
    ([1, 1], "Die Nummer 1 steht mehrfach"),
    ([1.0, 2], "ganze Zahlen"),
    ([], "Zu Frage 1, Frage 2 fehlt die Antwort."),
], ids=["unbekannt", "doppelt", "keine-ganzzahl", "leer"])
def test_wrong_numbers_are_unclear_and_write_nothing(
    tmp_path, nummern, meldung,
):
    datei = tmp_path / "0001.yaml"
    context = _context(
        pre_drafts=[{"own": True}, {"own": True}], pre_answers=[],
        answers=[{"number": n, "confirm": True} for n in nummern],
        confirmed_claims=[], answers_file=str(datei),
    )

    ergebnis = store_wordings(context)

    assert ergebnis["event"] == "unclear"
    assert meldung in ergebnis["pre_answer_findings"][0]
    assert not datei.exists()


def test_number_without_own_text_is_unknown_at_second_halt(fall):
    _starte(fall, _urteil(_wording(2)))
    fall.beantworte_vorab(
        {"number": 1, "suggestion": 1}, {"number": 2, "text": STICHWORTE},
    )

    status = _entscheide(
        fall, {"number": 1, "omit": True}, {"number": 2, "confirm": True},
    )

    assert status["state"] == "pre_wording"
    assert "Zu Frage 1 gibt es keine Abstimmung." in _message(fall)
    assert _abgelegt(fall) is None


def test_wording_for_wrong_numbers_is_asked_once_more(fall):
    _zum_zweiten_halt(fall, _urteil(_wording(1)), BEIDE)

    erste, zweite = fall.uebergaben(ABSTIMMUNG_TEXT)
    assert "Zu Frage 2 fehlt die Antwort." not in erste
    assert "Zu Frage 2 fehlt die Antwort." in zweite
    assert ("wording_check", "rejected", "wording") in _wege(fall)


def _context(**inputs):
    return type("Context", (), {"inputs": inputs, "data": inputs})()


def test_wording_for_wrong_numbers_twice_is_an_error():
    context = _context(
        wordings=[], pre_drafts=[{"own": True}], wording_rejections=1,
    )

    with pytest.raises(ValueError, match="zweimal unbrauchbar"):
        check_wordings(context)


def test_confirmed_wording_of_earlier_answer_is_a_source():
    frueher = {
        "kind": "motivation", "question": "Warum?", "answer": STICHWORTE,
        "wording": FASSUNG, "title": None,
    }
    context = _context(
        proposal={"motivation": {
            "text": "Warum?",
            "suggestions": [{"text": "Ich …", "source": FASSUNG}],
        }},
        confirmed_claims=[], earlier_answers=[frueher], lebenslauf_daten={},
        suggestion_rejections=0,
    )

    (frage,) = check_suggestions(context)["pre_questions"]

    assert frage["suggestions"][0]["origin"] == "frühere Antwort"
    block = "\n".join(earlier_answers(context))
    assert f"Bestätigte Fassung:\n\n    {FASSUNG}" in block


def test_stored_files_with_wording_are_read_again(tmp_path):
    eintrag = {
        "kind": "evidence", "question": "Beleg?", "answer": STICHWORTE,
        "wording": FASSUNG, "title": None,
    }
    (tmp_path / "0001.yaml").write_text(
        yaml.safe_dump([eintrag], allow_unicode=True), "utf-8"
    )

    assert read_answers_dir(tmp_path, "antworten") == [eintrag]
