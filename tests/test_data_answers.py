"""Wahl des Menschen zur Angabe: Ablage, Ablösung und der Weg zum Brief."""

import pytest
import yaml
from ablauf_beispiele import _wege
from ablauf_hilfen import (
    LEBENSLAUF,
    OHNE_ALARM,
    PUNKTE,
    ROLLENTEXT,
    _antwort,
    _fassung,
)
from blind_hilfen import OHNE_EINDRUCK
from eingabe_hilfen import aussage
from search_hilfen import SourceFolder
from test_claim_inputs import Daten, _angaben_block
from test_confirmation import _entries, _message
from test_pre_questions import _abgelegt
from vorab_hilfen import _vorab_antwort
from wording_hilfen import (
    ABSTIMMUNG_TEXT,
    BEDENKEN,
    BEMAENGELT,
    EINORDNUNG_TEXT,
    GUT,
    SUCHFRAGE,
    _context,
    _einordnung,
    _einwandpruefung,
    _entscheide,
    _entwurf,
    _lesung_eins,
    _sort,
)

from bewerbung_ops.confirmed_entries import (
    CONFIRMED_SCHEMA,
    append_confirmed_entries,
)
from bewerbung_ops.data_answers import store_data_answers
from bewerbung_ops.data_concerns import OMIT_PROPOSED, SEARCH_NOTES
from bewerbung_ops.entry_files import read_entries
from bewerbung_ops.replaced_claims import GONE
from bewerbung_ops.run_claims import write_run_claims

ALT = LEBENSLAUF["berufserfahrung"][0]["stellen"][0]["punkte"][0]["text"]
ORT = f"{PUNKTE}.0.text"
NEU = "Interne Webdienste allein betreut"
REST = "Ich arbeite mit Python."
OFFEN = "Er betreut die internen Dienste allein."
ZITAT = "Die Dienste betreut er allein."
BELEG = {"quelle": "Zeugnis (seite 2)", "zitat": ZITAT}


def _speichere(tmp_path, *antworten, vorschlaege=None, drafts=None, **daten):
    """(Ergebnis, Datei der bestätigten Angaben) zu zwei Einwänden."""
    datei = tmp_path / "confirmed/0001.yaml"
    vorschlag = {
        "kind": "replace", "place": ORT, "before": ALT, "rest": REST,
        "candidates": [{"text": NEU, "evidence": BELEG}],
    }
    eingaben = {
        "data_proposals": vorschlaege or [
            {**vorschlag, "number": 1}, {**vorschlag, "number": 3, "rest": ""},
        ],
        "answers": list(antworten), "pre_drafts": drafts or [
            _entwurf(concern=BEDENKEN, suggestion=1), _entwurf(),
            _entwurf(concern=BEDENKEN, suggestion=2),
        ],
        "confirmed_claims": [ALT, "Anderes."],
        "confirmed_details": {ALT: {"status": "bestaetigt"}},
        "confirmed_file": str(datei), "pre_answers": [], "bewerbung": None,
        "answers_file": str(tmp_path / "antworten/0001.yaml"), **daten,
    }
    return store_data_answers(_context(**eingaben)), datei


def test_agreed_values_are_confirmed_and_replace_the_old(tmp_path):
    ergebnis, datei = _speichere(
        tmp_path, {"number": 3, "text": "Eigenes."},
        {"number": 1, "candidate": 1},
    )

    assert ergebnis["event"] == "done"
    assert ergebnis["confirmed_claims"] == ["Anderes.", NEU, "Eigenes."]
    assert ergebnis["confirmed_details"][NEU] == BELEG
    assert ergebnis["replaced_claims"] == [
        {"number": 1, "place": ORT, "before": ALT, "after": NEU},
        {"number": 3, "place": ORT, "before": ALT, "after": "Eigenes."},
    ]
    erster, zweiter, dritter = ergebnis["pre_drafts"]
    assert (erster["answer"], erster["concern"]) == (NEU, BEDENKEN)
    assert zweiter == _entwurf()
    assert (dritter["answer"], dritter["concern"]) == ("Eigenes.", BEDENKEN)
    assert yaml.safe_load(datei.read_text("utf-8")) == [
        {"text": NEU, **BELEG}, {"text": "Eigenes."},
    ]
    assert not (tmp_path / "antworten").exists()


def test_omitting_uses_the_rest_or_drops_the_question(tmp_path):
    ergebnis, datei = _speichere(
        tmp_path, {"number": 1, "omit": True}, {"number": 3, "omit": True},
    )

    assert ergebnis["event"] == "done"
    assert [e["after"] for e in ergebnis["replaced_claims"]] == [REST, None]
    erster, _, dritter = ergebnis["pre_drafts"]
    assert erster["answer"] == REST
    assert dritter == _entwurf(answer=None)
    assert yaml.safe_load(datei.read_text("utf-8")) == [{"text": REST}]


def test_keeping_changes_nothing(tmp_path):
    ergebnis, datei = _speichere(
        tmp_path, {"number": 1, "keep": True}, {"number": 3, "keep": True},
    )

    assert ergebnis["event"] == "done"
    assert ergebnis["confirmed_claims"] == [ALT, "Anderes."]
    assert ergebnis["confirmed_details"] == {ALT: {"status": "bestaetigt"}}
    assert ergebnis["replaced_claims"] == []
    assert [d.get("concern") for d in ergebnis["pre_drafts"]] == [
        BEDENKEN, None, BEDENKEN,
    ]
    assert not datei.exists()


@pytest.mark.parametrize("antworten", [
    [{"number": 1, "candidate": 1}],
    [{"number": 1, "candidate": 1}, {"number": 1, "keep": True},
     {"number": 3, "keep": True}],
    [{"number": 1, "candidate": 1}, {"number": 2, "keep": True},
     {"number": 3, "keep": True}],
    [{"number": 1, "candidate": 1}, {"number": 3, "keep": True},
     {"number": 4, "keep": True}],
    [{"number": 1, "candidate": 1}, {"number": 3, "candidate": 2}],
    [{"number": 1.0, "candidate": 1}, {"number": 3, "keep": True}],
], ids=["fehlt", "doppelt", "ohne-vorschlag", "unbekannt", "kandidat", "komma"])
def test_invalid_number_writes_nothing(tmp_path, antworten):
    ergebnis, datei = _speichere(tmp_path, *antworten)

    assert ergebnis["event"] == "unclear"
    assert len(ergebnis["pre_answer_findings"]) == 1
    assert ergebnis["confirmed_claims"] == [ALT, "Anderes."]
    assert ergebnis["replaced_claims"] == []
    assert ergebnis["pre_drafts"][0]["answer"] != NEU
    assert not datei.exists()


@pytest.mark.parametrize(("wahl", "felder"), [
    ({"candidate": 1}, BELEG), ({"text": NEU}, {"zitat": "Früher."}),
])
def test_known_text_belongs_to_the_run_without_mixing_evidence(
    tmp_path, wahl, felder,
):
    """Auch ein Text aus dem Bestand steht danach im Wortlaut da."""
    ergebnis, _ = _speichere(
        tmp_path, {"number": 1, **wahl}, {"number": 3, "keep": True},
        confirmed_claims=[NEU],
        confirmed_details={NEU: {"status": "bestaetigt", "zitat": "Früher."}},
    )

    assert ergebnis["confirmed_claims"] == [NEU]
    assert ergebnis["confirmed_details"] == {NEU: felder}


def test_invalid_new_entry_leaves_the_file_unchanged(tmp_path):
    datei = tmp_path / "0001.yaml"
    append_confirmed_entries(datei, [{"text": "Alt.", "zitat": "Dort."}])
    vorher = datei.read_bytes()

    with pytest.raises(ValueError, match=r"confirmed\.1\.zitat"):
        append_confirmed_entries(
            datei, [{"text": "Gut."}, {"text": "Neu.", "zitat": 5}],
        )

    assert datei.read_bytes() == vorher


def _starte(fall, *, urteile, zweite=None, pruefungen=()):
    """Bis zum Halt der Vorabfragen; Vorschlag 1 stützt sich auf ``ALT``."""
    write_run_claims(
        fall.ordner, [aussage(ALT)],
        [aussage(OFFEN, "offen", quellen=[
            {"titel": "Zeugnis", "fundstelle": "seite 2", "zitat": ZITAT},
        ])],
    )
    status = fall.starte(
        _antwort(ALT, ALT, ORT), zweite or _antwort(),
        vorab=[
            _vorab_antwort(fall.ordner, ORT, "lebenslauf:interessen"),
            *urteile,
        ],
        blind_reader=(
            _lesung_eins(), _lesung_eins(leser="B"), *OHNE_EINDRUCK,
        ),
        letter_checker=(*pruefungen, *OHNE_ALARM),
    )
    assert status["state"] == "pre_question"
    return fall.beantworte_vorab(
        {"number": 1, "suggestion": 1, "concern": BEDENKEN},
    )


def test_agreed_claim_runs_from_the_objection_to_the_next_application(
    fall, tmp_path_factory,
):
    quelle = fall.ordner / "lebenslauf.yaml"
    vorher = quelle.read_bytes()
    zweite = _antwort()
    zweite["lebenslauf"]["aenderungen"] = [{
        "ziel": ORT, "neu": NEU,
        "belege": [{"beleg": "bestaetigt", "wert": NEU}],
    }]
    status = _starte(
        fall, zweite=zweite, pruefungen=(_einwandpruefung(),), urteile=(
            _einordnung(_sort(1, "replace", missing="Zugang zum Archiv", candidates=[
                {"text": NEU, "source": OFFEN},
            ])), GUT,
        ),
    )

    # Der Vorschlag kommt vor jeder Fassung.
    assert (status["status"], status["state"]) == (
        "awaiting_input", "data_question",
    )
    assert fall.uebergaben(ABSTIMMUNG_TEXT) == []
    meldung = _message(fall)
    for teil in (
        f"Dein Einwand:\n\n    {BEDENKEN}\n", f"Bemängelt: {BEMAENGELT}\n",
        "Art: andere Angabe", f"Stelle: {ORT}\n", f"Vorher:\n\n    {ALT}\n",
        "und im gebauten Lebenslauf.",
        f"Kandidat 1 (candidate), nachher:\n\n    {NEU}\n",
        f"Quelle: Zeugnis (seite 2)\nZitat:\n\n        {ZITAT}\n",
        "Dem Auswähler fehlt: Zugang zum Archiv",
    ):
        assert teil in meldung
    assert "nicht gesucht" not in meldung

    status = _entscheide(fall, {"number": 2, "candidate": 1})
    assert status["state"] == "data_question"
    assert "Meldung zur letzten Antwort" in _message(fall)
    assert not fall.confirmed_file.exists()

    status = _entscheide(fall, {"number": 1, "candidate": 1})
    assert status["state"] == "pre_wording"
    assert _entries(fall) == [{"text": NEU, **BELEG}]
    (fassungen,) = fall.uebergaben(ABSTIMMUNG_TEXT)
    assert f"Zugestimmte Angabe, abzustimmen:\n\n    {NEU}\n" in fassungen
    # Der alte Wert steht nur an den zwei Stellen, die ihn ablösen.
    assert fassungen.count(ALT) == 2

    status = _entscheide(fall, {"number": 1, "version": 1})
    assert status["state"] == "freigabe"
    assert ("wording_answering", "reselect", "auswahl") in _wege(fall)
    _, auswahl = fall.uebergaben(ROLLENTEXT)
    assert f"\n    {NEU}\n" in _angaben_block(auswahl)
    assert GONE in _message(fall)
    punkte = _fassung(fall)["berufserfahrung"][0]["stellen"][0]["punkte"]
    assert punkte[0] == {"text": NEU}
    assert quelle.read_bytes() == vorher

    naechste = Daten(tmp_path_factory.mktemp("naechste"))
    naechste.lauf(**{"confirmed/0001.yaml": _entries(fall)})
    assert naechste.texte("belegt") == [NEU]


def test_without_candidate_omitting_is_proposed_and_selection_runs_again(fall):
    """Eine erfundene Fundstelle erreicht den Menschen nicht."""
    erfunden = _einordnung(_sort(1, "replace", candidates=[
        {"text": "Leitet zehn Dienste", "source": "lebenslauf:fehlt"},
    ]))
    SourceFolder(fall.ordner.parent, fall.env).set_sources()
    zweite = _antwort(auswahl={PUNKTE: [f"{PUNKTE}.1", f"{PUNKTE}.2"]})

    status = _starte(fall, zweite=zweite, urteile=(erfunden, erfunden))

    assert status["state"] == "data_question"
    erste, erneut = fall.uebergaben(EINORDNUNG_TEXT)
    assert "Frage 1, Kandidat 1" not in erste
    assert "Frage 1, Kandidat 1" in erneut
    meldung = _message(fall)
    assert "Leitet zehn Dienste" not in meldung
    assert OMIT_PROPOSED in meldung
    assert SEARCH_NOTES["no_sources"] in meldung
    assert SUCHFRAGE in meldung

    status = _entscheide(fall, {"number": 1, "omit": True})

    assert status["state"] == "freigabe"
    wege = _wege(fall)
    start = wege.index(("data_answering", "reselect", "auswahl"))
    assert ("question_gate", "skip_questions", "brief") in wege[start:]
    assert fall.uebergaben(ABSTIMMUNG_TEXT) == []
    _, auswahl = fall.uebergaben(ROLLENTEXT)
    assert "Jetzt gültig: nichts, die Angabe entfällt ohne Ersatz." in auswahl
    assert GONE in _message(fall)
    assert not fall.confirmed_file.exists()
    assert _abgelegt(fall) is None


@pytest.mark.parametrize(("source", "zitat"), [
    ("lebenslauf:kenntnisse.0.wert", "5"),
    ("lebenslauf:kenntnisse.0.tags", '["PostgreSQL", "SQLite"]'),
    ("lebenslauf:sprachen.0", '{"sprache": "Deutsch", "stufe": "Muttersprache"}'),
])
def test_number_and_list_stay_readable_in_confirmed(fall, source, zitat):
    _starte(fall, urteile=(_einordnung(_sort(1, "correct", candidates=[
        {"text": NEU, "source": source},
    ])),))

    # Ohne weitere Antwort hält der mock-Executor bei den Fassungen.
    status = _entscheide(fall, {"number": 1, "candidate": 1})

    assert status["state"] == "wording"
    assert read_entries(fall.confirmed_file, CONFIRMED_SCHEMA, "confirmed") == [
        {"text": NEU, "quelle": source, "zitat": zitat},
    ]


def test_first_halt_announces_the_proposal(fall):
    fall.starte(_antwort(), vorab=[_vorab_antwort(fall.ordner)])

    meldung = " ".join(_message(fall).split())
    assert (
        "Gilt dein Einwand einer Angabe oder ihrem Beleg, bekommst du zuerst "
        "einen Vorschlag zur Angabe"
    ) in meldung
