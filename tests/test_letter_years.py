"""Nach dem HR-Leser fällt keine Jahreszahl aus dem Brief."""

from types import SimpleNamespace

import pytest

from bewerbung_ops import anwenden

PLAETZE = {
    "a": "Von 2015 bis 2017 baute ich Dienste. Ich mag Python.",
    "b": "Seit 2017 prüfe ich Geräte.",
}
EINWAND = {"text": "Das liegt lange zurück.", "quotes": ["Von 2015 bis 2017"],
           "kind": "doubt"}
BEFUND = "Einwand 1 eines HR-Lesers: Das liegt lange zurück."
GEWICHT = "Einwand 1 (Gewicht) eines HR-Lesers: Ohne Gewicht."


def _runde(ersetzungen, befund=BEFUND, **daten):
    return anwenden(SimpleNamespace(inputs={
        "plaetze": PLAETZE, "email": None, "email_neu": None, "kept": [],
        "ersetzungen": [{"alt": a, "neu": n} for a, n in ersetzungen],
        "runde": 1, "korrekturrunden": 1, "brief_befunde": [befund],
        "reader_findings": [befund], "blind_objections": [EINWAND],
        "kept_objections": [], "pre_answers": [], "protected_findings": [],
        "checker_findings": [], "letter_changes": [],
        "after_letter_hint": False, "hinweise": [], "earlier_hints": [],
        **daten,
    }))


@pytest.mark.parametrize("befund", [BEFUND, GEWICHT])
@pytest.mark.parametrize("ersetzung", [
    ("Von 2015 bis 2017 baute ich Dienste.", "Ich baute Dienste."),
    ("Von 2015 bis 2017 baute ich Dienste. ", ""),
])
def test_replacement_that_drops_a_year_is_an_open_finding(befund, ersetzung):
    ergebnis = _runde([ersetzung, ("Geräte.", "Teile.")], befund)

    assert ergebnis["event"] == "done"
    assert ergebnis["plaetze"] == {**PLAETZE, "b": "Seit 2017 prüfe ich Teile."}
    (fund,) = ergebnis["protected_findings"]
    assert fund["text"].startswith("Ersetzung 1 ist nicht angewandt")
    # 2017 steht noch im anderen Platz.
    assert "fehlt im Brief die Jahreszahl 2015;" in fund["text"]
    assert fund["quotes"] == ["Von 2015 bis 2017 baute ich Dienste."]


@pytest.mark.parametrize("ersetzungen", [
    [("Von 2015 bis 2017 baute", "Ab 2015 baute")],
    [("Von 2015 bis 2017 baute", "Früher baute"),
     ("Seit 2017", "Nach Diensten ab 2015 und seit 2017")],
    [("Seit 2017", "Nach Diensten ab 2015 und seit 2017"),
     ("Von 2015 bis 2017 baute", "Früher baute")],
], ids=["anderer-platz", "erst-weg-dann-da", "erst-da-dann-weg"])
def test_a_year_may_move_within_the_letter(ersetzungen):
    ergebnis = _runde(ersetzungen)

    assert ergebnis["protected_findings"] == []
    assert len(ergebnis["letter_changes"]) == len(ersetzungen)


def test_a_move_whose_second_half_is_blocked_keeps_the_year():
    ergebnis = _runde(
        [("Von 2015 bis 2017 baute", "Früher baute"),
         ("Ich mag Python.", "Ab 2015 mochte ich Python.")],
        hinweise=["Ich mag Python."],
    )

    assert ergebnis["plaetze"] == PLAETZE
    assert len(ergebnis["protected_findings"]) == 2


@pytest.mark.parametrize("neu", ["Ab 15000 Teilen", "Seit 2017"])
def test_other_numbers_are_no_years(neu):
    plaetze = {"a": "Über 120155 Teile und 2150 Geräte seit 2017."}

    ergebnis = _runde([(plaetze["a"], f"{neu} seit 2017.")], plaetze=plaetze)

    assert ergebnis["protected_findings"] == []


@pytest.mark.parametrize("alarme", [
    [], [{"text": "„2015“ ist falsch.", "quote": "2015"}],
], ids=["pruefer", "fragenliste"])
def test_other_rounds_may_delete_a_wrong_year(alarme):
    befund = "„2015“ ist falsch."

    ergebnis = _runde(
        [("Von 2015 bis 2017", "Bis 2017")], befund,
        reader_findings=[], blind_objections=[], checker_findings=alarme,
    )

    assert "2015" not in ergebnis["plaetze"]["a"]
    assert ergebnis["protected_findings"] == []
