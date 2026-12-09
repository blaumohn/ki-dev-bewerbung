"""Fragen des Schreibers: Ops direkt aufgerufen, ohne ki-dev-Lauf."""

import inspect
from pathlib import Path
from types import SimpleNamespace

import pytest
import yaml

from bewerbung_ops import questions
from bewerbung_ops.questions import (
    MAX_QUESTIONS,
    answer_questions,
    check_questions,
)

FRAGEN = [{"text": "Wo hast du gearbeitet?"}, {"text": "Welche Sprache?"}]


def _check(count, asked):
    fragen = [{"text": f"Frage {n}?"} for n in range(count)]
    return check_questions(SimpleNamespace(inputs={
        "questions": fragen, "questions_asked": asked,
    }))


def _antwort(nummer, text="Ich habe bei Acme gearbeitet."):
    return {"number": nummer, "text": text}


def _answer(datei, answers, claims=(), vorher=(), fragen=FRAGEN):
    return answer_questions(SimpleNamespace(inputs={
        "questions": fragen, "answers": answers,
        "confirmed_file": str(datei), "confirmed_claims": list(claims),
        "answered_questions": list(vorher),
    }))


def _entries(datei):
    return yaml.safe_load(datei.read_text("utf-8"))


def test_check_within_limit_asks_and_counts():
    ergebnis = _check(2, 1)

    assert ergebnis == {
        "event": "ask_human", "questions_asked": 3, "question_findings": [],
    }


def test_check_up_to_limit_is_allowed():
    assert _check(MAX_QUESTIONS, 0)["event"] == "ask_human"


@pytest.mark.parametrize(
    ("count", "asked", "free"),
    [(1, MAX_QUESTIONS, 0), (MAX_QUESTIONS + 1, 0, MAX_QUESTIONS),
     (2, MAX_QUESTIONS - 1, 1)],
)
def test_check_over_limit_names_free_questions(count, asked, free):
    ergebnis = _check(count, asked)

    assert ergebnis["event"] == "limit_reached"
    assert ergebnis["questions_asked"] == asked
    assert len(ergebnis["question_findings"]) == 1
    assert f"nur noch {free} Frage(n) frei" in ergebnis["question_findings"][0]


def test_max_questions_is_defined_once():
    quelle = Path(inspect.getsourcefile(questions)).read_text("utf-8")

    assert quelle.count(f"= {MAX_QUESTIONS}\n") == 1
    assert quelle.count("MAX_QUESTIONS =") == 1


def test_answers_are_appended_and_recorded(tmp_path):
    datei = tmp_path / "confirmed" / "0001.yaml"

    ergebnis = _answer(datei, [_antwort(2, "Zwei."), _antwort(1, "Eins.")])

    assert _entries(datei) == [{"text": "Eins."}, {"text": "Zwei."}]
    assert ergebnis == {
        "event": "done", "answer_findings": [],
        "confirmed_claims": ["Eins.", "Zwei."],
        "answered_questions": [
            {"question": FRAGEN[0]["text"], "answer": "Eins."},
            {"question": FRAGEN[1]["text"], "answer": "Zwei."},
        ],
    }


def test_unanswered_question_is_not_stored(tmp_path):
    datei = tmp_path / "confirmed.yaml"

    ergebnis = _answer(datei, [_antwort(2, "Zwei.")])

    assert _entries(datei) == [{"text": "Zwei."}]
    assert ergebnis["confirmed_claims"] == ["Zwei."]
    assert ergebnis["answered_questions"] == [
        {"question": FRAGEN[0]["text"], "answer": None},
        {"question": FRAGEN[1]["text"], "answer": "Zwei."},
    ]


def test_no_answers_writes_nothing_and_marks_all_unanswered(tmp_path):
    datei = tmp_path / "confirmed.yaml"

    ergebnis = _answer(datei, [])

    assert not datei.exists()
    assert ergebnis["event"] == "done"
    assert [a["answer"] for a in ergebnis["answered_questions"]] == [None] * 2


def test_answered_questions_and_claims_extend_earlier_rounds(tmp_path):
    datei = tmp_path / "confirmed.yaml"
    vorher = [{"question": "Alt?", "answer": "Alt."}]

    ergebnis = _answer(
        datei, [_antwort(1, "Alt."), _antwort(2, "Neu.")],
        claims=["Alt.", "Anderes."], vorher=vorher,
    )

    assert ergebnis["confirmed_claims"] == ["Alt.", "Anderes.", "Neu."]
    assert ergebnis["answered_questions"][0] == vorher[0]
    assert len(ergebnis["answered_questions"]) == 3


@pytest.mark.parametrize(
    ("nummern", "teil"),
    [([3], "Die Nummer 3 gibt es nicht"), ([0], "Die Nummer 0 gibt es nicht"),
     ([1, 1], "Die Nummer 1 steht mehrfach"),
     ([1.0], "ganze Zahlen"), ([True], "ganze Zahlen"),
     ([1, "1"], "ganze Zahlen"), ([1, 3], "Die Nummer 3 gibt es nicht")],
    ids=["ueber", "null", "doppelt", "float", "bool", "text", "mit-gueltiger"],
)
def test_invalid_number_is_unclear_and_writes_nothing(tmp_path, nummern, teil):
    datei = tmp_path / "confirmed.yaml"
    vorher = [{"question": "Alt?", "answer": None}]

    ergebnis = _answer(
        datei, [_antwort(n) for n in nummern], claims=["Alt."], vorher=vorher,
    )

    assert not datei.exists()
    assert ergebnis["event"] == "unclear"
    assert len(ergebnis["answer_findings"]) == 1
    assert teil in ergebnis["answer_findings"][0]
    assert ergebnis["confirmed_claims"] == ["Alt."]
    assert ergebnis["answered_questions"] == vorher
    assert "Frage(n)" in _answer(datei, [_antwort(9)])["answer_findings"][0]


def test_valid_file_with_unknown_field_aborts_unchanged(tmp_path):
    datei = tmp_path / "confirmed.yaml"
    inhalt = "- text: Geheimer Wert\n  extra: 1\n"
    datei.write_text(inhalt, encoding="utf-8")

    with pytest.raises(ValueError) as fehler:
        _answer(datei, [_antwort(1)])

    assert "confirmed.yaml" in str(fehler.value)
    assert "confirmed.0.extra" in str(fehler.value)
    assert "Geheimer Wert" not in str(fehler.value)
    assert datei.read_text("utf-8") == inhalt


def test_later_success_clears_old_unclear_finding(tmp_path):
    datei = tmp_path / "confirmed.yaml"

    assert _answer(datei, [_antwort(5)])["answer_findings"]
    assert _answer(datei, [_antwort(1)])["answer_findings"] == []
