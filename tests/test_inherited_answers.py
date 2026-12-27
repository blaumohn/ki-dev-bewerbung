"""revise übernimmt die Antworten auf die Vorabfragen der früheren Bewerbung."""

import json

import pytest
import yaml
from ablauf_beispiele import _befund, _ersetzung, _wege
from ablauf_hilfen import (
    KORREKTUR_TEXT,
    OHNE_ALARM,
    OHNE_BEFUND,
    PRUEFER_TEXT,
    ROLLENTEXT,
    SCHREIBER_TEXT,
    _brief,
)
from blind_hilfen import OHNE_EINDRUCK, freigabe_meldung
from test_previous import _previous, _starte
from test_resume_changes_flow import TITEL, _add_title, _with_change
from test_revise import _eingabe, _record, _record_aendern, _revise, _status
from test_start import VORAB, Anwender, _rolle

from bewerbung_ops.confirmed_text import CONFIRMED_MARK

GRUND = "Ich will Werkzeuge für Prüfstände bauen."
ANTWORTEN = [
    {"kind": "motivation", "question": "Warum dieses Unternehmen?",
     "answer": GRUND, "confirmed": True},
    {"kind": "evidence", "question": "Was belegt Python?", "answer": None,
     "confirmed": False},
]
NEUTRAL = "Text."


@pytest.fixture
def frueher(tmp_path):
    """Bewerbung 0001 an der Freigabe."""
    anwender = Anwender(tmp_path)
    erster = anwender.starte("--sprache", "de")
    assert erster.returncode == 0, erster.stderr
    return anwender


def _antworten_setzen(anwender, wert):
    _record_aendern(lambda r: r["data"].update(pre_answers=wert))(anwender)


def _uebergabe(anwender, rollentext):
    """Die einzige Übergabe der Bewerbung 0002 an eine Rolle."""
    ordner = anwender.daten / "laeufe" / "0002" / "handoffs" / "turns"
    (text,) = [
        t for p in ordner.rglob("*") if p.is_file()
        and (t := p.read_text("utf-8")).startswith(rollentext.rstrip())
    ]
    return text


def _sehen_die_antwort(anwender, schreiber_text, pruefung):
    schreiber = _uebergabe(anwender, schreiber_text)
    antworten = schreiber.partition("## Antworten des Menschen vor")[2]
    assert f"Antwort:\n\n    {GRUND}\n" in antworten
    angaben = pruefung.partition("## Vom Menschen bestätigte Angaben")[2]
    assert f"    {GRUND}\n" in angaben


def test_revise_with_a_hint_hands_on_the_answers_without_asking(frueher):
    _antworten_setzen(frueher, ANTWORTEN)

    ergebnis = _revise(frueher)

    assert ergebnis.returncode == 0, ergebnis.stderr
    status = _status(ergebnis)
    # Schreiber, Prüfer und die beiden Leser; keine Vorabfragen.
    assert (status["state"], status["usage"]["calls"]) == ("freigabe", 4)
    previous = json.loads(
        (_eingabe(frueher, "0002") / "previous.json").read_text("utf-8")
    )
    assert previous["pre_answers"] == ANTWORTEN
    # Der Entwurf nach dem Hinweis nennt sie nicht: nur noch Angabe.
    assert _record(frueher, "0002")["data"]["pre_answers"] == [
        {**ANTWORTEN[0], "confirmed": False, "former_wordings": [GRUND]},
        ANTWORTEN[1],
    ]
    _sehen_die_antwort(
        frueher, SCHREIBER_TEXT, _uebergabe(frueher, PRUEFER_TEXT)
    )


def test_revise_with_a_letter_hands_on_the_answers(frueher):
    _antworten_setzen(frueher, ANTWORTEN)
    frueher.schreibe("profil.toml", "".join([
        _rolle("auswaehler"),
        _rolle("schreiber", _ersetzung(("Von Hand.", "Von Hand geprüft."))),
        _rolle("korrektor"), _rolle("uebersetzer"),
        _rolle("letter_checker", *OHNE_ALARM),
        _rolle("blind_reader", *OHNE_EINDRUCK),
        _rolle("pruefer", _befund("brief", "Unklar."), OHNE_BEFUND),
    ]))
    alt = frueher.daten / "bewerbungen" / "0001" / "ausgabe" / "anschreiben.md"
    datei = frueher.wurzel / "brief.md"
    datei.write_text(alt.read_text("utf-8").replace(
        "Text.\n\nMeinen Lebenslauf", "Von Hand.\n\nMeinen Lebenslauf"
    ), "utf-8")

    ergebnis = frueher.rufe("revise", "0001", "--brief", datei)

    assert ergebnis.returncode == 0, ergebnis.stderr
    assert _status(ergebnis)["state"] == "freigabe"
    ordner = frueher.daten / "laeufe" / "0002" / "handoffs" / "turns"
    pruefungen = [
        t for p in ordner.rglob("*") if p.is_file()
        and (t := p.read_text("utf-8")).startswith(PRUEFER_TEXT.rstrip())
    ]
    assert len(pruefungen) == 2
    for pruefung in pruefungen:
        _sehen_die_antwort(frueher, KORREKTUR_TEXT, pruefung)


def test_an_older_record_without_answers_starts_empty_and_asks(frueher):
    _record_aendern(lambda r: r["data"].pop("pre_answers"))(frueher)

    ergebnis = _revise(frueher)

    assert ergebnis.returncode == 0, ergebnis.stderr
    eingabe = (_eingabe(frueher, "0002") / "previous.json").read_text("utf-8")
    assert "pre_answers" not in json.loads(eingabe)
    status = _status(ergebnis)
    assert (status["state"], status["usage"]["calls"]) == ("freigabe", 5)
    # Der neue Lauf hat selbst gefragt; mit_vorab lässt alles weg.
    (antwort,) = _record(frueher, "0002")["data"]["pre_answers"]
    assert antwort["question"] == VORAB["proposal"]["motivation"]["text"]
    assert antwort["answer"] is None


def _ohne(feld):
    return [{k: v for k, v in ANTWORTEN[0].items() if k != feld}]


FALSCH = [
    (None, "pre_answers: Liste erwartet"),
    ([1], "pre_answers.0: Objekt erwartet"),
    (_ohne("question"), "pre_answers.0.question: fehlt"),
    ([{**ANTWORTEN[0], "confirmed": None}], "pre_answers.0.confirmed: "),
    ([{**ANTWORTEN[0], "answer": 7}], "pre_answers.0.answer: "),
    ([{**ANTWORTEN[0], "answer": None}], "pre_answers.0.answer: "),
    ([*ANTWORTEN, {**ANTWORTEN[1], "kind": "x"}], "pre_answers.2.kind: "),
    ([{**ANTWORTEN[0], "neu": 1}], "pre_answers.0.neu: unbekanntes Feld"),
]


def test_answers_of_a_wrong_form_stop_the_command_before_it_creates(frueher):
    for wert, genannt in FALSCH:
        _antworten_setzen(frueher, wert)
        vorher = frueher.stand(frueher.wurzel)
        for argumente in (("--hinweis", "Kürzer."), ("--nur-pruefen",)):
            ergebnis = frueher.rufe("revise", "0001", *argumente)

            assert ergebnis.returncode == 1
            assert genannt in ergebnis.stderr
            assert "Traceback" not in ergebnis.stderr
            assert GRUND not in ergebnis.stderr
            assert frueher.stand(frueher.wurzel) == vorher


def test_an_older_answer_without_confirmed_is_not_a_confirmed_wording(frueher):
    """Datensätze von früher nennen ``confirmed`` nicht; revise läuft."""
    ohne = _ohne("confirmed")
    _antworten_setzen(frueher, ohne)

    for nummer, argumente in (
        ("0002", ("--hinweis", "Kürzer.")), ("0003", ("--nur-pruefen",)),
    ):
        ergebnis = frueher.rufe("revise", "0001", *argumente)

        assert ergebnis.returncode == 0, ergebnis.stderr
        assert _status(ergebnis)["state"] == "freigabe"
        daten = _record(frueher, nummer)["data"]
        assert daten["pre_answers"] == [{**ohne[0], "confirmed": False}]
        # Als Angabe gilt sie weiter, nur nicht als Wortlaut für den Brief.
        assert GRUND in daten["confirmed_claims"]
        assert not daten["missing_confirmed"]


def _mit_beleg(fall, wert, **geaendert):
    """previous.json, deren Titel ``wert`` als bestätigte Angabe belegt."""
    _add_title(fall)
    beleg = {"beleg": "bestaetigt", "wert": wert}
    return _previous(
        _with_change(beleg, TITEL, "Neuer Titel"), pre_answers=ANTWORTEN,
        **geaendert,
    )


def test_a_selection_backed_by_an_answer_passes_and_the_sentence_is_protected(
    gross,
):
    brief = {"stelle": NEUTRAL, "bezug": GRUND, "erfahrung": "Ich baute."}
    neu = "Ich will etwas bauen."

    status = _starte(
        gross, _mit_beleg(gross, GRUND),
        schreiber=(
            _brief(brief), _ersetzung((GRUND, neu), ("Ich baute.", "Ich teste.")),
        ),
        pruefer=(_befund("brief", "„Ich baute.“ ist unklar."), OHNE_BEFUND),
        vorab=None,
    )

    assert status["state"] == "freigabe"
    assert ("auswahl_ablage", "done", "question_gate") in _wege(gross)
    assert ("question_gate", "skip_questions", "brief") in _wege(gross)
    assert gross.uebergaben(ROLLENTEXT) == []
    anschreiben = (gross.ausgabe / "anschreiben.md").read_text("utf-8")
    assert GRUND in anschreiben
    assert neu not in anschreiben
    assert "Ich teste." in anschreiben
    meldung = freigabe_meldung(gross)
    assert "ohne Befund dazu" in meldung
    assert CONFIRMED_MARK in meldung


def _abgelegt(fall, frage, **antwort):
    ordner = fall.ordner / "eingabe" / "antworten"
    ordner.mkdir()
    (ordner / "0001.yaml").write_text(yaml.safe_dump([{
        "kind": "motivation", "question": frage, "title": None, **antwort,
    }]), "utf-8")


@pytest.mark.parametrize(("frage", "gilt"), [
    (ANTWORTEN[0]["question"], True), ("Eine andere Frage?", False),
], ids=["dieselbe-frage", "andere-frage"])
def test_a_selection_may_still_cite_the_wording_before_a_correction(
    gross, frage, gilt,
):
    """Die Korrektur des früheren Laufs hat den bestätigten Satz geändert."""
    alt = "Ich will Werkzeuge bauen."
    _abgelegt(gross, frage, answer="Stichworte", wording=alt)
    previous = _mit_beleg(gross, alt, entry={"number": "0001"})
    del previous["hinweis"]

    if gilt:
        status = _starte(gross, previous)
        assert status["state"] == "freigabe"
        assert gross.uebergaben(ROLLENTEXT) == []
    else:
        _starte(gross, previous, _with_change({"beleg": "x:y", "wert": 1}, TITEL, "T"))
        (auswahl,) = gross.uebergaben(ROLLENTEXT)[:1]
        assert "steht nicht wörtlich unter den bestätigten Angaben" in auswahl
