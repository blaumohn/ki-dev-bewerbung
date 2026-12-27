"""Nach einem Hinweis gilt der neue Wortlaut einer bestätigten Antwort.

Ganze Läufe dazu stehen in ``test_reworded_runs``.
"""

from types import SimpleNamespace

import pytest
from ablauf_beispiele import _sprachordner
from ablauf_hilfen import KORREKTUR_TEXT, OHNE_EMAIL, SCHREIBER_TEXT

from bewerbung.rejected import Rejected
from bewerbung.rejected_previous import mark_rejected
from bewerbung_ops import anwenden, brief_ablegen, lesen, load_previous, merken
from bewerbung_ops.block_teile import FORMER_WORDING
from bewerbung_ops.claim_blocks import confirmed_claims
from bewerbung_ops.confirmed_text import missing_confirmed
from bewerbung_ops.findings_blocks import (
    DEMOTED,
    confirmed_changes,
    reworded_answers,
)
from bewerbung_ops.hints import remember_letter_hint
from bewerbung_ops.pre_question_blocks import DEMOTED_LABEL, pre_answers
from bewerbung_ops.pre_questions import PRE_ANSWERS_SCHEMA, store_answers
from bewerbung_ops.reworded_answers import (
    rewording_problems,
    settle_answers,
    with_former,
    with_older,
)
from bewerbung_ops.validierung import pruefen

FRAGE = "Warum dieses Unternehmen?"
ALT = "Ich nenne Grund 1."
MITTE = "Ich nenne einen Grund."
NEU = "Mich überzeugt Ihr Prüfstand."
ZWEITER = "Ich baue Werkzeuge."
FREMD = "Ich mag Python."


def _antwort(text=ALT, confirmed=True, *former):
    entry = {"kind": "motivation", "question": FRAGE, "answer": text,
             "confirmed": confirmed}
    return {**entry, "former_wordings": list(former)} if former else entry


def _neu(text=NEU, number=1):
    return {"number": number, "text": text}


WEGGELASSEN = {**_antwort(None, False), "kind": "evidence"}


# Reine Funktionen


@pytest.mark.parametrize(("antwort", "reworded", "brief", "danach"), [
    # Mit Zuordnung gilt der genannte Text, auch nach einer Korrektur A → B.
    (_antwort(), [_neu()], f"{NEU} {FREMD}", _antwort(NEU, True, ALT)),
    (_antwort(MITTE, True, ALT), [_neu()], NEU, _antwort(NEU, True, ALT, MITTE)),
    # Der alte Satz steht nur noch in einem längeren.
    (_antwort("I like it."), [_neu("After years, I like it.")],
     "After years, I like it.",
     _antwort("After years, I like it.", True, "I like it.")),
    # Kehrt ein früherer zurück, ist er nicht zugleich ein früherer.
    (_antwort(NEU, True, ALT), [_neu(ALT)], ALT, _antwort(ALT, True, NEU)),
    # Ohne Zuordnung bleiben die Sätze, die noch dastehen.
    (_antwort(f"{MITTE} {ZWEITER}"), [], f"{FREMD} {ZWEITER}",
     _antwort(ZWEITER, True, f"{MITTE} {ZWEITER}")),
    # Steht keiner mehr da, ist sie nur noch Angabe.
    (_antwort(), [], FREMD, _antwort(ALT, False, ALT)),
    # Alle Sätze stehen: unverändert, auch mit Zuordnung.
    (_antwort(f"{MITTE} {ZWEITER}"), [_neu(FREMD)],
     f"{ZWEITER} {FREMD} {MITTE}", _antwort(f"{MITTE} {ZWEITER}")),
    (_antwort("Ich mag Go"), [_neu("Ich mag Go.")], "Guten Tag\n\nIch mag Go.",
     _antwort("Ich mag Go")),
    (_antwort("Ich nenne Grund 1"), [], f"{ALT} {FREMD}",
     _antwort("Ich nenne Grund 1")),
    # Auch ohne Zuordnung zählt ein Satz nur als ganzer.
    (_antwort("I like it."), [], "After years, I like it.",
     _antwort("I like it.", False, "I like it.")),
    (_antwort("Ich mag Go"), [], "Ich mag Golang nicht.",
     _antwort("Ich mag Go", False, "Ich mag Go")),
    (_antwort(f"{ZWEITER} I like it."), [], f"{ZWEITER} After years, I like it.",
     _antwort(ZWEITER, True, f"{ZWEITER} I like it.")),
], ids=["zuordnung", "nach-korrektur", "verlängert", "zurück", "rest", "angabe",
        "steht", "ohne-satzzeichen", "ohne-satzzeichen-zahl",
        "eingebettet", "eingebettet-ohne-satzzeichen", "eingebettet-rest"])
def test_settle_answers_follows_the_draft(antwort, reworded, brief, danach):
    vorher = [antwort, WEGGELASSEN]

    ergebnis = settle_answers(vorher, reworded, {"a": brief, "b": "Text."})

    assert ergebnis == [danach, WEGGELASSEN]
    pruefen(PRE_ANSWERS_SCHEMA, ergebnis)
    # Erneutes Anwenden, auch ohne Zuordnung, ändert nichts.
    assert settle_answers(ergebnis, [], {"a": brief}) == ergebnis


def test_unconfirmed_answers_stay_as_they_are():
    ohne_feld = {"kind": "motivation", "question": FRAGE, "answer": ALT}
    frei = _antwort(ALT, False)

    assert settle_answers([ohne_feld, frei], [], {"a": FREMD}) == [
        ohne_feld, frei,
    ]
    assert with_older(frei, [MITTE]) == frei


def test_former_wordings_are_oldest_first_without_repetition():
    antwort = _antwort(NEU, True, MITTE)

    assert with_former([antwort], [_antwort(FREMD, True, MITTE)]) == [
        _antwort(FREMD, True, MITTE, NEU),
    ]
    assert with_older(antwort, [ALT, NEU, MITTE]) == (
        _antwort(NEU, True, ALT, MITTE)
    )
    assert with_older(_antwort(ALT, False, ALT), [MITTE, ALT]) == (
        _antwort(ALT, False, MITTE, ALT)
    )


FALSCH = [
    ([_neu(number=3)], "Antwort 3 gibt es nicht"),
    ([_neu(), _neu()], "Antwort 1 steht doppelt"),
    ([_neu(number=2)], "Antwort 2 hat keinen bestätigten Wortlaut"),
    ([_neu(f"{NEU} {ZWEITER}")], f"ganzer Satz in einem Platz: {ZWEITER}"),
    ([_neu("Mich überzeugt Ihr")], "ganzer Satz in einem Platz: Mich"),
]


@pytest.mark.parametrize(("reworded", "meldung"), FALSCH)
def test_wrong_assignment_is_one_finding(reworded, meldung):
    (problem,) = rewording_problems(
        [_antwort(), WEGGELASSEN], reworded, {"a": f"Hallo,\n\n{NEU}"}
    )

    assert meldung in problem


# Ablage und Korrektur


PLAETZE = {"stelle": "Entwicklerin.", "bezug": NEU, "erfahrung": FREMD}


def _ablage(ordner, **daten):
    return brief_ablegen(SimpleNamespace(workdir=ordner, inputs={
        **lesen(SimpleNamespace(workdir=ordner, inputs={})),
        "bogen": "de/web", "sprache": "de", "plaetze": PLAETZE, "runde": 0,
        "email": OHNE_EMAIL, "translation": None, "pre_answers": [_antwort()],
        "hint_after_answers": True, **daten,
    }))


@pytest.mark.parametrize("reworded", [f for f, _ in FALSCH])
def test_wrong_assignment_goes_back_and_writes_nothing(tmp_path, reworded):
    ordner = _sprachordner(tmp_path)
    antworten = [_antwort(), WEGGELASSEN]
    datei = ordner / "ausgabe" / "anschreiben.md"
    datei.parent.mkdir()
    datei.write_text("Alter Brief.", "utf-8")

    ergebnis = _ablage(ordner, pre_answers=antworten, reworded=reworded)

    assert ergebnis["event"] == "korrektur"
    assert ergebnis["brief_befunde"][0].startswith("reworded: ")
    assert ergebnis["pre_answers"] == antworten
    assert ergebnis["reworded"] == []
    assert datei.read_text("utf-8") == "Alter Brief."


@pytest.mark.parametrize(("phrasen", "ereignis"), [
    ([], "done"), ([FREMD], "ueberarbeiten"),
])
def test_filed_draft_settles_the_answers_once(tmp_path, phrasen, ereignis):
    ordner = _sprachordner(tmp_path)
    (ordner / "anschreiben" / "de" / "floskeln.txt").write_text(
        "\n".join(["# erfunden", *phrasen]), "utf-8"
    )

    ergebnis = _ablage(ordner, reworded=[_neu()])

    assert ergebnis["event"] == ereignis
    assert ergebnis["pre_answers"] == [_antwort(NEU, True, ALT)]
    assert ergebnis["reworded"] == []


def test_without_a_later_hint_a_draft_changes_no_answer(tmp_path):
    ergebnis = _ablage(
        _sprachordner(tmp_path), hint_after_answers=False,
        reworded=[_neu(number=9)],
    )

    assert ergebnis["event"] == "done"
    assert ergebnis["pre_answers"] == [_antwort()]
    assert ergebnis["reworded"] == []


def _korrektur(ersetzung, befund):
    return anwenden(SimpleNamespace(inputs={
        "plaetze": {"a": f"{NEU} {FREMD}"}, "email": None, "email_neu": None,
        "kept": [], "runde": 1, "korrekturrunden": 1,
        "ersetzungen": [{"alt": ersetzung[0], "neu": ersetzung[1]}],
        "brief_befunde": [befund], "reader_findings": [],
        "kept_objections": [], "blind_objections": [],
        "pre_answers": [_antwort(NEU, True, ALT, MITTE)],
        "protected_findings": [], "checker_findings": [],
        # Die Korrektur vor dem Hinweis.
        "letter_changes": [{
            "old": ALT, "new": MITTE, "confirmed": True, "from_hint": False,
            "sentences": [{"old": ALT, "new": MITTE}], "findings": ["Alt."],
        }],
        "after_letter_hint": True, "hinweise": ["Anders."], "earlier_hints": [],
    }))


def test_correction_does_not_change_the_new_wording_uncited():
    ergebnis = _korrektur((NEU, ALT), "Zu lang.")

    assert ergebnis["plaetze"]["a"] == f"{NEU} {FREMD}"
    assert ergebnis["pre_answers"] == [_antwort(NEU, True, ALT, MITTE)]
    assert ergebnis["protected_findings"][0]["quotes"] == [NEU]


def test_reviewer_compares_with_the_new_wording_not_the_first():
    ergebnis = _korrektur((NEU, ZWEITER), f"„{NEU}“ ist unklar.")

    assert ergebnis["pre_answers"] == [
        _antwort(ZWEITER, True, ALT, MITTE, NEU),
    ]
    block = confirmed_changes(SimpleNamespace(data={**ergebnis, "bogen": "a"}))
    stelle = block.index("Alt:")
    assert block[stelle:] == ["Alt:", f"    {NEU}", "Neu:", f"    {ZWEITER}"]


# Laufdatum hint_after_answers


def test_only_answers_given_later_are_younger_than_a_hint(tmp_path):
    def rufe(op, **inputs):
        return op(SimpleNamespace(workdir=tmp_path, inputs={
            "hinweis": "Anders.", "runde": 1, "letter_changes": [], **inputs,
        }))["hint_after_answers"]

    assert rufe(merken) is True
    assert rufe(
        remember_letter_hint, bogen="a", hint_after_answers=False,
    ) is True
    for vorher in (True, False):
        assert rufe(
            remember_letter_hint, bogen=None, hint_after_answers=vorher,
        ) is vorher
        for answers, danach in (
            ([], False), ([{"number": 1, "text": "Ich."}], vorher),
            ([{"number": 7, "suggestion": 1}], vorher),
        ):
            assert rufe(
                store_answers, hint_after_answers=vorher, answers=answers,
                pre_questions=[
                    {"kind": "motivation", "text": FRAGE, "suggestions": []},
                ],
                pre_answers=[], confirmed_claims=[], bewerbung=None,
                answers_file=str(tmp_path / "antworten.yaml"),
            ) is danach


@pytest.mark.parametrize(("antwort", "danach"), [
    (_antwort(NEU, True, MITTE), _antwort(NEU, True, ALT, MITTE)),
    (_antwort(ALT, False, ALT), _antwort(ALT, False, ALT)),
    (_antwort(NEU, False), _antwort(NEU, False)),
    (_antwort(ALT), _antwort(ALT)),
], ids=["bestätigt", "herabgestuft", "frei", "gilt-noch"])
def test_cited_old_wording_joins_the_former_ones(tmp_path, antwort, danach):
    beleg = {"beleg": "bestaetigt", "wert": ALT}
    ergebnis = load_previous(SimpleNamespace(workdir=tmp_path, inputs={
        "previous": {
            "vorschlag": {}, "bogen": "a", "sprache": "de", "plaetze": {},
            "lebenslauf": {"aenderungen": [{"belege": [beleg]}]},
            "email": {}, "hinweis": "Anders.", "pre_answers": [antwort],
        },
        "confirmed_claims": [],
        "earlier_answers": [
            {"kind": "motivation", "question": FRAGE, "answer": ALT},
        ],
    }))

    assert ergebnis["pre_answers"] == [danach]
    assert ergebnis["hint_after_answers"] is True
    assert ALT in ergebnis["confirmed_claims"]


def test_rejected_answer_loses_its_former_wordings():
    abgelehnt = Rejected.of({"grund": {"status": "abgelehnt", "text": ALT}})
    previous = {
        "plaetze": {}, "email": {}, "vorschlag": {}, "lebenslauf": {},
        "pre_answers": [_antwort(ALT, False, ALT)],
    }

    marked, _, dropped = mark_rejected(previous, [], [], abgelehnt)

    assert marked["pre_answers"] == [_antwort(None, False)]
    assert dropped == [("grund", FRAGE)]


# Übergaben und Freigabe


HERABGESTUFT = {**_antwort(ZWEITER, False, ZWEITER), "kind": "evidence"}


@pytest.mark.parametrize("zustand", ["brief", "ueberarbeitung", "nachbesserung"])
def test_roles_see_every_former_wording_as_not_to_be_used(zustand):
    turn = SimpleNamespace(state=zustand, data={
        "pre_answers": [_antwort(NEU, True, ALT, MITTE), HERABGESTUFT],
        "confirmed_claims": [ALT, FREMD, ZWEITER], "confirmed_details": {},
    })

    text = "\n".join(pre_answers(turn))
    for wortlaut in (ALT, MITTE, ZWEITER):
        assert f"{FORMER_WORDING}:\n\n    {wortlaut}" in text
    assert f"Frage 1 (motivation):\n\n    {FRAGE}\n\nAntwort:\n\n    {NEU}" in text
    assert "Frage 2 (evidence):" in text
    assert f"{DEMOTED_LABEL}\n\n    {ZWEITER}" in text
    angaben = "\n".join(confirmed_claims(turn))
    for wortlaut in (ALT, ZWEITER):
        assert f"    {wortlaut}\n      {FORMER_WORDING}" in angaben
    assert angaben.count(FORMER_WORDING) == 2


def test_release_names_former_and_current_wording_only_after_a_hint():
    daten = {
        "pre_answers": [_antwort(NEU, True, ALT, MITTE), HERABGESTUFT,
                        WEGGELASSEN, _antwort(FREMD)],
        "hinweise": ["Anders."], "earlier_hints": [],
    }

    zeilen = "\n".join(reworded_answers(SimpleNamespace(data=daten)))

    assert (
        f"Frage:\n    {FRAGE}\nFrüherer Wortlaut:\n    {ALT}\n"
        f"Früherer Wortlaut:\n    {MITTE}\nJetziger Wortlaut:\n    {NEU}\n"
    ) in zeilen
    assert zeilen.endswith(f"Früherer Wortlaut:\n    {ZWEITER}\n{DEMOTED}")
    assert zeilen.count("Frage:") == 2
    assert reworded_answers(SimpleNamespace(
        data={**daten, "hinweise": []}
    )) == []


def test_changed_answer_is_missing_only_with_a_missing_sentence():
    antwort = _antwort(f"{NEU} {ZWEITER}", True, ALT)

    assert missing_confirmed([antwort], f"{ZWEITER} {FREMD} {NEU}") == []
    assert missing_confirmed([antwort], NEU) == [
        {"question": FRAGE, "text": antwort["answer"]},
    ]


def test_role_texts_ask_to_rebuild_the_sentence_and_to_name_it():
    for text in (SCHREIBER_TEXT, KORREKTUR_TEXT):
        auftrag = " ".join(text.split())
        assert "Satz neu, statt ein Wort zu tauschen" in auftrag
        assert f"„{FORMER_WORDING}“ setzt du nie wieder ein" in auftrag
    assert "nenne in reworded jede „Antwort“" in " ".join(SCHREIBER_TEXT.split())
