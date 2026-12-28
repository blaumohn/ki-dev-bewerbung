"""Abstimmung eigener Antworten: Fassungen, zweiter Halt, Ablage."""

import pytest
import yaml
from ablauf_beispiele import _wege
from ablauf_hilfen import SCHREIBER_TEXT
from test_confirmation import _message
from test_pre_questions import EINWAND, FRAGEN_TEXT, GRUND, _abgelegt
from wording_hilfen import (
    ABSTIMMUNG_TEXT,
    ANDERE,
    ANFORDERUNG,
    AUFGABE,
    FASSUNG,
    FEHLT,
    LESER_TEXT,
    STICHWORTE,
    ZWEITE_FASSUNG,
    ZWEITE_STICHWORTE,
    _context,
    _entscheide,
    _lesung_eins,
    _starte,
    _stimme_ab,
    _urteil,
    _wording,
    _zum_zweiten_halt,
)

from bewerbung_ops.entry_files import write_entries
from bewerbung_ops.pre_question_blocks import earlier_answers
from bewerbung_ops.pre_questions import (
    check_suggestions,
    read_answers_dir,
    store_answers,
)
from bewerbung_ops.wordings import store_wordings

EIGENE_FASSUNG = "Ich schreibe es selbst."


def test_own_text_halts_with_missing_and_two_versions_with_job_quote(fall):
    status = _stimme_ab(fall, _lesung_eins(), _lesung_eins(leser="B"))

    assert (status["status"], status["state"]) == (
        "awaiting_input", "pre_wording",
    )
    meldung = _message(fall)
    assert f"Frage 1 (motivation)\nEs fehlt: {FEHLT}\n" in meldung
    for nummer, zitat, fassung in (
        (1, ANFORDERUNG, FASSUNG), (2, AUFGABE, ANDERE),
    ):
        assert (
            f"Fassung {nummer}: {fassung}\nAnzeige: „{zitat}“\n"
        ) in meldung
    assert "Die Leser sind Modelle" in meldung
    assert "Du entscheidest" in meldung
    assert "Urteil" not in meldung
    assert "trägt im Brief" not in meldung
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
    assert fall.uebergaben(LESER_TEXT) == []
    assert all(ziel != "pre_wording" for _, _, ziel in _wege(fall))
    assert not (fall.ausgabe / "abstimmung.md").exists()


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


@pytest.mark.parametrize(("version", "gewaehlt", "verworfen"), [
    (1, FASSUNG, ANDERE), (2, ANDERE, FASSUNG),
])
def test_chosen_version_is_stored_and_reaches_writer(
    fall, version, gewaehlt, verworfen,
):
    lesung = _lesung_eins(nummer=2)
    _starte(fall, _urteil(_wording(2)), lesungen=(lesung, lesung))
    fall.beantworte_vorab(
        {"number": 1, "suggestion": 1}, {"number": 2, "text": STICHWORTE},
    )
    # Vor der Wahl ist nichts abgelegt, auch kein Vorschlag.
    assert not (fall.ordner.parent / "antworten" / "0001.yaml").exists()

    status = _entscheide(fall, {"number": 2, "version": version})

    assert status["state"] == "freigabe"
    assert _abgelegt(fall) == [
        {
            "kind": "motivation", "question": "Warum dieses Unternehmen?",
            "answer": GRUND, "title": None,
        },
        {
            "kind": "objection", "question": EINWAND["text"],
            "answer": STICHWORTE, "wording": gewaehlt, "title": None,
        },
    ]
    (uebergabe,) = fall.uebergaben(SCHREIBER_TEXT)
    assert f"    {gewaehlt}" in uebergabe
    assert verworfen not in uebergabe
    assert STICHWORTE not in uebergabe


def test_changed_text_holds_without_round_and_omit_stores_nothing(fall):
    _zum_zweiten_halt(fall)

    status = _entscheide(
        fall, {"number": 1, "text": EIGENE_FASSUNG},
        {"number": 2, "omit": True},
    )

    assert status["state"] == "freigabe"
    assert len(fall.uebergaben(ABSTIMMUNG_TEXT)) == 1
    assert len(fall.uebergaben(LESER_TEXT)) == 2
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


def test_unknown_version_asks_again_and_writes_nothing(fall):
    _zum_zweiten_halt(fall)

    status = _entscheide(
        fall, {"number": 1, "version": 3}, {"number": 2, "version": 1},
    )

    assert status["state"] == "pre_wording"
    meldung = _message(fall)
    assert "Vorhanden: 2 Fassungen zu Frage 1." in meldung
    assert FASSUNG in meldung
    assert _abgelegt(fall) is None
    assert fall.uebergaben(SCHREIBER_TEXT) == []


@pytest.mark.parametrize("wahl", [
    {"confirm": True}, {"version": 0}, {"version": 1, "text": "Ich."}, {},
], ids=["confirm", "null", "zwei-angaben", "ohne-angabe"])
def test_answer_outside_the_contract_is_refused(fall, wahl):
    _stimme_ab(fall, _lesung_eins(), _lesung_eins())

    with pytest.raises(AssertionError):
        _entscheide(fall, {"number": 1, **wahl})

    assert _abgelegt(fall) is None
    assert fall.uebergaben(SCHREIBER_TEXT) == []


def test_missing_number_asks_again_and_writes_nothing(fall):
    _zum_zweiten_halt(fall)

    status = _entscheide(fall, {"number": 1, "version": 1})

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
        answers=[{"number": n, "version": 1} for n in nummern],
        confirmed_claims=[], answers_file=str(datei),
    )

    ergebnis = store_wordings(context)

    assert ergebnis["event"] == "unclear"
    assert meldung in ergebnis["pre_answer_findings"][0]
    assert not datei.exists()


@pytest.mark.parametrize("version", [0, 3, True, 1.0])
def test_wrong_version_is_unclear_and_writes_nothing(tmp_path, version):
    datei = tmp_path / "0001.yaml"
    context = _context(
        pre_drafts=[{"own": True}], pre_answers=[], confirmed_claims=[],
        answers=[{"number": 1, "version": version}], answers_file=str(datei),
    )

    assert store_wordings(context)["event"] == "unclear"
    assert not datei.exists()


def test_number_without_own_text_is_unknown_at_second_halt(fall):
    lesung = _lesung_eins(nummer=2)
    _starte(fall, _urteil(_wording(2)), lesungen=(lesung, lesung))
    fall.beantworte_vorab(
        {"number": 1, "suggestion": 1}, {"number": 2, "text": STICHWORTE},
    )

    status = _entscheide(
        fall, {"number": 1, "omit": True}, {"number": 2, "version": 1},
    )

    assert status["state"] == "pre_wording"
    assert "Zu Frage 1 gibt es keine Abstimmung." in _message(fall)
    assert _abgelegt(fall) is None


def test_confirmed_wording_of_earlier_answer_is_a_source(tmp_path, monkeypatch):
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
        suggestion_rejections=0, projects={},
    )
    context.workdir = tmp_path
    write_entries(tmp_path / "eingabe/antworten/0001.yaml", [frueher])
    monkeypatch.chdir(tmp_path)

    (frage,) = check_suggestions(context)["pre_questions"]

    assert frage["suggestions"][0]["origin"] == "frühere Antwort"
    block = "\n".join(earlier_answers(context))
    assert "- eingabe/antworten/ (1 Antworten in 1 Dateien, " in block
    assert "wording geht answer vor" in block
    assert FASSUNG not in block


def test_stored_files_with_wording_are_read_again(tmp_path):
    eintrag = {
        "kind": "evidence", "question": "Beleg?", "answer": STICHWORTE,
        "wording": FASSUNG, "title": None,
    }
    (tmp_path / "0001.yaml").write_text(
        yaml.safe_dump([eintrag], allow_unicode=True), "utf-8"
    )

    assert read_answers_dir(tmp_path, "antworten") == [eintrag]
