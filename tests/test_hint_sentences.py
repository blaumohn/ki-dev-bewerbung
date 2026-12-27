"""Ganze Sätze des Briefs aus einem Hinweis des Menschen sind geschützt."""

import json
from types import SimpleNamespace

import pytest
from ablauf_beispiele import ERSTER_BRIEF, _befund, _ersetzung
from ablauf_hilfen import (
    KORREKTUR_TEXT,
    OHNE_BEFUND,
    PRUEFER_TEXT,
    _abgelegt,
    _antwort,
    _brief,
)
from blind_hilfen import _blind_read, _einwand, freigabe_meldung

from bewerbung_ops import anwenden
from bewerbung_ops.confirmed_text import (
    CONFIRMED_MARK,
    HINT_MARK,
    REWORD_ONLY,
    marked_finding,
    protected_texts,
)
from bewerbung_ops.findings_blocks import confirmed_changes, letter_changes
from bewerbung_ops.hint_text import hint_texts

SATZ = "Ich baue Werkzeuge für Prüfstände."
OHNE_PUNKT = SATZ.removesuffix(".")
NEU = "Ich entwickle Werkzeuge für Prüfstände."
HINWEIS = f"Schreib bitte wörtlich: „{SATZ}“ Der Rest darf kürzer werden."


@pytest.mark.parametrize(("hinweis", "platz", "geschuetzt"), [
    (HINWEIS, f"Guten Tag! {SATZ} Ich mag Python.", [SATZ]),
    ("Ich baue\nWerkzeuge  für Prüfstände.", SATZ, [SATZ]),
    (f"{SATZ} Ich mag Go.", f"{SATZ}\nIch mag Go.", [f"{SATZ} Ich mag Go."]),
    (SATZ, f"Meine Arbeit\n\n{SATZ}", [SATZ]),
    ("Schreib „Ich nenne Grund 1.“ dazu.", "Ich nenne Grund 1. Ich mag Go.",
     ["Ich nenne Grund 1."]),
    # Für sich in Anführungszeichen zählt das Satzzeichen am Ende nicht.
    (f"Schreib „{OHNE_PUNKT}“.", f"{SATZ} Ich mag Go.", [SATZ]),
    (f"Schreib „{OHNE_PUNKT}“ dazu", SATZ, [SATZ]),
    (f'Schreib "{OHNE_PUNKT}!"', SATZ, [SATZ]),
    ("Schreib „Ich nenne Grund 1“ dazu.", "Ich nenne Grund 1. Ich mag Go.",
     ["Ich nenne Grund 1."]),
    ("Nenne „Werkzeuge für Prüfstände“.", SATZ, []),
    ("Schreib „Ich baue Werkzeuge“.", SATZ, []),
    # Nur ein Satzteil steht im Hinweis oder im Brief.
    ("Nenne Werkzeuge für Prüfstände.", SATZ, []),
    ("Ich baue Werkzeuge", SATZ, []),
    ("Ich nutze Go usw.", "Ich nutze Go usw. in jedem Projekt.", []),
    ("Entwicklerin betonen.", "Entwicklerin", []),
    ("Nenne Teamarbeit.", "arbeit.", []),
    # Der Satz steht nur im Hinweis.
    (HINWEIS, "Ich mag Python.", []),
])
def test_only_a_whole_sentence_of_the_letter_is_protected(
    hinweis, platz, geschuetzt,
):
    assert hint_texts([hinweis], {"a": platz}) == geschuetzt


def _runde(ersetzungen, befund, **daten):
    """Runde des Prüfers zu einem Brief mit ``SATZ``."""
    return anwenden(SimpleNamespace(inputs={
        "plaetze": {"a": f"{SATZ} Ich mag Python."}, "email": None,
        "email_neu": None, "kept": [], "runde": 1, "korrekturrunden": 1,
        "ersetzungen": [{"alt": a, "neu": n} for a, n in ersetzungen],
        "brief_befunde": [befund], "reader_findings": [],
        "kept_objections": [], "blind_objections": [], "pre_answers": [],
        "protected_findings": [], "checker_findings": [],
        "letter_changes": [], "after_letter_hint": False,
        "hinweise": [], "earlier_hints": [], **daten,
    }))


@pytest.mark.parametrize("quelle", ["hinweise", "earlier_hints"])
@pytest.mark.parametrize(("ersetzung", "befund", "grund"), [
    ((SATZ, "Ich mag Tee."), "Zu lang.",
     "Sie ändert oder entfernt einen Satz aus deinem Hinweis ohne Befund"),
    ((f"{SATZ} ", ""), f"„{SATZ}“ ist zu lang.",
     "Sie streicht an einem Satz aus deinem Hinweis einen Satz ersatzlos."),
])
def test_sentence_of_a_hint_is_neither_dropped_nor_changed_uncited(
    quelle, ersetzung, befund, grund,
):
    ergebnis = _runde([ersetzung], befund, **{quelle: [HINWEIS]})

    assert SATZ in ergebnis["plaetze"]["a"]
    assert ergebnis["letter_changes"] == []
    (fund,) = ergebnis["protected_findings"]
    assert grund in fund["text"]
    assert fund["text"].endswith(HINT_MARK)
    assert CONFIRMED_MARK not in fund["text"]
    assert fund["quotes"] == [SATZ]


def test_sentence_quoted_without_its_full_stop_is_not_replaced_uncited():
    ergebnis = _runde(
        [(SATZ, "Ich mag Tee.")], "Zu lang.",
        hinweise=[f"Schreib „{OHNE_PUNKT}“."],
    )

    assert ergebnis["plaetze"]["a"] == f"{SATZ} Ich mag Python."
    assert ergebnis["letter_changes"] == []
    (fund,) = ergebnis["protected_findings"]
    assert fund["text"].endswith(HINT_MARK)


def test_cited_sentence_is_reworded_and_both_see_old_and_new():
    ergebnis = _runde([(SATZ, NEU)], f"„{SATZ}“ ist unklar.", hinweise=[HINWEIS])

    assert ergebnis["plaetze"]["a"] == f"{NEU} Ich mag Python."
    turn = SimpleNamespace(data={**ergebnis, "bogen": "a"})
    freigabe, pruefer = letter_changes(turn), confirmed_changes(turn)
    assert f"Änderung 1{HINT_MARK}:" in freigabe
    for abschnitt in (freigabe, pruefer):
        stelle = abschnitt.index("Alt:")
        assert abschnitt[stelle:stelle + 4] == [
            "Alt:", f"    {SATZ}", "Neu:", f"    {NEU}",
        ]


def test_new_wording_is_protected_in_the_next_round():
    erste = _runde([(SATZ, NEU)], f"„{SATZ}“ ist unklar.", hinweise=[HINWEIS])
    assert erste["earlier_hints"] == [NEU]

    zweite = _runde(
        [(NEU, "Ich mag Tee.")], "Zu lang.", hinweise=[HINWEIS],
        plaetze=erste["plaetze"], earlier_hints=erste["earlier_hints"],
    )

    assert zweite["plaetze"] == erste["plaetze"]
    assert zweite["protected_findings"][0]["text"].endswith(HINT_MARK)


def test_two_replacements_in_one_cited_sentence_both_apply():
    ergebnis = _runde(
        [("baue", "entwickle"), ("Prüfstände.", "Labore.")],
        f"„{SATZ}“ ist unklar.", hinweise=[HINWEIS],
    )

    assert ergebnis["protected_findings"] == []
    neu = "Ich entwickle Werkzeuge für Labore."
    assert neu in ergebnis["plaetze"]["a"]
    assert ergebnis["earlier_hints"][-1] == neu


def test_confirmed_sentence_in_a_hint_keeps_the_mark_of_the_confirmation():
    antwort = {"kind": "motivation", "question": "Warum?", "answer": SATZ,
               "confirmed": True}
    weggelassen = {**antwort, "answer": None, "confirmed": False}

    ergebnis = _runde(
        [(SATZ, NEU)], f"„{SATZ}“ ist unklar.", hinweise=[HINWEIS],
        pre_answers=[weggelassen, antwort],
    )

    (aenderung,) = ergebnis["letter_changes"]
    assert (aenderung["confirmed"], aenderung["from_hint"]) == (True, False)
    assert ergebnis["pre_answers"] == [
        weggelassen, {**antwort, "answer": NEU, "former_wordings": [SATZ]},
    ]


def test_finding_that_cites_a_sentence_of_a_hint_carries_the_note():
    texte = protected_texts({
        "pre_answers": [], "hinweise": [HINWEIS], "earlier_hints": [],
        "plaetze": {"a": f"{SATZ} Ich mag Python."},
    })

    assert marked_finding("Unklar.", ["Werkzeuge für"], texte, False) == (
        f"Unklar.{REWORD_ONLY}"
    )
    assert marked_finding("Unklar.", ["Ich mag"], texte, False) == "Unklar."


def test_sentence_given_with_brief_aendern_is_protected_in_the_same_run(fall):
    brief = {**ERSTER_BRIEF, "bezug": f"{SATZ} Ich mag Python."}
    leser = _blind_read(einwaende=[_einwand("Unklar.", SATZ)])
    fall.starte(
        _antwort(),
        schreiber=(
            _brief(ERSTER_BRIEF), _brief(brief),
            _ersetzung((SATZ, "Ich mag Tee.")), _ersetzung((SATZ, NEU)),
        ),
        pruefer=(
            OHNE_BEFUND, _befund("brief", "Der Brief ist zu lang."),
            OHNE_BEFUND, OHNE_BEFUND,
        ),
        blind_reader=(_blind_read(), leser, _blind_read()),
    )

    status = fall.rufe("resume", "lauf", "--answer", json.dumps(
        {"event": "brief_aendern", "hinweis": HINWEIS}
    ))

    assert status["state"] == "freigabe"
    assert f"{NEU} Ich mag Python." in _abgelegt(fall)[1]
    assert f"Zitat: „{SATZ}“{REWORD_ONLY}\n" in fall.uebergaben(
        KORREKTUR_TEXT
    )[-1]
    oben, _, funde = freigabe_meldung(fall).partition("## Offene Funde")
    assert f"Änderung 1{HINT_MARK}:\nAlt:\n    {SATZ}\nNeu:\n    {NEU}\n" in oben
    assert "neu: Ich mag Tee. (aus deinem Hinweis)" in funde
    pruefung = fall.uebergaben(PRUEFER_TEXT)[-1]
    assert f"Alt:\n    {SATZ}\nNeu:\n    {NEU}\n" in pruefung
