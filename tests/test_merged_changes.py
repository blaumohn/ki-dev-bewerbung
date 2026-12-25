"""Die Freigabe nennt jede Ersetzung, mehrere an einem Satz als eine."""

import pytest
from ablauf_beispiele import ERSTER_BRIEF, UNBELEGT, _befund, _ersetzung
from ablauf_hilfen import OHNE_BEFUND, _antwort
from blind_hilfen import freigabe_meldung
from test_check_only import _nur_pruefen
from test_previous import _starte

from bewerbung_ops.confirmed_changes import merged_changes


def _aenderung(alt, neu, befund="x", **marken):
    return {
        "old": alt, "new": neu, "findings": [befund], "sentences": [],
        "confirmed": False, "from_hint": False, **marken,
    }


@pytest.mark.parametrize(("paare", "erwartet"), [
    ([("A eins.", "B eins."), ("C zwei.", "D zwei.")],
     [("A eins.", "B eins."), ("C zwei.", "D zwei.")]),
    ([("A eins.", "B eins."), ("B eins.", "C eins.")],
     [("A eins.", "C eins.")]),
    ([("A eins.", "B eins."), ("B eins.", "A eins.")], []),
    ([("A eins.", "B eins."), ("B eins.", "")], [("A eins.", "")]),
    ([("A eins.", ""), ("C zwei.", "D zwei.")],
     [("A eins.", ""), ("C zwei.", "D zwei.")]),
    # Gestrichen und in einer späteren Runde wieder eingesetzt.
    ([("A eins.", ""), ("C zwei.", "C zwei. A eins.")], []),
    ([("A eins.", ""), ("C zwei.", "D zwei. A eins.")],
     [("C zwei.", "D zwei.")]),
])
def test_later_rounds_join_the_change_of_the_same_sentence(paare, erwartet):
    ergebnis = merged_changes([_aenderung(*paar) for paar in paare])

    assert [(c["old"], c["new"]) for c in ergebnis] == erwartet


def test_joined_change_keeps_findings_and_marks_of_all_rounds():
    (ergebnis,) = merged_changes([
        _aenderung("A eins.", "B eins.", "erster", from_hint=True),
        _aenderung("B eins.", "C eins.", "zweiter"),
    ])

    assert ergebnis["findings"] == ["erster", "zweiter"]
    assert (ergebnis["confirmed"], ergebnis["from_hint"]) == (False, True)


def test_changes_stay_when_a_new_selection_keeps_the_letter(gross):
    neu = "Ich half Teams."
    veraltet = _antwort(wert=7)

    status = _starte(
        gross, _nur_pruefen(plaetze=ERSTER_BRIEF), veraltet,
        _antwort("Zweite Auswahl."),
        schreiber=(_ersetzung((UNBELEGT, neu)),),
        pruefer=(
            _befund("brief", "Unklar."),
            _befund("auswahl", "Beleg passt nicht."), OHNE_BEFUND,
        ),
    )

    assert status["state"] == "freigabe"
    assert neu in (gross.ausgabe / "anschreiben.md").read_text("utf-8")
    assert (
        f"Änderung 1:\nAlt:\n    {UNBELEGT}\nNeu:\n    {neu}\n"
        "Befund:\n    Unklar."
    ) in freigabe_meldung(gross)
