"""Einwände ``weight``: entbehrliche Sätze werden gekürzt oder gestrichen."""

import tomllib
from pathlib import Path
from types import SimpleNamespace

import pytest
from ablauf_beispiele import ERSTER_BRIEF, _ersetzung, _wege
from ablauf_hilfen import OHNE_BEFUND, _antwort, _brief, _letter_check
from blind_hilfen import BLIND_TEXT, _blind_read, _einwand, freigabe_meldung
from jsonschema import Draft202012Validator

from bewerbung_ops import anwenden
from bewerbung_ops.blind_read import read_blind_questions

ABLAUF = Path(__file__).resolve().parent.parent / "bewerbung.toml"
ZITAT = "Ich mag Python."
KURZ = "Ich nutze Git."
LANG = "Ich arbeite seit Jahren sehr gern mit Python."
GEWICHT = _einwand("Der Satz könnte fehlen.", ZITAT, kind="weight")
GEWICHT_DATEN = {
    "text": "Der Satz könnte fehlen.", "quotes": [ZITAT], "kind": "weight",
}
BEFUND = (
    "Einwand 1 (Gewicht) eines HR-Lesers: Der Satz könnte fehlen. "
    f"Zitat: „{ZITAT}“"
)
ZWEIFEL = "Einwand 2 eines HR-Lesers: Zur KI steht nichts da."


def _lauf(fall, leser, schreiber=(), pruefer=2):
    return fall.starte(
        _antwort(), schreiber=(_brief(ERSTER_BRIEF), *schreiber),
        pruefer=(OHNE_BEFUND,) * pruefer,
        letter_checker=(_letter_check(),) * 3, blind_reader=leser,
    )


def _korrekturen(fall):
    ordner = fall.laufordner / "handoffs" / "turns"
    return [
        text for p in ordner.rglob("*") if p.is_file()
        and (text := p.read_text("utf-8")).startswith("Rolle: Korrektur")
    ]


def _anwenden(findings, kept=(), ersetzungen=()):
    return anwenden(SimpleNamespace(inputs={
        "plaetze": {"a": ZITAT}, "email": None, "email_neu": None,
        "ersetzungen": [{"alt": a, "neu": n} for a, n in ersetzungen],
        "kept": list(kept), "runde": 1, "korrekturrunden": 1,
        "brief_befunde": findings, "reader_findings": findings,
        "kept_objections": [], "blind_objections": [GEWICHT_DATEN],
        "pre_answers": [], "protected_findings": [],
        "checker_findings": [], "letter_changes": [],
        "hinweise": [], "earlier_hints": [],
        "after_letter_hint": False,
    }))


def test_weight_objection_goes_into_the_correction(fall):
    leser = _blind_read(einwaende=[GEWICHT])

    status = _lauf(
        fall, (leser, _blind_read()), (_ersetzung((ZITAT, "")),),
    )

    assert status["state"] == "freigabe"
    assert ("blind_result", "ueberarbeiten", "ueberarbeitung") in _wege(fall)
    assert ("anwenden", "done", "brief_ablage") in _wege(fall)
    (korrektur,) = _korrekturen(fall)
    assert BEFUND in korrektur


def test_reader_is_asked_for_at_most_three_dispensable_sentences():
    auftrag = " ".join(BLIND_TEXT.split())

    for teil in (
        "kind weight entbehrliche Sätze", "reine Aufzählungen",
        "nur die Anzeige nachsprechen oder Passung behaupten",
        "Höchstens drei, die schwächsten zuerst",
    ):
        assert teil in auftrag, teil


def test_stumbles_no_longer_asks_for_the_dispensable_sentence():
    fragen = {f["id"]: f["question"] for f in read_blind_questions()}

    assert "fehlen" not in fragen["stumbles"]


def test_longer_letter_for_weight_only_round_is_rejected():
    ergebnis = _anwenden([BEFUND], ersetzungen=[(ZITAT, LANG)])

    assert ergebnis["event"] == "ueberarbeiten"
    assert ergebnis["plaetze"] == {"a": ZITAT}
    (meldung,) = ergebnis["ersetzung_befunde"]
    assert "macht den Brief länger" in meldung
    assert ergebnis["reader_findings"] == [BEFUND]


@pytest.mark.parametrize(("findings", "neu"), [
    ([BEFUND], KURZ),
    ([BEFUND], ZITAT),
    ([BEFUND, ZWEIFEL], LANG),
    ([ZWEIFEL], LANG),
    (["Unbelegt: Einwand 1 (Gewicht) eines HR-Lesers: x"], LANG),
], ids=["kuerzer", "gleich-lang", "gemischt", "nur-zweifel", "anderer-befund"])
def test_length_rule_applies_only_to_longer_weight_only_rounds(findings, neu):
    ergebnis = _anwenden(findings, ersetzungen=[(ZITAT, neu)])

    assert ergebnis["event"] == "done"
    assert ergebnis["plaetze"] == {"a": neu}


def test_kept_with_reason_is_valid_for_weight():
    grund = [{"number": 1, "reason": "Der Satz trägt den Bezug."}]

    ergebnis = _anwenden([BEFUND], kept=grund)

    assert ergebnis["event"] == "done"
    assert ergebnis["kept_objections"] == [
        {**GEWICHT_DATEN, "reason": "Der Satz trägt den Bezug."},
    ]


@pytest.mark.parametrize(("einwaende", "genannt"), [
    ([_einwand("GEHEIM", kind="weight")],
     "objections.0.quote: bei kind weight ein Zitat erwartet"),
    ([_einwand("GEHEIM", " ", kind="weight")],
     "objections.0.quote: bei kind weight ein Zitat erwartet"),
    ([GEWICHT] * 4, "objections: höchstens 3 mit kind weight"),
], ids=["ohne-zitat", "leeres-zitat", "vier"])
def test_invalid_weight_objections_reject_the_answer(fall, einwaende, genannt):
    falsch = _blind_read(einwaende=einwaende)

    status = _lauf(fall, (falsch, falsch), pruefer=1)

    assert status["state"] == "freigabe"
    assert ("blind_result", "rejected", "blind_read") in _wege(fall)
    meldung = freigabe_meldung(fall)
    assert genannt in meldung
    assert "GEHEIM" not in meldung
    assert not _korrekturen(fall)


def test_three_weight_objections_and_further_doubts_are_accepted(fall):
    einwaende = [GEWICHT] * 3 + [_einwand("Zur KI steht nichts da.")]

    _lauf(fall, (_blind_read(einwaende=einwaende), _blind_read()),
          (_ersetzung((ZITAT, "")),))

    assert not [w for w in _wege(fall) if w[1] == "rejected"]
    (korrektur,) = _korrekturen(fall)
    assert "Einwand 3 (Gewicht)" in korrektur
    assert "Einwand 4 eines HR-Lesers" in korrektur


def _leser_schema():
    ablauf = tomllib.loads(ABLAUF.read_text("utf-8"))
    zustand = next(s for s in ablauf["state"] if s["id"] == "blind_read")
    return Draft202012Validator(zustand["answer_schema"])


@pytest.mark.parametrize(("einwand", "gueltig"), [
    (_einwand("x"), True),
    (GEWICHT, True),
    (_einwand("x", ZITAT, kind="sonstiges"), False),
    ({"text": "x", "quote": ZITAT, "decided": None}, False),
], ids=["doubt", "weight", "unbekannt", "ohne-kind"])
def test_answer_schema_of_the_reader_checks_kind(einwand, gueltig):
    antwort = {"blind_answers": [], "objections": [einwand]}

    assert _leser_schema().is_valid(antwort) is gueltig


def test_unknown_kind_is_asked_again_and_never_reaches_the_op(fall):
    falsch = _blind_read(einwaende=[_einwand("x", ZITAT, kind="sonstiges")])

    status = _lauf(fall, (falsch, _blind_read()), pruefer=1)

    assert status["state"] == "freigabe"
    ergebnisse = [w for w in _wege(fall) if w[0] == "blind_result"]
    assert ergebnisse == [("blind_result", "done", "open_findings")]
    assert not _korrekturen(fall)
