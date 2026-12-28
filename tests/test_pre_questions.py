"""Vorabfragen im Ablauf: Halt vor dem ersten Brief, Antworten, Ablage."""

import json
import re

import pytest
import yaml
from ablauf_beispiele import _aendere, _befund, _wege
from ablauf_hilfen import (
    OHNE_BEFUND,
    SCHREIBER_TEXT,
    VORLAGEN,
    _antwort,
    _ohne_bogen,
)
from projekt_hilfen import (
    BAU,
    FUNDSTELLE,
    NUTZUNG,
    projekt,
    projekt_schreiben,
    verweis,
)
from test_check_only import _starte, _veraltet, _zweiter_bogen
from test_confirmation import _message
from vorab_hilfen import _vorab_antwort

from bewerbung import daten
from bewerbung_ops.pre_questions import question_gate

FRAGEN_TEXT = (VORLAGEN / "pre-questions.txt").read_text("utf-8")
GRUND = "Ich nenne Grund 1."
EINWAND_GRUND = "Ich habe gelernt."
EINWAND = {
    "text": "Wie erklärst du die Lücke?",
    "suggestions": [
        {"text": EINWAND_GRUND, "source": "lebenslauf:kenntnisse"},
        {"text": "Ich war frei tätig.", "source": "lebenslauf:berufserfahrung"},
    ],
}
UNBEKANNT = "lebenslauf:gibt.es.nicht"


def _halt(fall, *fragen):
    """Lauf bis zum Halt der Vorabfragen; ``fragen`` sind die Antworten."""
    antworten = list(fragen) or [_vorab_antwort(fall.ordner, objection=EINWAND)]
    status = fall.starte(_antwort(), vorab=antworten)
    assert (status["status"], status["state"]) == (
        "awaiting_input", "pre_question",
    )
    return status


def _abgelegt(fall):
    datei = fall.ordner.parent / "antworten" / "0001.yaml"
    if not datei.exists():
        return None
    return yaml.safe_load(datei.read_text("utf-8"))


def _schreiber(fall):
    (uebergabe,) = fall.uebergaben(SCHREIBER_TEXT)
    return uebergabe


def test_halts_once_after_selection_before_first_letter(fall):
    status = _halt(fall)

    meldung = _message(fall)
    assert meldung.count("(motivation)") == 1
    assert "Frage 2 (objection)" in meldung
    assert "Frage 3" not in meldung
    assert fall.uebergaben(SCHREIBER_TEXT) == []
    assert _wege(fall)[-4:] == [
        ("auswahl_ablage", "done", "question_gate"),
        ("question_gate", "ask_first", "pre_questions"),
        ("pre_questions", "done", "suggestion_check"),
        ("suggestion_check", "done", "pre_question"),
    ]
    assert status["answers"] == ["answered"]

    status = fall.beantworte_vorab()

    assert status["state"] == "freigabe"
    halte = [w for w in _wege(fall) if w[2] == "pre_question"]
    assert len(halte) == 1


def test_every_suggestion_shows_source_and_value_there(fall):
    _halt(fall)

    meldung = _message(fall)
    lebenslauf = yaml.safe_load(
        (fall.ordner / "lebenslauf.yaml").read_text("utf-8")
    )
    erste = lebenslauf["berufserfahrung"][0]["unternehmen"]
    vorschlaege = re.findall(r"^Vorschlag \d:$", meldung, re.MULTILINE)
    assert len(vorschlaege) == meldung.count("Fundstelle: ") == 4
    assert "Fundstelle: lebenslauf:berufserfahrung\n" in meldung
    assert "Fundstelle: lebenslauf:kenntnisse\n" in meldung
    assert erste in meldung


def test_chosen_suggestions_are_stored_and_reach_writer(fall):
    _halt(fall)

    status = fall.beantworte_vorab(
        {"number": 1, "suggestion": 1}, {"number": 2, "suggestion": 1},
    )

    assert status["state"] == "freigabe"
    assert _abgelegt(fall) == [
        {
            "kind": "motivation", "question": "Warum dieses Unternehmen?",
            "answer": GRUND, "title": None,
        },
        {
            "kind": "objection", "question": EINWAND["text"],
            "answer": EINWAND_GRUND, "title": None,
        },
    ]
    block = _schreiber(fall).partition(
        "## Antworten des Menschen vor dem Schreiben"
    )[2]
    assert f"    {GRUND}" in block
    assert f"    {EINWAND_GRUND}" in block
    assert not fall.confirmed_file.exists()


def test_omitted_motivation_reaches_writer_with_no_reason_rule(fall):
    _halt(fall)

    fall.beantworte_vorab({"number": 2, "suggestion": 1})

    uebergabe = _schreiber(fall)
    assert "weggelassen: Nenne im Brief keinen Grund" in uebergabe
    assert GRUND not in uebergabe
    assert [e["kind"] for e in _abgelegt(fall)] == ["objection"]


def test_later_run_offers_earlier_answer_as_source(fall):
    frueher = "Ich will digitales Lernen verbessern."
    ordner = fall.ordner / "eingabe" / "antworten"
    ordner.mkdir()
    (ordner / "0000.yaml").write_text(
        yaml.safe_dump([{
            "kind": "motivation", "question": "Warum?", "answer": frueher,
            "title": "Lernplattform",
        }]),
        "utf-8",
    )

    _halt(fall, _vorab_antwort(fall.ordner, frueher, "lebenslauf:kenntnisse"))

    (uebergabe,) = fall.uebergaben(FRAGEN_TEXT)
    assert "## Frühere Antworten des Menschen" in uebergabe
    assert "- eingabe/antworten/ (1 Antworten in 1 Dateien, " in uebergabe
    assert frueher not in uebergabe
    assert "Fundstelle: frühere Antwort (Lernplattform)" in _message(fall)


def test_unknown_source_is_retried_and_then_only_it_is_dropped(fall):
    schlecht = _vorab_antwort(fall.ordner, UNBEKANNT, "lebenslauf:kenntnisse")

    _halt(fall, schlecht, schlecht)

    erste, zweite = fall.uebergaben(FRAGEN_TEXT)
    assert UNBEKANNT not in erste
    assert UNBEKANNT in zweite
    assert ("suggestion_check", "rejected", "pre_questions") in _wege(fall)
    meldung = _message(fall)
    assert "Warum dieses Unternehmen?" in meldung
    assert "Ich nenne Grund 1." not in meldung
    assert "Vorschlag 1:\n\n    Ich nenne Grund 2." in meldung


def test_project_passage_is_shown_with_project_place_and_commit(fall):
    projekt_schreiben(fall.ordner, projekt("kiesel"))

    _halt(fall, _vorab_antwort(fall.ordner, verweis(), "lebenslauf:kenntnisse"))

    meldung = _message(fall)
    assert f"Fundstelle: Projekt kiesel, {FUNDSTELLE} (Commit 1a2b3c4)\n" in (
        meldung
    )
    assert NUTZUNG in meldung
    assert BAU in meldung


@pytest.mark.parametrize("source", [
    verweis(fundstelle="README.md:3"), verweis("moos"),
], ids=["fundstelle", "projekt"])
def test_unknown_project_passage_is_reported(fall, source):
    projekt_schreiben(fall.ordner, projekt("kiesel"))
    schlecht = _vorab_antwort(fall.ordner, source, "lebenslauf:kenntnisse")

    _halt(fall, schlecht, _vorab_antwort(fall.ordner))

    zweite = fall.uebergaben(FRAGEN_TEXT)[1]
    assert f"Die source „{source}“" in zweite


@pytest.mark.parametrize("antworten", [
    [{"number": 3, "text": "x"}],
    [{"number": 1, "text": "x"}, {"number": 1, "text": "y"}],
    [{"number": 1, "suggestion": 3}],
], ids=["unbekannt", "doppelt", "unbekannter-vorschlag"])
def test_invalid_number_asks_again_and_writes_nothing(fall, antworten):
    _halt(fall)

    status = fall.beantworte_vorab(*antworten)

    assert status["state"] == "pre_question"
    assert "## Meldung zur letzten Antwort" in _message(fall)
    assert _abgelegt(fall) is None


def test_hint_does_not_ask_again(fall):
    fall.starte(_antwort(), _antwort("Zweite."), pruefer=(OHNE_BEFUND,) * 2)

    status = _aendere(fall, "Kürzer.")

    assert status["state"] == "freigabe"
    assert ("question_gate", "skip_questions", "brief") in _wege(fall)
    assert len(fall.uebergaben(FRAGEN_TEXT)) == 1


def test_corrected_selection_does_not_ask_again(fall):
    status = fall.starte(
        _antwort(), _antwort("Zweite."),
        pruefer=(_befund("auswahl", "Beleg passt nicht."), OHNE_BEFUND),
    )

    assert status["state"] == "freigabe"
    assert ("question_gate", "skip_questions", "brief") in _wege(fall)
    assert len(fall.uebergaben(FRAGEN_TEXT)) == 1


def test_without_letter_there_are_no_questions(fall):
    status = fall.starte(_ohne_bogen(), vorab=False)

    assert status["state"] == "freigabe"
    assert fall.uebergaben(FRAGEN_TEXT) == []


def test_check_only_run_writes_new_letter_without_questions(gross):
    andere = _zweiter_bogen(gross)

    status = _starte(gross, _veraltet(), andere, schreiber=(
        {"event": "done", "plaetze": {"kern": "Neu."},
         "email": {
             "kanal": "ausgeschlossen", "fundstelle": "x", "an": None,
             "kennzahl": None, "stellentitel": None, "betreff": None,
             "text": None,
         }},
    ))

    assert gross.uebergaben(FRAGEN_TEXT) == []
    assert ("question_gate", "skip_questions", "brief") in _wege(gross)
    assert status["state"] != "pre_question"


@pytest.mark.parametrize(("previous", "pre_answers", "event"), [
    (None, [], "ask_first"),
    ({"hinweis": "x"}, [], "ask_first"),
    ({"entry": {"number": "0001"}}, [], "skip_questions"),
    (None, [{"kind": "motivation"}], "skip_questions"),
])
def test_gate(previous, pre_answers, event):
    context = type("Context", (), {
        "inputs": {"previous": previous, "pre_answers": pre_answers},
    })()

    assert question_gate(context) == {"event": event}


def test_start_copies_earlier_answers_and_names_file(tmp_path):
    ordner, ziel = tmp_path / "daten", tmp_path / "arbeit"
    (ordner / "antworten").mkdir(parents=True)
    ziel.mkdir()
    (ordner / "antworten" / "0001.yaml").write_text("[]\n", "utf-8")
    for name in ("stelle.md", "lebenslauf.yaml", "anschreiben.md"):
        (ordner / name).write_text("x: 1\n", "utf-8")

    quellen = daten.eingaben_pruefen(ordner / "stelle.md", ordner)
    daten.eingaben_kopieren(quellen, ziel)
    daten.bewerbung_schreiben(
        {}, "Titel", ziel, 1, ordner / "confirmed" / "0002.yaml",
        reader_rounds=1, answers_file=ordner / "antworten" / "0002.yaml",
    )

    assert (ziel / "eingabe" / "antworten" / "0001.yaml").is_file()
    ablauf = json.loads((ziel / "eingabe" / "ablauf.json").read_text("utf-8"))
    assert ablauf["answers_file"] == str(ordner / "antworten" / "0002.yaml")
