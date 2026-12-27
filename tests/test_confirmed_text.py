"""Bestätigter Text: Treffer, Schutz beim Einsetzen, Fehlende an der Freigabe."""

from types import SimpleNamespace

import pytest

from bewerbung_ops import anwenden
from bewerbung_ops.confirmed_text import CONFIRMED_MARK, hits_confirmed
from bewerbung_ops.findings_blocks import MISSING_HEADING, missing_confirmed
from bewerbung_ops.findings_op import collect_findings
from bewerbung_ops.pre_questions import store_drafts

GRUND = "Ich nenne einen Grund. Er trägt mich."
FRAGE = "Warum dieses Unternehmen?"
BESTAETIGT = [
    {"kind": "motivation", "question": FRAGE, "answer": GRUND,
     "confirmed": True},
]
FREI = [{**BESTAETIGT[0], "confirmed": False}]
PLAETZE = {"a": f"{GRUND} Ich mag Python.", "b": "Ich prüfe gern."}


@pytest.mark.parametrize(("zitat", "trifft"), [
    ("einen Grund.", True),
    ("Er trägt  mich.", True),
    ("Ich mag Python. Ich nenne einen Grund.", True),
    ("Ich mag Python.", False),
    ("Grund. Ich mag", False),
    ("", False),
])
def test_quote_hits_a_confirmed_text_inside_or_around_a_sentence(
    zitat, trifft,
):
    assert hits_confirmed(zitat, [GRUND]) is trifft


ABKUERZUNG = "Ich kenne z. B. Python. Das gefällt mir."
ORDNUNGSZAHL = "Am 1. März begann ich bei Dr. Meier. Das prägte mich."
MEHRTEILIG = "Ich kenne u.a. Python. Das gefällt mir i.d.R. sehr."


@pytest.mark.parametrize(("text", "zitat", "trifft"), [
    (ABKUERZUNG, "Ich mag Python.", False),
    (ABKUERZUNG, "Firma B. GmbH", False),
    (ABKUERZUNG, "Wir sagen: Ich kenne z. B. Python. Mehr nicht.", True),
    (ORDNUNGSZAHL, "März begann", True),
    (ORDNUNGSZAHL, "Ab 1. März", False),
    (ORDNUNGSZAHL, "Dr. Meier hilft.", False),
    (MEHRTEILIG, "Ich mag Python.", False),
    (MEHRTEILIG, "Sie sagt: Ich kenne u.a. Python. Gut.", True),
    (MEHRTEILIG, "i.d.R. sehr", True),
])
def test_abbreviation_and_ordinal_do_not_end_a_sentence(text, zitat, trifft):
    assert hits_confirmed(zitat, [text]) is trifft


@pytest.mark.parametrize(("text", "ersetzung"), [
    (ABKUERZUNG, ("B. Python.", "B. Java.")),
    (ORDNUNGSZAHL, ("1. März", "2. März")),
    (ORDNUNGSZAHL, ("Dr. Meier.", "Dr. Kurz.")),
    (MEHRTEILIG, ("u.a. Python.", "u.a. Java.")),
])
def test_change_after_abbreviation_or_ordinal_is_blocked(text, ersetzung):
    plaetze = {"a": text, "b": "Ich mag Python. Ich sah Meier."}
    pre_answers = [{**BESTAETIGT[0], "answer": text}]

    ergebnis = anwenden(SimpleNamespace(inputs={
        "plaetze": plaetze, "email": None, "email_neu": None,
        "ersetzungen": [{"alt": ersetzung[0], "neu": ersetzung[1]}],
        "kept": [], "runde": 1, "korrekturrunden": 1,
        "brief_befunde": ["Unbelegt."], "reader_findings": [],
        "kept_objections": [], "blind_objections": [],
        "pre_answers": pre_answers, "protected_findings": [],
        "checker_findings": [], "letter_changes": [],
        "hinweise": [], "earlier_hints": [],
        "after_letter_hint": False,
    }))

    assert ergebnis["plaetze"] == plaetze
    (fund,) = ergebnis["protected_findings"]
    assert fund["text"].startswith("Ersetzung 1 ist nicht angewandt")


def _anwenden(ersetzungen, pre_answers=BESTAETIGT):
    return anwenden(SimpleNamespace(inputs={
        "plaetze": PLAETZE, "email": None, "email_neu": None,
        "ersetzungen": [{"alt": a, "neu": n} for a, n in ersetzungen],
        "kept": [], "runde": 1, "korrekturrunden": 1,
        "brief_befunde": ["Unbelegt."], "reader_findings": [],
        "kept_objections": [], "blind_objections": [],
        "pre_answers": pre_answers, "protected_findings": [],
        "checker_findings": [], "letter_changes": [],
        "hinweise": [], "earlier_hints": [],
        "after_letter_hint": False,
    }))


@pytest.mark.parametrize("ersetzung", [
    ("einen Grund.", "Gründe."), (f"{GRUND} ", ""),
])
def test_replacement_of_a_confirmed_sentence_is_skipped_others_apply(
    ersetzung,
):
    ergebnis = _anwenden([ersetzung, ("gern.", "genau.")])

    assert ergebnis["event"] == "done"
    assert ergebnis["plaetze"] == {**PLAETZE, "b": "Ich prüfe genau."}
    (fund,) = ergebnis["protected_findings"]
    assert fund["text"].startswith("Ersetzung 1 ist nicht angewandt")
    assert fund["text"].endswith(CONFIRMED_MARK)
    assert "Ich nenne einen Grund." in fund["quotes"]


def test_replacement_beside_a_confirmed_sentence_applies():
    ergebnis = _anwenden([("Ich mag Python.", "Ich baue Dienste.")])

    assert ergebnis["plaetze"]["a"] == f"{GRUND} Ich baue Dienste."
    assert ergebnis["protected_findings"] == []


def test_free_answer_without_confirmed_wording_is_not_protected():
    ergebnis = _anwenden([("einen Grund.", "Gründe.")], FREI)

    assert ergebnis["plaetze"]["a"].startswith("Ich nenne Gründe. ")
    assert ergebnis["protected_findings"] == []


def test_invalid_replacement_keeps_the_round_without_protected_finding():
    ergebnis = _anwenden([("einen Grund.", "Gründe."), ("fehlt", "x")])

    assert ergebnis["event"] == "ueberarbeiten"
    assert ergebnis["plaetze"] == PLAETZE
    assert ergebnis["protected_findings"] == []


def _sammle(tmp_path, brief, pre_answers, protected=()):
    ausgabe = tmp_path / "ausgabe"
    ausgabe.mkdir(exist_ok=True)
    (ausgabe / "anschreiben.md").write_text(brief, "utf-8")
    return collect_findings(SimpleNamespace(workdir=tmp_path, inputs={
        "letter_alarms": [{"text": "Alarm.", "quote": ""}],
        "blind_objections": [], "kept_objections": [], "blind_notes": [],
        "decided_objections": [], "earlier_findings": [], "fassung": {},
        "sent_to_correction": [], "unsupported": [],
        "vorschlag": {"aussagen": []}, "bogen": "anschreiben",
        "stelle": "Stelle", "pre_answers": pre_answers,
        "protected_findings": list(protected),
        "earlier_claims": [], "confirmed_claims": [],
    }))


def test_missing_confirmed_text_is_named_with_question(tmp_path):
    ergebnis = _sammle(tmp_path, "Guten Tag,\n\nIch mag Python.\n", BESTAETIGT)

    assert ergebnis["missing_confirmed"] == [
        {"question": FRAGE, "text": GRUND},
    ]
    zeilen = missing_confirmed(SimpleNamespace(data=ergebnis))
    assert zeilen[1] == MISSING_HEADING
    assert f"    {GRUND}" in zeilen


@pytest.mark.parametrize(("brief", "pre_answers"), [
    ("Guten Tag,\n\nIch nenne einen Grund.\nEr trägt mich.\n", BESTAETIGT),
    ("Guten Tag,\n\nIch mag Python.\n", FREI),
])
def test_no_section_when_text_is_in_letter_or_only_a_free_answer(
    tmp_path, brief, pre_answers,
):
    ergebnis = _sammle(tmp_path, brief, pre_answers)

    assert ergebnis["missing_confirmed"] == []
    assert missing_confirmed(SimpleNamespace(data=ergebnis)) == []


def test_protected_findings_lead_the_open_findings(tmp_path):
    geschuetzt = {
        "kind": "confirmed", "origin": "blind_reader",
        "text": f"Trägt nicht.{CONFIRMED_MARK}", "quotes": ["einen Grund."],
    }

    ergebnis = _sammle(tmp_path, GRUND, BESTAETIGT, [geschuetzt])

    texte = [f["text"] for f in ergebnis["open_findings"]]
    assert texte == [f"Trägt nicht.{CONFIRMED_MARK}", "Alarm."]


@pytest.mark.parametrize(("entwurf", "bestaetigt"), [
    ({"own": False, "wording": None}, True),
    ({"own": True, "wording": "Fassung."}, True),
    ({"own": True, "wording": None}, False),
    ({"own": False, "wording": None, "answer": None}, False),
])
def test_pre_answers_tell_confirmed_wording_from_free_answer(
    tmp_path, entwurf, bestaetigt,
):
    draft = {"kind": "motivation", "question": FRAGE, "answer": "Grund."}

    ergebnis = store_drafts(
        {"answers_file": str(tmp_path / "antworten.yaml"), "bewerbung": None,
         "confirmed_claims": []},
        [{**draft, **entwurf}],
    )

    assert ergebnis["pre_answers"][0]["confirmed"] is bestaetigt
