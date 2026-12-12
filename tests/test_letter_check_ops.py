"""Fragenliste zum Brief: Leser und Op direkt aufgerufen, ohne ki-dev-Lauf."""

from types import SimpleNamespace

import pytest
import yaml

from bewerbung_ops import evaluate_letter_check
from bewerbung_ops.letter_check import QUESTIONS_FILE, read_letter_questions

PLAETZE = {
    "einleitung": "Ich leite   seit 2019 mehrere Teams.\nDas gefällt mir.",
    "schluss": "Deshalb bewerbe ich mich bei Ihnen.",
}
IDS = [
    "own_reason", "key_requirements", "repeated", "retells_posting",
    "empty_phrase", "understated",
]


def _antworten(**abweichend):
    """Keine Alarme: ``no`` bei repeated-Fragen, ``yes`` bei den anderen."""
    standard = {
        "own_reason": "yes", "key_requirements": "yes", "repeated": "no",
        "retells_posting": "no", "empty_phrase": "no", "understated": "no",
    }
    standard.update(abweichend)
    return [
        {"id": i, "answer": a, "quote": "Das gefällt mir." if a == "yes" else ""}
        for i, a in standard.items()
    ]


def _lauf(antworten, runden=0, runde=0, bogen="de/web", plaetze=PLAETZE):
    return evaluate_letter_check(SimpleNamespace(inputs={
        "letter_answers": antworten, "plaetze": plaetze, "bogen": bogen,
        "runde": runde, "korrekturrunden": 2, "letter_check_rounds": runden,
    }))


def _liste(tmp_path, daten):
    datei = tmp_path / "fragen.yaml"
    datei.write_text(yaml.safe_dump(daten, allow_unicode=True), "utf-8")
    return datei


def _frage(**felder):
    return {
        "id": "a", "question": "Frage?", "alarm_on": "yes", "finding": "Tu.",
        **felder,
    }


def test_package_list_has_the_six_questions():
    fragen = read_letter_questions(QUESTIONS_FILE)

    assert [f["id"] for f in fragen] == IDS
    assert [f["alarm_on"] for f in fragen] == [
        "no", "no", "yes", "yes", "yes", "yes",
    ]


def test_first_round_alarm_gives_findings_and_route_event():
    antworten = _antworten(
        own_reason="no", repeated="yes", empty_phrase="yes",
    )
    antworten[2]["quote"] = "Ich leite seit 2019 mehrere Teams."
    antworten[4]["quote"] = "Deshalb bewerbe ich mich bei Ihnen."

    ergebnis = _lauf(antworten)

    assert ergebnis["event"] == "ueberarbeiten"
    assert ergebnis["runde"] == 1
    assert ergebnis["letter_check_rounds"] == 1
    assert ergebnis["letter_notes"] == []
    assert ergebnis["auswahl_befunde"] == []
    befunde = ergebnis["brief_befunde"]
    assert len(befunde) == 3
    assert "eigenen Grund" in befunde[0]
    assert "Fundstelle" not in befunde[0]
    assert "„Ich leite seit 2019 mehrere Teams.“" in befunde[1]
    assert "„Deshalb bewerbe ich mich bei Ihnen.“" in befunde[2]


def test_first_round_alarm_after_correction_rounds_goes_to_corrector():
    ergebnis = _lauf(_antworten(own_reason="no"), runde=2)

    assert ergebnis["event"] == "nachbessern"
    assert ergebnis["runde"] == 3


def test_second_round_alarm_is_ok_and_only_a_note():
    ergebnis = _lauf(_antworten(own_reason="no"), runden=1, runde=1)

    assert ergebnis["event"] == "ok"
    assert ergebnis["brief_befunde"] == []
    assert ergebnis["runde"] == 1
    assert ergebnis["letter_check_rounds"] == 1
    assert len(ergebnis["letter_notes"]) == 1
    assert "eigenen Grund" in ergebnis["letter_notes"][0]


def test_without_alarm_event_is_ok_and_notes_are_empty():
    ergebnis = _lauf(_antworten())

    assert ergebnis == {
        "event": "ok", "auswahl_befunde": [], "brief_befunde": [],
        "runde": 0, "letter_check_rounds": 0, "letter_notes": [],
    }


@pytest.mark.parametrize("quote", ["", "   ", "steht nirgends im Brief"])
def test_yes_without_valid_quote_counts_as_no(quote):
    antworten = _antworten(repeated="yes", own_reason="yes")
    for antwort in antworten:
        if antwort["id"] in ("repeated", "own_reason"):
            antwort["quote"] = quote

    ergebnis = _lauf(antworten)

    # repeated: yes -> no, kein Alarm; own_reason: yes -> no, Alarm.
    assert len(ergebnis["brief_befunde"]) == 1
    assert "eigenen Grund" in ergebnis["brief_befunde"][0]


def test_quote_within_one_place_matches_across_whitespace():
    antworten = _antworten(repeated="yes")
    antworten[2]["quote"] = "seit 2019  mehrere\nTeams"

    ergebnis = _lauf(antworten)

    assert len(ergebnis["brief_befunde"]) == 1
    assert "Fundstelle: „seit 2019 mehrere Teams“" in (
        ergebnis["brief_befunde"][0]
    )


def test_quote_across_two_places_counts_as_no():
    antworten = _antworten(repeated="yes")
    antworten[2]["quote"] = "Das gefällt mir. Deshalb bewerbe ich mich"

    assert _lauf(antworten)["brief_befunde"] == []


def test_missing_answer_counts_as_no():
    antworten = [a for a in _antworten() if a["id"] != "own_reason"]

    ergebnis = _lauf(antworten)

    assert len(ergebnis["brief_befunde"]) == 1
    assert "eigenen Grund" in ergebnis["brief_befunde"][0]


def test_unknown_id_changes_nothing():
    antworten = [
        *_antworten(), {"id": "unbekannt", "answer": "yes", "quote": "x"},
    ]

    assert _lauf(antworten) == _lauf(_antworten())


def test_duplicate_id_first_answer_counts():
    erste_no = [
        *_antworten(), {"id": "own_reason", "answer": "yes", "quote": "Das"},
    ]
    erste_yes = _antworten(own_reason="yes")
    erste_yes.append({"id": "own_reason", "answer": "no", "quote": ""})
    erste_no[0] = {"id": "own_reason", "answer": "no", "quote": ""}

    assert len(_lauf(erste_no)["brief_befunde"]) == 1
    assert _lauf(erste_yes)["brief_befunde"] == []


def test_reader_rejects_duplicate_id(tmp_path):
    datei = _liste(tmp_path, [_frage(), _frage()])

    with pytest.raises(ValueError) as fehler:
        read_letter_questions(datei)

    assert str(fehler.value) == (
        "fragen.yaml: letter_questions.1.id: doppelte id"
    )


@pytest.mark.parametrize(
    ("feld", "wert", "pfad"),
    [("question", "", "letter_questions.0.question"),
     ("finding", "", "letter_questions.0.finding"),
     ("alarm_on", True, "letter_questions.0.alarm_on"),
     ("alarm_on", "maybe", "letter_questions.0.alarm_on")],
)
def test_reader_rejects_invalid_values_with_file_and_path(
    tmp_path, feld, wert, pfad
):
    datei = _liste(tmp_path, [_frage(**{feld: wert})])

    with pytest.raises(ValueError) as fehler:
        read_letter_questions(datei)

    assert str(fehler.value).startswith(f"fragen.yaml: {pfad}: ")
    assert "maybe" not in str(fehler.value)


def test_reader_rejects_unknown_and_missing_fields(tmp_path):
    datei = _liste(tmp_path, [{**_frage(), "extra": 1}])
    with pytest.raises(ValueError, match=r"fragen.yaml: .*\.0\.extra: unbekannt"):
        read_letter_questions(datei)

    ohne = _frage()
    del ohne["finding"]
    datei = _liste(tmp_path, [ohne])
    with pytest.raises(ValueError, match=r"letter_questions\.0\.finding: fehlt"):
        read_letter_questions(datei)


def test_reader_rejects_broken_yaml_without_content(tmp_path):
    datei = tmp_path / "fragen.yaml"
    datei.write_text("- id: [geheim", "utf-8")

    with pytest.raises(ValueError) as fehler:
        read_letter_questions(datei)

    assert str(fehler.value) == "fragen.yaml ist kein gültiges YAML"
