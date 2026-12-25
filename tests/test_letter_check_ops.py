"""Fragenliste zum Brief: Leser und Op direkt aufgerufen, ohne ki-dev-Lauf."""

from types import SimpleNamespace

import pytest
import yaml

from bewerbung_ops import evaluate_letter_check
from bewerbung_ops.confirmed_text import NO_DELETION, REWORD_ONLY
from bewerbung_ops.letter_check import QUESTIONS_FILE, read_letter_questions

PLAETZE = {
    "einleitung": "Ich leite   seit 2019 mehrere Teams.\nDas gefällt mir.",
    "schluss": "Deshalb bewerbe ich mich bei Ihnen.",
}
FASSUNG = {
    "berufserfahrung": [{"punkte": ["Webdienste in Python entwickelt"]}],
}
IDS = ["key_requirements", "same_facts", "career_question", "plausible"]
NUR_FASSUNG = "Webdienste in Python entwickelt"


def _antworten(**abweichend):
    """Keine Alarme: ``yes`` bei key_requirements, ``no`` bei den anderen."""
    standard = {
        "key_requirements": "yes", "same_facts": "no",
        "career_question": "no", "plausible": "no",
    }
    standard.update(abweichend)
    return [
        {"id": i, "answer": a, "quote": "Das gefällt mir." if a == "yes" else ""}
        for i, a in standard.items()
    ]


def _zitat(antworten, frage, text):
    """Die Antwort zu ``frage`` mit dem Zitat ``text``."""
    (antwort,) = (a for a in antworten if a["id"] == frage)
    antwort["quote"] = text
    return antworten


def _lauf(
    antworten, runden=0, runde=0, bogen="de/web", plaetze=PLAETZE,
    fassung=FASSUNG, **eingaben,
):
    return evaluate_letter_check(SimpleNamespace(inputs={
        "letter_answers": antworten, "plaetze": plaetze, "fassung": fassung,
        "bogen": bogen, "runde": runde, "korrekturrunden": 2,
        "letter_check_rounds": runden, "sent_to_correction": [],
        "letter_alarms": [], "earlier_findings": [], "pre_answers": [],
        "hinweise": [], "earlier_hints": [],
        "after_letter_hint": False, **eingaben,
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


def test_package_list_has_the_four_questions():
    fragen = read_letter_questions(QUESTIONS_FILE)

    assert [f["id"] for f in fragen] == IDS
    assert [f["alarm_on"] for f in fragen] == ["no", "yes", "yes", "yes"]


def test_alarm_on_confirmed_text_goes_to_correction_with_a_mark():
    antworten = _antworten(
        key_requirements="no", same_facts="yes", plausible="yes",
    )
    _zitat(antworten, "same_facts", "Ich leite seit 2019 mehrere Teams.")
    _zitat(antworten, "plausible", "Deshalb bewerbe ich mich bei Ihnen.")
    bestaetigt = [{
        "kind": "motivation", "question": "Warum?", "confirmed": True,
        "answer": "Ich leite seit 2019 mehrere Teams. Das gefällt mir.",
    }]

    ergebnis = _lauf(antworten, pre_answers=bestaetigt)

    assert ergebnis["event"] == "ueberarbeiten"
    assert len(ergebnis["brief_befunde"]) == 3
    assert [REWORD_ONLY in b for b in ergebnis["brief_befunde"]] == [
        False, True, False,
    ]
    assert ergebnis["checker_findings"][1] == {
        "text": ergebnis["brief_befunde"][1],
        "quote": "Ich leite seit 2019 mehrere Teams.",
    }


def test_after_letter_hint_alarms_go_to_one_correction():
    antworten = _antworten(key_requirements="no", plausible="yes")
    _zitat(antworten, "plausible", "Deshalb bewerbe ich mich bei Ihnen.")

    ergebnis = _lauf(antworten, after_letter_hint=True)

    assert ergebnis["event"] == "ueberarbeiten"
    assert len(ergebnis["brief_befunde"]) == 2
    assert all(b.endswith(NO_DELETION) for b in ergebnis["brief_befunde"])
    assert ergebnis["letter_check_rounds"] == 1

    zweite = _lauf(antworten, runden=1, after_letter_hint=True)

    assert (zweite["event"], zweite["brief_befunde"]) == ("ok", [])
    assert len(zweite["letter_alarms"]) == 2
    assert not any(NO_DELETION in a["text"] for a in zweite["letter_alarms"])


def test_first_round_alarm_gives_findings_and_route_event():
    antworten = _antworten(
        key_requirements="no", same_facts="yes", plausible="yes",
    )
    _zitat(antworten, "same_facts", "Ich leite seit 2019 mehrere Teams.")
    _zitat(antworten, "plausible", "Deshalb bewerbe ich mich bei Ihnen.")

    ergebnis = _lauf(antworten)

    assert ergebnis["event"] == "ueberarbeiten"
    assert ergebnis["runde"] == 1
    assert ergebnis["letter_check_rounds"] == 1
    assert ergebnis["letter_notes"] == []
    assert ergebnis["auswahl_befunde"] == []
    befunde = ergebnis["brief_befunde"]
    assert len(befunde) == 3
    assert "Nachweis aus dem Lebenslauf" in befunde[0]
    assert "Fundstelle" not in befunde[0]
    assert "Fundstelle im Brief: „Ich leite seit 2019 mehrere Teams.“" in (
        befunde[1]
    )
    assert "Fundstelle im Brief: „Deshalb bewerbe ich mich bei Ihnen.“" in (
        befunde[2]
    )


def test_first_round_alarm_after_correction_rounds_goes_to_the_writer():
    ergebnis = _lauf(_antworten(key_requirements="no"), runde=2)

    assert ergebnis["event"] == "ueberarbeiten"
    assert ergebnis["runde"] == 3


def test_second_round_alarm_is_ok_and_only_a_note():
    ergebnis = _lauf(_antworten(key_requirements="no"), runden=1, runde=1)

    assert ergebnis["event"] == "ok"
    assert ergebnis["brief_befunde"] == []
    assert ergebnis["runde"] == 1
    assert ergebnis["letter_check_rounds"] == 1
    assert len(ergebnis["letter_notes"]) == 1
    assert "Nachweis aus dem Lebenslauf" in ergebnis["letter_notes"][0]


def test_without_alarm_event_is_ok_and_notes_are_empty():
    ergebnis = _lauf(_antworten())

    assert ergebnis == {
        "event": "ok", "auswahl_befunde": [], "brief_befunde": [],
        "runde": 0, "letter_check_rounds": 0, "letter_notes": [],
        "letter_alarms": [], "sent_to_correction": [],
        "earlier_findings": [], "checker_findings": [],
    }


@pytest.mark.parametrize("quote", ["", "   ", "steht nirgends im Brief"])
def test_yes_without_valid_quote_counts_as_no(quote):
    antworten = _antworten(same_facts="yes", key_requirements="yes")
    _zitat(antworten, "same_facts", quote)
    _zitat(antworten, "key_requirements", quote)

    ergebnis = _lauf(antworten)

    # same_facts: yes -> no, kein Alarm; key_requirements: yes -> no, Alarm.
    assert len(ergebnis["brief_befunde"]) == 1
    assert "Nachweis aus dem Lebenslauf" in ergebnis["brief_befunde"][0]


def test_quote_within_one_place_matches_across_whitespace():
    antworten = _antworten(same_facts="yes")
    _zitat(antworten, "same_facts", "seit 2019  mehrere\nTeams")

    ergebnis = _lauf(antworten)

    assert len(ergebnis["brief_befunde"]) == 1
    assert "Fundstelle im Brief: „seit 2019 mehrere Teams“" in (
        ergebnis["brief_befunde"][0]
    )


def test_quote_across_two_places_counts_as_no():
    antworten = _antworten(same_facts="yes")
    _zitat(antworten, "same_facts", "Das gefällt mir. Deshalb bewerbe ich mich")

    assert _lauf(antworten)["brief_befunde"] == []


def test_quote_from_resume_gives_finding_that_changes_the_letter():
    antworten = _antworten(same_facts="yes")
    _zitat(antworten, "same_facts", NUR_FASSUNG)

    (befund,) = _lauf(antworten)["brief_befunde"]

    assert f"Fundstelle im Lebenslauf: „{NUR_FASSUNG}“" in befund
    assert "ändere den Brief, nicht den Lebenslauf" in befund
    assert "Fundstelle im Brief" not in befund


def test_quote_from_place_gives_finding_from_the_letter():
    antworten = _antworten(same_facts="yes")
    _zitat(antworten, "same_facts", "Das gefällt mir.")

    (befund,) = _lauf(antworten)["brief_befunde"]

    assert "Fundstelle im Brief: „Das gefällt mir.“" in befund
    assert "Fundstelle im Lebenslauf" not in befund


def test_quote_in_place_and_resume_counts_as_letter():
    antworten = _antworten(same_facts="yes")
    _zitat(antworten, "same_facts", "Das gefällt mir.")
    fassung = {"motivation": "Das gefällt mir."}

    (befund,) = _lauf(antworten, fassung=fassung)["brief_befunde"]

    assert "Fundstelle im Brief: „Das gefällt mir.“" in befund
    assert "Fundstelle im Lebenslauf" not in befund


def test_quote_in_neither_place_nor_resume_counts_as_no():
    antworten = _antworten(same_facts="yes")
    _zitat(antworten, "same_facts", "Das steht nirgends.")

    assert _lauf(antworten)["brief_befunde"] == []


def test_yes_that_lifts_an_alarm_needs_a_quote_from_a_place():
    antworten = _antworten(key_requirements="yes")
    _zitat(antworten, "key_requirements", NUR_FASSUNG)

    (befund,) = _lauf(antworten)["brief_befunde"]

    assert "Nachweis aus dem Lebenslauf" in befund
    assert "Fundstelle" not in befund
    assert _lauf(_antworten())["brief_befunde"] == []


def test_missing_answer_counts_as_no():
    antworten = [a for a in _antworten() if a["id"] != "key_requirements"]

    ergebnis = _lauf(antworten)

    assert len(ergebnis["brief_befunde"]) == 1
    assert "Nachweis aus dem Lebenslauf" in ergebnis["brief_befunde"][0]


def test_unknown_id_changes_nothing():
    antworten = [
        *_antworten(), {"id": "unbekannt", "answer": "yes", "quote": "x"},
    ]

    assert _lauf(antworten) == _lauf(_antworten())


def test_duplicate_id_first_answer_counts():
    erste_no = [
        *_antworten(),
        {"id": "key_requirements", "answer": "yes", "quote": "Das"},
    ]
    erste_yes = _antworten(key_requirements="yes")
    erste_yes.append({"id": "key_requirements", "answer": "no", "quote": ""})
    erste_no[0] = {"id": "key_requirements", "answer": "no", "quote": ""}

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


def test_reader_rejects_five_questions_without_values(tmp_path):
    fragen = [_frage(id=f"frage_{n}", question=f"Wert {n}?") for n in range(5)]
    datei = _liste(tmp_path, fragen)

    with pytest.raises(ValueError) as fehler:
        read_letter_questions(datei)

    assert str(fehler.value) == "fragen.yaml: letter_questions: höchstens 4 Fragen"


def test_reader_accepts_four_questions(tmp_path):
    fragen = [_frage(id=f"frage_{n}") for n in range(4)]

    assert len(read_letter_questions(_liste(tmp_path, fragen))) == 4


def test_second_pass_archives_the_alarms_of_the_first():
    antworten = _antworten(same_facts="yes")
    _zitat(antworten, "same_facts", "Das gefällt mir.")
    erste = _lauf(antworten, runden=1)
    assert erste["letter_alarms"]

    zweite = evaluate_letter_check(SimpleNamespace(inputs={
        "letter_answers": _antworten(), "plaetze": PLAETZE,
        "fassung": FASSUNG, "bogen": "de/web", "runde": 0,
        "korrekturrunden": 2, "letter_check_rounds": 1,
        "sent_to_correction": [], "letter_alarms": erste["letter_alarms"],
        "hinweise": [], "earlier_hints": [],
        "earlier_findings": [], "pre_answers": [], "after_letter_hint": False,
    }))

    assert zweite["letter_alarms"] == []
    assert [f["text"] for f in zweite["earlier_findings"]] == [
        a["text"] for a in erste["letter_alarms"]
    ]
