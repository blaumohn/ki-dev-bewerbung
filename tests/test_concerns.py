"""Einwand gegen einen Vorschlag: Antwort, Prüfung, Rückgabe, Halt, Ablage."""

import pytest
from ablauf_beispiele import _wege
from ablauf_hilfen import SCHREIBER_TEXT, WURZEL
from jsonschema import Draft202012Validator
from test_confirmation import _message
from test_pre_questions import EINWAND, GRUND, _abgelegt
from wording_hilfen import (
    ABSICHT,
    ABSTIMMUNG_TEXT,
    ANDERE,
    BEDENKEN,
    BEHEBUNGEN,
    BEMAENGELT,
    EINWAND_TEXT,
    FASSUNG,
    FEHLT,
    GUT,
    LESER_TEXT,
    ZWEITE_ANDERE,
    ZWEITE_FASSUNG,
    ZWEITE_STICHWORTE,
    _context,
    _einordnung,
    _einwandpruefung,
    _entscheide,
    _entwurf,
    _lesung_beide,
    _mit_einwand,
    _starte,
    _urteil,
    _wording,
    _zum_einwand,
    _zustand,
)

from bewerbung_ops.pre_questions import store_answers
from bewerbung_ops.wordings import store_wordings

OHNE_BEHEBUNG = _urteil({**_wording(1), "criticized": BEMAENGELT})
# Beide Fassungen verfehlen den Einwand, je auf eine Art.
VERNEINT = "Ich habe Cluster betrieben, ohne die Leitung zu behaupten."
BEHALTEN = "Ich habe den Betrieb der Cluster geleitet."
SCHLECHT = _urteil(_zum_einwand(_wording(1, VERNEINT, BEHALTEN)))
ZITAT_VERNEINT = "ohne die Leitung zu behaupten"
ZITAT_BEHALTEN = "geleitet"
GRUND_VERNEINT = "Die Fassung verneint den Einwand."
GRUND_BEHALTEN = "Die Leitung steht noch da."
TREFFER_VERNEINT = ("1a", "repeats_concern", ZITAT_VERNEINT, GRUND_VERNEINT)
TREFFER_BEHALTEN = ("1b", "keeps_fault", ZITAT_BEHALTEN, GRUND_BEHALTEN)


def test_concern_runs_through_hit_and_return_to_release(fall):
    """Vom Einwand über unbrauchbare Ausgabe, Treffer und Rückgabe."""
    status = _mit_einwand(
        fall, _einwandpruefung(TREFFER_VERNEINT, TREFFER_BEHALTEN),
        _einwandpruefung(), urteile=(OHNE_BEHEBUNG, SCHLECHT, GUT),
    )

    assert (status["status"], status["state"]) == (
        "awaiting_input", "pre_wording",
    )
    wege = _wege(fall)
    start = wege.index(("pre_answering", "with_concern", "concern_sort"))
    assert wege[start + 1:] == [
        ("concern_sort", "done", "concern_sort_check"),
        ("concern_sort_check", "done", "wording"),
        ("wording", "done", "wording_check"),
        ("wording_check", "rejected", "wording"),
        ("wording", "done", "wording_check"),
        ("wording_check", "with_concern", "concern_read"),
        ("concern_read", "done", "concern_read_check"),
        ("concern_read_check", "rejected", "wording"),
        ("wording", "done", "wording_check"),
        ("wording_check", "with_concern", "concern_read"),
        ("concern_read", "done", "concern_read_check"),
        ("concern_read_check", "done", "wording_read"),
        ("wording_read", "done", "wording_read_check"),
        ("wording_read_check", "read_again", "wording_read"),
        ("wording_read", "done", "wording_read_check"),
        ("wording_read_check", "done", "wording_record"),
        ("wording_record", "done", "pre_wording"),
    ]

    erste, zweite, dritte = fall.uebergaben(ABSTIMMUNG_TEXT)
    for uebergabe in (erste, zweite, dritte):
        assert (
            "Gewählter Vorschlag, mit Einwand abzustimmen:\n\n"
            f"    {GRUND}\n\n"
            "Einwand des Menschen gegen diesen Vorschlag (Vorgabe an die "
            "Fassung, keine Aussage über die Person):\n\n"
            f"    {BEDENKEN}\n"
        ) in uebergabe
    assert "## Befunde" not in erste
    for nummer in (1, 2):
        assert f"- Frage 1, Fassung {nummer}: remedy fehlt" in zweite
    assert "remedy fehlt" not in dritte
    for nummer, zitat, grund in (
        (1, ZITAT_VERNEINT, GRUND_VERNEINT),
        (2, ZITAT_BEHALTEN, GRUND_BEHALTEN),
    ):
        (befund,) = [
            z for z in dritte.splitlines()
            if z.startswith(f"- Frage 1, Fassung {nummer}: ")
        ]
        assert befund.endswith(f"„{zitat}“ ({grund})")

    # Die Prüfung urteilt selbst: ohne Verständnis und Absicht des Auswählers.
    pruefungen = fall.uebergaben(EINWAND_TEXT)
    assert len(pruefungen) == 2
    for teil in ("Warum dieses Unternehmen?", GRUND, BEDENKEN,
                 f"Fassung 1a:\n\n    {VERNEINT}\n",
                 f"Fassung 1b:\n\n    {BEHALTEN}\n"):
        assert teil in pruefungen[0]
    for fremd in (BEMAENGELT, *BEHEBUNGEN, ABSICHT, FEHLT, EINWAND["text"]):
        assert all(fremd not in p for p in pruefungen)

    meldung = _message(fall)
    assert (
        f"Es fehlt: {FEHLT}\nDein Einwand: {BEDENKEN}\n"
        f"So verstanden: {BEMAENGELT}\n"
        f"Fassung 1 behebt es so: {BEHEBUNGEN[0]}\n"
        f"Fassung 2 behebt es so: {BEHEBUNGEN[1]}\n\n"
        f"Fassung 1: {FASSUNG}\n"
    ) in meldung
    assert "Einwand nicht behoben:" not in meldung

    status = _entscheide(fall, {"number": 1, "version": 1})

    assert status["state"] == "freigabe"
    assert _abgelegt(fall) == [{
        "kind": "motivation", "question": "Warum dieses Unternehmen?",
        "answer": FASSUNG, "title": None,
    }]
    (schreiber,) = fall.uebergaben(SCHREIBER_TEXT)
    assert f"    {FASSUNG}" in schreiber
    for fremd in (GRUND, BEDENKEN, BEMAENGELT, *BEHEBUNGEN):
        assert fremd not in schreiber


def test_remaining_hit_is_named_at_its_version_and_reader_stays_blind(fall):
    treffer = _einwandpruefung(
        ("1b", "keeps_fault", "auch  nachts", "Es klingt\nnoch nach Leitung."),
    )
    status = _mit_einwand(fall, treffer, treffer, urteile=(GUT, GUT))

    assert status["state"] == "pre_wording"
    offen = "Einwand nicht behoben: „auch nachts“ (Es klingt noch nach Leitung.)"
    erste, zweite = _message(fall).split(f"\nFassung 2: {ANDERE}\n")
    assert offen not in erste
    assert f"\n{offen}\n" in zweite

    datei = (fall.ausgabe / "abstimmung.md").read_text("utf-8")
    assert (
        f"Gewählter Vorschlag:\n\n    {GRUND}\n\n"
        f"Dein Einwand:\n\n    {BEDENKEN}\n\n"
        f"Es fehlt:\n\n    {FEHLT}\n\n"
        f"So verstanden:\n\n    {BEMAENGELT}\n"
    ) in datei
    erste, zweite = datei.split("### Frage 1, Fassung 2")
    for teil, behebung in ((erste, BEHEBUNGEN[0]), (zweite, BEHEBUNGEN[1])):
        assert f"Behebt den Einwand so:\n\n    {behebung}\n" in teil
    assert offen not in erste
    assert offen in zweite

    uebergaben = fall.uebergaben(LESER_TEXT)
    assert len(uebergaben) == 2
    for uebergabe in uebergaben:
        assert FASSUNG in uebergabe
        for fremd in (GRUND, BEDENKEN, BEMAENGELT, *BEHEBUNGEN, "Einwand"):
            assert fremd not in uebergabe


def test_only_versions_of_the_concern_are_checked(fall):
    """Eigener Text neben einem Einwand geht ungeprüft an die Leser."""
    urteil = _urteil(
        _zum_einwand(_wording(1)), _wording(2, ZWEITE_FASSUNG, ZWEITE_ANDERE),
    )
    _starte(
        fall, _einordnung(), urteil, pruefungen=(_einwandpruefung(),),
        lesungen=(_lesung_beide("A"), _lesung_beide("B")),
    )

    status = fall.beantworte_vorab(
        {"number": 1, "suggestion": 1, "concern": BEDENKEN},
        {"number": 2, "text": ZWEITE_STICHWORTE},
    )

    assert status["state"] == "pre_wording"
    (pruefung,) = fall.uebergaben(EINWAND_TEXT)
    assert FASSUNG in pruefung
    assert ZWEITE_FASSUNG not in pruefung
    assert ZWEITE_STICHWORTE not in pruefung
    _, frage_zwei = _message(fall).split("\nFrage 2 (objection)\n")
    assert "Dein Einwand" not in frage_zwei
    assert "So verstanden" not in frage_zwei


@pytest.mark.parametrize("antwort", [
    {"text": "Eigenes.", "concern": BEDENKEN},
    {"concern": BEDENKEN},
    {"suggestion": 1, "text": "Eigenes.", "concern": BEDENKEN},
    {"suggestion": 1, "concern": " "},
], ids=["mit-text", "allein", "mit-beidem", "leer"])
def test_concern_needs_a_suggestion_and_text(antwort):
    pruefer = Draft202012Validator(_zustand("pre_question")["answer_schema"])

    def gueltig(eintrag):
        return pruefer.is_valid({"answers": [{"number": 1, **eintrag}]})

    assert gueltig({"suggestion": 1, "concern": BEDENKEN})
    assert not gueltig(antwort)


def test_refused_concern_writes_nothing(fall):
    _starte(fall)

    with pytest.raises(AssertionError):
        fall.beantworte_vorab(
            {"number": 1, "text": "Eigenes.", "concern": BEDENKEN},
        )

    assert _abgelegt(fall) is None
    assert fall.uebergaben(ABSTIMMUNG_TEXT) == []
    assert fall.uebergaben(SCHREIBER_TEXT) == []


def test_only_a_named_concern_is_in_the_draft_and_tuned(tmp_path):
    frage = {"kind": "evidence", "text": "?", "suggestions": [{"text": "Ich."}]}
    datei = tmp_path / "0001.yaml"
    ergebnis = store_answers(_context(
        pre_questions=[frage, frage], pre_answers=[], confirmed_claims=[],
        answers=[
            {"number": 1, "suggestion": 1},
            {"number": 2, "suggestion": 1, "concern": BEDENKEN},
        ],
        answers_file=str(datei), bewerbung=None,
    ))

    assert ergebnis["event"] == "with_concern"
    assert ergebnis["concern_returns"] == 0
    assert ergebnis["concern_sort_rejections"] == 0
    ohne, mit = ergebnis["pre_drafts"]
    assert not {"concern", "suggestion"} & set(ohne)
    assert (mit["answer"], mit["own"], mit["concern"], mit["suggestion"]) == (
        "Ich.", False, BEDENKEN, 1,
    )
    assert not datei.exists()


@pytest.mark.parametrize(("entscheidung", "antwort"), [
    ({"version": 2}, ANDERE), ({"text": "Ich schreibe es."}, "Ich schreibe es."),
    ({"omit": True}, None),
], ids=["fassung", "text", "weggelassen"])
def test_only_the_confirmed_text_is_kept(tmp_path, entscheidung, antwort):
    datei = tmp_path / "0001.yaml"
    ergebnis = store_wordings(_context(
        pre_drafts=[_entwurf(concern=BEDENKEN)],
        pre_wordings=_urteil(_zum_einwand(_wording(1)))["wordings"],
        answers=[{"number": 1, **entscheidung}], pre_answers=[],
        confirmed_claims=[], answers_file=str(datei), bewerbung=None,
    ))

    assert ergebnis["pre_answers"] == [{
        "kind": "motivation", "question": "Warum?", "answer": antwort,
        "confirmed": antwort is not None,
    }]
    assert ergebnis["confirmed_claims"] == [antwort] * (antwort is not None)
    abgelegt = datei.read_text("utf-8") if datei.exists() else ""
    assert (antwort or "") in abgelegt
    assert GRUND not in abgelegt
    assert BEDENKEN not in abgelegt


def test_role_text_separates_information_from_concern():
    auftrag = " ".join(ABSTIMMUNG_TEXT.split())
    for teil in (
        "Auskunft über die Person: Sie trägt die Fassung.",
        "Einwand gegen einen Vorschlag: Er sagt, was an dem Vorschlag falsch",
        "keine Aussage über die Person",
        "Weder der Einwand noch seine Verneinung steht in einer Fassung",
        "Fassung (wording) oder Absicht (intent)",
        "in eigenem Text für Sätze, die einen Vorschlag bemängeln oder dir",
    ):
        assert teil in auftrag


def test_manual_shows_the_answer_with_a_concern():
    bedienung = (WURZEL / "docs" / "bedienung.md").read_text("utf-8")

    assert '{"number": 1, "suggestion": 2, "concern": "…"}' in bedienung
