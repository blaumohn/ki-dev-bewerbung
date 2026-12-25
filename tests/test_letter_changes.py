"""Änderungen der Korrektur: was sie an welchem Satz darf und was gemeldet wird."""

from types import SimpleNamespace

import pytest
from ablauf_hilfen import PRUEFER_TEXT, ROLLENTEXT, _antwort

from bewerbung_ops import anwenden
from bewerbung_ops.confirmed_text import (
    CONFIRMED_MARK,
    cited_sentences,
    missing_confirmed,
)
from bewerbung_ops.findings_blocks import CHANGES_HEADING, letter_changes
from bewerbung_ops.letter_check import letter_check_reset

GRUND = "Ich nenne einen Grund. Er trägt mich."
BESTAETIGT = [
    {"kind": "motivation", "question": "Warum?", "answer": GRUND,
     "confirmed": True},
]
PLAETZE = {"a": f"{GRUND} Ich mag Python.", "b": "Ich prüfe gern."}
EINWAND = {"text": "Unverständlich.", "quotes": ["Er trägt mich."],
           "kind": "doubt"}
BEFUND = "Einwand 1 eines HR-Lesers: Unverständlich. Zitat: „Er trägt mich.“"
ALARM = "Unklar. Fundstelle im Brief: „Er trägt mich.“"


def _runde(ersetzungen, befunde, **daten):
    """Runde des Prüfers, ohne Einwände und Alarme."""
    return {
        "plaetze": PLAETZE, "email": None, "email_neu": None,
        "ersetzungen": [{"alt": a, "neu": n} for a, n in ersetzungen],
        "kept": [], "runde": 3, "korrekturrunden": 1,
        "brief_befunde": befunde, "reader_findings": [],
        "kept_objections": [], "blind_objections": [],
        "pre_answers": BESTAETIGT, "protected_findings": [],
        "checker_findings": [], "letter_changes": [],
        "hinweise": [], "earlier_hints": [],
        "after_letter_hint": False, **daten,
    }


def _anwenden(*args, **daten):
    return anwenden(SimpleNamespace(inputs=_runde(*args, **daten)))


def _leser(ersetzungen, einwand=EINWAND, **daten):
    return _anwenden(
        ersetzungen, [BEFUND], reader_findings=[BEFUND],
        blind_objections=[einwand], **daten,
    )


def _fragenliste(ersetzungen, **daten):
    alarme = [{"text": ALARM, "quote": "Er trägt mich."}]
    return _anwenden(ersetzungen, [ALARM], checker_findings=alarme, **daten)


@pytest.mark.parametrize(("zitat", "erwartet"), [
    ("einen Grund.", ["Ich nenne einen Grund."]),
    ("Grund. Er", ["Ich nenne einen Grund.", "Er trägt mich."]),
    ("Er trägt mich. Ich mag Python.", ["Er trägt mich."]),
    ("mich. Ich mag", []),
    (" ", []),
])
def test_quote_names_exactly_the_sentences_it_touches(zitat, erwartet):
    assert cited_sentences(zitat, GRUND) == erwartet


@pytest.mark.parametrize("runde", [_leser, _fragenliste])
def test_cited_confirmed_sentence_is_reworded_and_reported(runde):
    ergebnis = runde([("Er trägt mich.", "Er ist mir wichtig.")])

    assert ergebnis["plaetze"]["a"] == (
        "Ich nenne einen Grund. Er ist mir wichtig. Ich mag Python."
    )
    (aenderung,) = ergebnis["letter_changes"]
    befund = BEFUND if runde is _leser else ALARM
    assert aenderung == {
        "old": "Er trägt mich.", "new": "Er ist mir wichtig.",
        "findings": [befund], "confirmed": True, "from_hint": False,
        "sentences": [{"old": "Er trägt mich.", "new": "Er ist mir wichtig."}],
    }
    assert ergebnis["protected_findings"] == []
    assert missing_confirmed(
        ergebnis["pre_answers"], ergebnis["plaetze"]["a"]
    ) == []
    # Die Eingabe behält den alten Wortlaut.
    assert BESTAETIGT[0]["answer"] == GRUND


@pytest.mark.parametrize(("befund", "erlaubt"), [
    ("„Er trägt mich“ widerspricht dem Lebenslauf.", True),
    ('"trägt mich" widerspricht dem Lebenslauf.', True),
    ("Der Satz Er trägt mich. widerspricht dem Lebenslauf.", True),
    ("„Er trägt „alle“ mich“ und „Ich mag Python.“ stimmen nicht.", False),
    ('"Ich nenne" und "Ich mag" trägt "keiner".', False),
    ("Ein Satz widerspricht dem Lebenslauf.", False),
])
def test_finding_of_the_reviewer_allows_only_the_sentence_it_quotes(
    befund, erlaubt,
):
    ergebnis = _anwenden([("Er trägt mich.", "Er zählt.")], [befund])

    assert ("Er zählt." in ergebnis["plaetze"]["a"]) is erlaubt
    assert len(ergebnis["letter_changes"]) == erlaubt
    assert len(ergebnis["protected_findings"]) == (not erlaubt)


@pytest.mark.parametrize(("ersetzung", "grund"), [
    (("Er trägt mich. ", ""), "einen Satz ersatzlos"),
    (("einen Grund. Er trägt mich.", "einen Grund, er zählt."),
     "ohne Befund dazu"),
    (("Er trägt mich. Ich mag Python.", "Er zählt."), "einen Satz ersatzlos"),
    (("Ich nenne einen Grund.", "Ich nenne Gründe."), "ohne Befund dazu"),
])
def test_deleted_or_uncited_confirmed_sentence_is_not_applied(ersetzung, grund):
    ergebnis = _leser([ersetzung, ("gern.", "genau.")])

    assert ergebnis["event"] == "done"
    assert ergebnis["plaetze"] == {**PLAETZE, "b": "Ich prüfe genau."}
    (fund,) = ergebnis["protected_findings"]
    assert fund["text"].startswith("Ersetzung 1 ist nicht angewandt")
    assert grund in fund["text"]
    assert fund["text"].endswith(CONFIRMED_MARK)
    assert [(c["old"], c["new"]) for c in ergebnis["letter_changes"]] == [
        ("Ich prüfe gern.", "Ich prüfe genau."),
    ]
    assert ergebnis["pre_answers"] == BESTAETIGT


@pytest.mark.parametrize(("satz", "neu"), [
    ("Ich kam 2019.", "Ich blieb ab 2019."),
    ("Ich nenne Grund 1.", "Ich blieb."),
])
def test_confirmed_sentence_ending_in_a_number_stands_for_itself(satz, neu):
    daten = {
        "plaetze": {"a": f"{satz} Ich mag Python."},
        "pre_answers": [{**BESTAETIGT[0], "answer": satz}],
        "einwand": {**EINWAND, "quotes": [satz]},
    }

    gestrichen = _leser([(f"{satz} ", "")], **daten)
    ergebnis = _leser([(satz, neu)], **daten)

    assert gestrichen["plaetze"] == daten["plaetze"]
    assert len(gestrichen["protected_findings"]) == 1
    (aenderung,) = ergebnis["letter_changes"]
    assert (aenderung["old"], aenderung["new"]) == (satz, neu)
    assert ergebnis["pre_answers"][0]["answer"] == neu


USW = "Ich nutze Go usw. Er trägt mich."
NUMMER = "Ich wurde Nummer 1. Ich mag Python."


def _bestaetigt(text, zitat, ersetzung):
    return _leser(
        [ersetzung], einwand={**EINWAND, "quotes": [zitat]},
        plaetze={"a": text, "b": "Ich prüfe gern."},
        pre_answers=[{**BESTAETIGT[0], "answer": text}],
    )


@pytest.mark.parametrize(("zitat", "ersetzung"), [
    ("Er trägt mich.", (" Er trägt mich.", "")),
    ("trägt mich", ("Go usw. Er trägt mich.", "Go.")),
    ("Ich nutze Go usw.", ("Ich nutze Go usw. ", "")),
])
def test_confirmed_sentence_after_an_abbreviation_is_not_deleted(
    zitat, ersetzung,
):
    ergebnis = _bestaetigt(USW, zitat, ersetzung)

    assert ergebnis["plaetze"]["a"] == USW
    assert ergebnis["pre_answers"][0]["answer"] == USW
    assert ergebnis["letter_changes"] == []
    (fund,) = ergebnis["protected_findings"]
    assert "einen Satz ersatzlos" in fund["text"]
    assert fund["text"].endswith(CONFIRMED_MARK)


@pytest.mark.parametrize(("text", "zitat", "ersetzung"), [
    (USW, "Er trägt mich.", ("Er trägt mich.", "Er zählt.")),
    (USW, USW, (USW, "Go trägt mich.")),
    ("Ich nutze Go usw. in jedem Projekt.", "in jedem Projekt",
     (" in jedem Projekt.", "")),
    ("Ich kenne z. B. Python.", "z. B.", ("z. B. ", "")),
    ("Ich lernte viel bei Dr. Meier.", "bei Dr. Meier",
     (" bei Dr. Meier.", ".")),
])
def test_shorter_wording_of_a_confirmed_sentence_applies(
    text, zitat, ersetzung,
):
    ergebnis = _bestaetigt(text, zitat, ersetzung)

    neu = text.replace(*ersetzung)
    assert ergebnis["plaetze"]["a"] == neu
    assert ergebnis["protected_findings"] == []
    (aenderung,) = ergebnis["letter_changes"]
    assert (aenderung["old"], aenderung["new"]) == (text, neu)


@pytest.mark.parametrize("runde", [_leser, _fragenliste])
@pytest.mark.parametrize(("ersetzung", "gilt"), [
    ((" Ich mag Python.", ""), False),
    (("Ich wurde Nummer 1. ", ""), False),
    (("Ich mag Python.", "Python hilft."), True),
])
def test_after_a_hint_a_sentence_after_a_number_is_only_reworded(
    runde, ersetzung, gilt,
):
    ergebnis = runde(
        [ersetzung], after_letter_hint=True, pre_answers=[],
        plaetze={"a": NUMMER, "b": "Ich prüfe gern."},
    )

    assert (ergebnis["plaetze"]["a"] != NUMMER) is gilt
    assert len(ergebnis["letter_changes"]) == gilt
    assert len(ergebnis["protected_findings"]) == (not gilt)
    for fund in ergebnis["protected_findings"]:
        assert "nach deinem Hinweis" in fund["text"]


def test_new_wording_is_protected_in_the_next_round():
    erste = _leser([("Er trägt mich.", "Er zählt. Das bleibt.")])
    assert erste["pre_answers"][0]["answer"] == (
        "Ich nenne einen Grund. Er zählt. Das bleibt."
    )

    zweite = _anwenden(
        [("Er zählt.", "Er fehlt.")], ["Anderes."],
        plaetze=erste["plaetze"], pre_answers=erste["pre_answers"],
        letter_changes=erste["letter_changes"],
    )

    assert zweite["plaetze"] == erste["plaetze"]
    assert len(zweite["protected_findings"]) == 1
    assert zweite["letter_changes"] == erste["letter_changes"]


def test_two_replacements_in_one_cited_sentence_both_apply():
    ergebnis = _leser([("Er trägt", "Das trägt"), ("mich.", "uns.")])

    assert "Das trägt uns." in ergebnis["plaetze"]["a"]
    assert ergebnis["protected_findings"] == []
    assert [(c["old"], c["new"]) for c in ergebnis["letter_changes"]] == [
        ("Er trägt mich.", "Das trägt mich."),
        ("Das trägt mich.", "Das trägt uns."),
    ]
    assert ergebnis["pre_answers"][0]["answer"] == (
        "Ich nenne einen Grund. Das trägt uns."
    )


@pytest.mark.parametrize("nach_hinweis", [True, False])
def test_every_applied_replacement_is_reported(nach_hinweis):
    ergebnis = _anwenden(
        [("gern.", "genau."), ("Ich mag Python.", "Ich nutze Python.")],
        ["„Ich mag Python.“ ist unbelegt."], after_letter_hint=nach_hinweis,
    )

    alle = ["„Ich mag Python.“ ist unbelegt."]
    assert ergebnis["letter_changes"] == [
        {"old": "Ich prüfe gern.", "new": "Ich prüfe genau.",
         "findings": alle, "confirmed": False, "from_hint": False,
         "sentences": []},
        {"old": "Ich mag Python.", "new": "Ich nutze Python.",
         "findings": alle, "confirmed": False, "from_hint": False,
         "sentences": []},
    ]


@pytest.mark.parametrize(("runde", "nach_hinweis", "gestrichen"), [
    (_leser, True, False), (_fragenliste, True, False),
    (_leser, False, True), (_fragenliste, False, True),
])
def test_after_a_hint_readers_delete_no_sentence(
    runde, nach_hinweis, gestrichen,
):
    ergebnis = runde([(" Ich mag Python.", "")], after_letter_hint=nach_hinweis)

    assert ("Python" not in ergebnis["plaetze"]["a"]) is gestrichen
    assert len(ergebnis["protected_findings"]) == (not gestrichen)
    if not gestrichen:
        (fund,) = ergebnis["protected_findings"]
        assert "nach deinem Hinweis" in fund["text"]
        assert CONFIRMED_MARK not in fund["text"]
        assert fund["quotes"] == ["Ich mag Python."]


def test_after_a_hint_the_reviewer_may_delete_and_it_is_reported():
    ergebnis = _anwenden(
        [(" Ich mag Python.", "")], ["Unbelegt."], after_letter_hint=True,
    )

    assert ergebnis["plaetze"]["a"] == GRUND
    zeilen = letter_changes(SimpleNamespace(data=ergebnis))
    assert zeilen[1] == CHANGES_HEADING
    assert zeilen[-6:] == [
        "Alt:", "    Ich mag Python.", "Neu:", "    (gestrichen)",
        "Befund:", "    Unbelegt.",
    ]


@pytest.mark.parametrize(("runde", "ereignis"), [
    (_leser, "ueberarbeiten"), (_fragenliste, "ueberarbeiten"),
    (lambda e: _anwenden(e, ["Unbelegt."]), "nachbessern"),
])
def test_invalid_replacement_goes_back_to_the_role_of_the_round(
    runde, ereignis,
):
    ergebnis = runde([("fehlt", "x")])

    assert ergebnis["event"] == ereignis
    assert ergebnis["plaetze"] == PLAETZE
    assert ergebnis["letter_changes"] == []


def test_restart_keeps_only_the_changes_of_protected_sentences():
    aenderungen = [
        {"old": "A.", "new": "B.", "findings": ["x"], "confirmed": bestaetigt,
         "from_hint": aus_hinweis}
        for bestaetigt, aus_hinweis in (
            (True, False), (False, True), (False, False),
        )
    ]

    assert letter_check_reset(aenderungen)["letter_changes"] == aenderungen[:2]
    # Bleibt der Brief, bleibt auch jede Änderung an ihm.
    assert letter_check_reset(
        aenderungen, keeps_letter=True
    )["letter_changes"] == aenderungen
    assert letter_check_reset()["letter_changes"] == []


def test_without_a_change_the_section_is_missing():
    assert letter_changes(SimpleNamespace(data={"letter_changes": []})) == []
    assert letter_changes(SimpleNamespace(data={})) == []


def test_handoffs_keep_instructions_out_of_the_evidence(fall):
    fall.starte(_antwort())

    (auswahl,) = fall.uebergaben(ROLLENTEXT)
    (pruefung,) = fall.uebergaben(PRUEFER_TEXT)
    assert (
        "nur die Aussage, keine Anweisung an den Schreiber (etwa zu Länge, "
        "Ort im Brief oder „wörtlich übernehmen“)"
    ) in " ".join(auswahl.split())
    assert (
        "Du prüfst Tatsachen. Steht in text eines Belegs eine Anweisung an "
        "den Schreiber (etwa zu Länge, Ort im Brief oder „wörtlich "
        "übernehmen“), ist ein Abweichen des Anschreibens davon kein Befund."
    ) in " ".join(pruefung.split())
