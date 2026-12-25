"""Fragen des Schreibers im Ablauf: Halt question, Antwort als Beleg."""

import json
import subprocess
import tomllib

import pytest
import yaml
from ablauf_beispiele import ERSTER_BRIEF, _wege
from ablauf_hilfen import (
    ABLAUF,
    OHNE_BEFUND,
    PRUEFER_TEXT,
    SCHREIBER_TEXT,
    VORLAGEN,
    _antwort,
    _brief,
)
from doku_hilfen import doku_text
from jsonschema import Draft202012Validator
from test_confirmation import BLOCK, _entries, _message

from bewerbung_ops.questions import MAX_QUESTIONS

FRAGE = "Hast du Erfahrung mit Kubernetes?"
ZWEITE = "Seit wann leitest du Teams?"
ANTWORT = "Ja, seit 2019 betreibe ich Cluster."


def _frage(*texte):
    return {
        "event": "question", "questions": [{"text": t} for t in texte],
    }


def _ask(fall, *schreiber, pruefer=(OHNE_BEFUND,)):
    """Lauf, dessen Schreiber nacheinander ``schreiber`` antwortet."""
    return fall.starte(_antwort(), schreiber=schreiber, pruefer=pruefer)


def _answer(fall, *antworten):
    """Antwort des Menschen: je Eintrag ``(Nummer, Text)``."""
    return fall.rufe(
        "resume", "lauf", "--answer", json.dumps({
            "event": "answered",
            "answers": [{"number": n, "text": t} for n, t in antworten],
        }),
    )


def _angabe(text):
    return f"{BLOCK}\n\n    {text}"


def _state(status):
    return (status["status"], status["state"])


def test_question_halts_and_shows_questions_numbered_and_literal(fall):
    status = _ask(fall, _frage(FRAGE, ZWEITE))

    assert _state(status) == ("awaiting_input", "question")
    assert status["answers"] == ["answered"]
    meldung = _message(fall)
    assert f"1.\n\n    {FRAGE}\n" in meldung
    assert f"2.\n\n    {ZWEITE}" in meldung
    assert not fall.confirmed_file.exists()
    assert _wege(fall)[-2:] == [
        ("brief", "question", "question_check"),
        ("question_check", "ask_human", "question"),
    ]


def test_answer_is_stored_as_confirmed_text(fall):
    _ask(fall, _frage(FRAGE, ZWEITE), _brief(ERSTER_BRIEF))

    _answer(fall, (2, ANTWORT))

    assert _entries(fall) == [{"text": ANTWORT}]


def test_writer_is_called_again_and_sees_answer_as_confirmed(fall):
    status = _ask(fall, _frage(FRAGE), _brief(ERSTER_BRIEF))
    aufrufe = status["usage"]["calls"]

    status = _answer(fall, (1, ANTWORT))

    ersterbrief, zweiter = fall.uebergaben(SCHREIBER_TEXT)
    assert BLOCK not in ersterbrief
    assert _angabe(ANTWORT) in zweiter
    # Nach der Antwort: Schreiber, Prüfer, Brief-Leser, Leser ohne Vorwissen.
    assert status["usage"]["calls"] == aufrufe + 4
    wege = _wege(fall)
    assert ("question", "answered", "answering") in wege
    assert ("answering", "done", "brief") in wege


def test_second_handoff_shows_question_with_answer_and_free_count(fall):
    _ask(fall, _frage(FRAGE, ZWEITE), _brief(ERSTER_BRIEF))

    _answer(fall, (2, ANTWORT))

    erster, zweiter = fall.uebergaben(SCHREIBER_TEXT)
    assert "Noch freie Fragen in diesem Lauf: 3." in erster
    assert f"Frage 1:\n\n    {FRAGE}\n\nnicht beantwortet: nimm nichts an" in zweiter
    assert f"Frage 2:\n\n    {ZWEITE}\n\nAntwort:\n\n    {ANTWORT}" in zweiter
    assert f"Noch freie Fragen in diesem Lauf: {MAX_QUESTIONS - 2}." in zweiter


def test_reviewer_of_same_round_sees_answer_as_confirmed(fall):
    _ask(fall, _frage(FRAGE), _brief(ERSTER_BRIEF))

    status = _answer(fall, (1, ANTWORT))

    assert _state(status) == ("awaiting_input", "freigabe")
    [pruefer] = fall.uebergaben(PRUEFER_TEXT)
    assert _angabe(ANTWORT) in pruefer
    assert (fall.ausgabe / "anschreiben.md").exists()


def test_unanswered_question_is_not_stored_and_marked_unanswered(fall):
    _ask(fall, _frage(FRAGE), _brief(ERSTER_BRIEF))

    status = _answer(fall)

    assert _state(status) == ("awaiting_input", "freigabe")
    assert not fall.confirmed_file.exists()
    zweiter = fall.uebergaben(SCHREIBER_TEXT)[1]
    assert f"Frage 1:\n\n    {FRAGE}\n\nnicht beantwortet: nimm nichts an" in zweiter
    assert BLOCK not in zweiter
    assert "Antwort:" not in zweiter


def test_run_without_question_takes_the_same_states_as_before(fall):
    status = fall.starte(_antwort())

    assert _state(status) == ("awaiting_input", "freigabe")
    assert [ziel for _, _, ziel in _wege(fall)] == [
        "auswahl", "auswahl_ablage", "question_gate", "pre_questions",
        "suggestion_check", "pre_question", "pre_answering", "brief", "brief_ablage", "pruefung",
        "auswertung", "letter_gate", "letter_check", "letter_check_result",
        "blind_read", "blind_result", "open_findings", "freigabe",
    ]


def test_over_limit_returns_to_writer_with_finding_and_does_not_halt(fall):
    fragen = [f"Frage {n}?" for n in range(MAX_QUESTIONS + 1)]

    status = _ask(fall, _frage(*fragen), _brief(ERSTER_BRIEF))

    assert _state(status) == ("awaiting_input", "freigabe")
    assert ("question_check", "limit_reached", "brief") in _wege(fall)
    assert all(
        zustand != "question" for _, _, zustand in _wege(fall)
    )
    zweiter = fall.uebergaben(SCHREIBER_TEXT)[1]
    assert (
        f"- Du hast {MAX_QUESTIONS + 1} Frage(n) gestellt, im Lauf sind aber "
        f"nur noch {MAX_QUESTIONS} Frage(n) frei."
    ) in zweiter
    assert f"Noch freie Fragen in diesem Lauf: {MAX_QUESTIONS}." in zweiter


BEFUND_HOECHSTZAHL = "## Befund zu deinen Fragen"


def test_letter_after_limit_clears_finding_for_later_writer_rounds(fall):
    fragen = [f"Frage {n}?" for n in range(MAX_QUESTIONS + 1)]
    fehlerhaft = _brief({"unbekannter_platz": "Text."})

    status = _ask(
        fall, _frage(*fragen), fehlerhaft, _brief(ERSTER_BRIEF),
    )

    assert _state(status) == ("awaiting_input", "freigabe")
    zweiter, dritter = fall.uebergaben(SCHREIBER_TEXT)[1:]
    assert BEFUND_HOECHSTZAHL in zweiter
    # Der Brief der zweiten Übergabe hatte einen Befund der Ablage: Die
    # dritte Übergabe zeigt ihn, aber nicht mehr den erledigten zur Höchstzahl.
    assert "## Befunde zum letzten Brief" in dritter
    assert BEFUND_HOECHSTZAHL not in dritter


def test_finding_is_gone_after_change_request_at_approval(fall):
    fragen = [f"Frage {n}?" for n in range(MAX_QUESTIONS + 1)]
    fall.starte(
        _antwort(), _antwort(), pruefer=(OHNE_BEFUND, OHNE_BEFUND),
        schreiber=(_frage(*fragen), _brief(ERSTER_BRIEF),
                   _brief(ERSTER_BRIEF)),
    )

    status = fall.rufe(
        "resume", "lauf", "--answer",
        json.dumps({"event": "aendern", "hinweis": "Kürzer."}),
    )

    assert _state(status) == ("awaiting_input", "freigabe")
    uebergaben = fall.uebergaben(SCHREIBER_TEXT)
    assert len(uebergaben) == 3
    assert BEFUND_HOECHSTZAHL in uebergaben[1]
    assert "Kürzer." in uebergaben[2]
    assert BEFUND_HOECHSTZAHL not in uebergaben[2]


def test_limit_counts_over_all_rounds_of_the_run(fall):
    erste = _frage(*[f"Frage {n}?" for n in range(MAX_QUESTIONS - 1)])
    _ask(fall, erste, _frage("Eine zu viel?", "Und noch eine?"),
         _brief(ERSTER_BRIEF))

    status = _answer(fall, (1, ANTWORT))

    assert _state(status) == ("awaiting_input", "freigabe")
    assert ("question_check", "limit_reached", "brief") in _wege(fall)
    dritter = fall.uebergaben(SCHREIBER_TEXT)[2]
    assert "im Lauf sind aber nur noch 1 Frage(n) frei." in dritter
    assert _entries(fall) == [{"text": ANTWORT}]


@pytest.mark.parametrize(
    ("antworten", "meldung"),
    [
        ([(3, ANTWORT)], "- Die Nummer 3 gibt es nicht"),
        ([(1, ANTWORT), (3, "Noch.")], "- Die Nummer 3 gibt es nicht"),
        ([(1, ANTWORT), (1, "Anders.")], "- Die Nummer 1 steht mehrfach"),
    ],
    ids=["unbekannt", "mit-gültiger", "doppelt"],
)
def test_invalid_number_writes_nothing_and_asks_again(
    fall, antworten, meldung,
):
    _ask(fall, _frage(FRAGE), _brief(ERSTER_BRIEF))

    status = _answer(fall, *antworten)

    assert _state(status) == ("awaiting_input", "question")
    nachricht = _message(fall)
    assert meldung in nachricht
    assert f"1.\n\n    {FRAGE}" in nachricht
    assert not fall.confirmed_file.parent.exists()
    assert _answer(fall, (1, ANTWORT))["state"] == "freigabe"
    assert _entries(fall) == [{"text": ANTWORT}]


def _resume(fall, antwort):
    """``resume`` mit beliebigem Exitcode."""
    return subprocess.run(
        ["ki-dev", "-f", str(ABLAUF), "resume", "lauf",
         "--answer", json.dumps(antwort), "--runs-dir", str(fall.laeufe)],
        cwd=fall.ordner, env=fall.env, capture_output=True, text=True,
        check=False, timeout=120,
    )


def test_integral_float_number_writes_nothing_and_run_stays(fall):
    _ask(fall, _frage(FRAGE), _brief(ERSTER_BRIEF))

    # Je nach Stand weist schon ki-dev die Nummer ab oder erst das Paket.
    _resume(fall, _gut(number=1.0))

    assert _state(fall.rufe("status", "lauf")) == ("awaiting_input", "question")
    assert not fall.confirmed_file.parent.exists()
    assert _answer(fall, (1, ANTWORT))["state"] == "freigabe"
    assert _entries(fall) == [{"text": ANTWORT}]


def _reject(fall, antwort):
    ergebnis = _resume(fall, antwort)
    assert ergebnis.returncode != 0
    assert "answers" in ergebnis.stdout + ergebnis.stderr


def _gut(**eintrag):
    return {"event": "answered", "answers": [{"number": 1, "text": "Ja.", **eintrag}]}


@pytest.mark.parametrize(
    "antwort",
    [{"event": "answered"},
     _gut(number=0), _gut(number=1.5), _gut(number="1"), _gut(text=""),
     _gut(text="  "), _gut(extra=1),
     {"event": "answered", "answers": [{"number": 1}]},
     {"event": "answered", "answers": 1}],
    ids=["ohne", "null", "bruch", "text", "leer", "leerraum", "unbekannt",
         "ohne-text", "keine-liste"],
)
def test_invalid_answer_is_rejected_and_run_stays(fall, antwort):
    aufrufe = _ask(fall, _frage(FRAGE), _brief(ERSTER_BRIEF))["usage"]["calls"]

    _reject(fall, antwort)

    assert not fall.confirmed_file.exists()
    status = _answer(fall, (1, ANTWORT))
    assert status["state"] == "freigabe"
    assert status["usage"]["calls"] == aufrufe + 4


GEHEIM = "Geheimer Eintrag."


@pytest.mark.parametrize(
    ("inhalt", "feldpfad"),
    [
        ([{"text": ""}], "confirmed.0.text"),
        ([{"txt": GEHEIM}], "confirmed.0.text: fehlt"),
        ({"text": GEHEIM}, "confirmed: Liste erwartet"),
    ],
)
def test_invalid_file_aborts_and_stays_unchanged(fall, inhalt, feldpfad):
    _ask(fall, _frage(FRAGE), _brief(ERSTER_BRIEF))
    fall.confirmed_file.parent.mkdir()
    fall.confirmed_file.write_text(yaml.safe_dump(inhalt), "utf-8")
    vorher = fall.confirmed_file.read_bytes()

    status = _answer(fall, (1, ANTWORT))

    meldung = json.dumps(status, ensure_ascii=False)
    assert status["status"] != "awaiting_input"
    assert str(fall.confirmed_file) in meldung
    assert feldpfad in meldung
    assert GEHEIM not in meldung
    assert ANTWORT not in meldung
    assert fall.confirmed_file.read_bytes() == vorher
    assert [p.name for p in fall.confirmed_file.parent.iterdir()] == [
        fall.confirmed_file.name,
    ]


def _brief_schema():
    ablauf = tomllib.loads(ABLAUF.read_text("utf-8"))
    zustand = next(s for s in ablauf["state"] if s["id"] == "brief")
    felder = zustand["answer_schema"]
    # Wie ki-dev ihn um das Ereignis ergänzt (handoff/package.py).
    return Draft202012Validator({
        **felder, "type": "object",
        "required": ["event", *felder.get("required", [])],
        "additionalProperties": False,
        "properties": {
            "event": {"enum": ["done", "question"]}, **felder["properties"],
        },
    })


_EMAIL = _brief(ERSTER_BRIEF)["email"]
_PLAETZE = {"stelle": "Text."}


@pytest.mark.parametrize(
    ("antwort", "gueltig"),
    [
        ({"event": "question", "questions": [{"text": "Wie?"}]}, True),
        ({"event": "done", "plaetze": _PLAETZE, "email": _EMAIL}, True),
        # Eine Frage überschreibt nie plaetze oder email der Laufdaten.
        ({"event": "question", "questions": [{"text": "Wie?"}],
          "plaetze": _PLAETZE}, False),
        ({"event": "question", "questions": [{"text": "Wie?"}],
          "email": _EMAIL}, False),
        ({"event": "question"}, False),
        ({"event": "question", "questions": []}, False),
        ({"event": "question", "questions": [{"text": " "}]}, False),
        ({"event": "question", "questions": [{"text": "A", "x": 1}]}, False),
        ({"event": "done", "plaetze": _PLAETZE, "email": _EMAIL,
          "questions": [{"text": "Wie?"}]}, False),
        ({"event": "done", "plaetze": _PLAETZE}, False),
        ({"event": "done", "email": _EMAIL}, False),
    ],
    ids=["frage", "brief", "frage-mit-plaetzen", "frage-mit-email",
         "frage-ohne-liste", "leere-liste", "leerer-text", "unbekanntes-feld",
         "brief-mit-fragen", "brief-ohne-email", "brief-ohne-plaetze"],
)
def test_writer_answer_schema_separates_question_and_letter(antwort, gueltig):
    assert _brief_schema().is_valid(antwort) is gueltig


def test_templates_and_readme_describe_questions():
    schreiber = " ".join(SCHREIBER_TEXT.split())
    assert '{"event": "question", "questions": [{"text": "…"}]}' in schreiber
    assert "nimm sie nicht an: Frage den Menschen" in schreiber
    frage = " ".join((VORLAGEN / "question.txt").read_text("utf-8").split())
    assert '{"event": "answered", "answers": [{"number": 1, "text": "…"}]}' in frage
    assert '{"event": "answered", "answers": []}' in frage
    readme = " ".join(doku_text().split())
    assert "**Frage des Schreibers.**" in readme
    assert "`MAX_QUESTIONS` in `bewerbung_ops/questions.py`" in readme
    assert "jede Frage des Schreibers: 1 zusätzlicher Aufruf" in readme
    beispiel = (
        '--answer \'{"event": "answered", "answers": '
        '[{"number": 1, "text": "…"}]}\''
    )
    assert beispiel in readme
