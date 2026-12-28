"""Abgelöste Angaben: Vergleich, Blöcke und der Weg bis zur Freigabe."""

import json
from types import SimpleNamespace

import pytest
import yaml
from ablauf_beispiele import _wege
from ablauf_hilfen import (
    LEBENSLAUF,
    OHNE_ALARM,
    PRUEFER_TEXT,
    PUNKTE,
    ROLLENTEXT,
    SCHREIBER_TEXT,
    WURZEL,
    _antwort,
    _fassung,
)
from blind_hilfen import BLIND_TEXT, OHNE_EINDRUCK
from eingabe_hilfen import aussage
from test_confirmation import _message
from test_pre_questions import EINWAND, EINWAND_GRUND, GRUND
from vorab_hilfen import _vorab_antwort
from wording_hilfen import (
    ABSTIMMUNG_TEXT,
    BEDENKEN,
    EINWAND_TEXT,
    FASSUNG,
    GUT,
    STICHWORTE,
    ZWEITE_ANDERE,
    ZWEITE_FASSUNG,
    _einordnung,
    _einwandpruefung,
    _entscheide,
    _gelesen,
    _lesung,
    _lesung_eins,
    _urteil,
    _wording,
)

from bewerbung_ops.blocks import BLOCKS
from bewerbung_ops.replaced_claims import GONE, GONE_AS_WHOLE, STILL_THERE, stands_in
from bewerbung_ops.run_claims import write_run_claims

ALT = LEBENSLAUF["berufserfahrung"][0]["stellen"][0]["punkte"][0]["text"]
NEU = "Interne Webdienste betreut"
ORT = f"{PUNKTE}.0.text"
NUTZER, IM_QUARTAL = "30 Nutzer", "30 Nutzer im Quartal"


def _eintrag(before=ALT, after=NEU, place=ORT, number=1):
    return {"number": number, "place": place, "before": before, "after": after}


@pytest.mark.parametrize(("before", "after", "value", "expected"), [
    (NUTZER, IM_QUARTAL, "Für 30 Nutzer im Quartal.", False),
    (NUTZER, IM_QUARTAL, "Für 30\n  Nutzer.", True),
    (NUTZER, IM_QUARTAL, "30 Nutzer im Quartal, sonst 30 Nutzer.", True),
    (IM_QUARTAL, NUTZER, "Für 30 Nutzer im Quartal.", True),
    ("30", None, "300 Nutzer", False),
    ("30", None, "30.000 Nutzer", False),
    ("30", None, "2,30 Euro", False),
    ("30", None, "2.30 Euro", False),
    ("5 years", None, "3.5 years of Python", False),
    ("5 years", None, "Python: 5 years.", True),
    ("8", None, "Java 1.8", False),
    ("000 Nutzer", None, "30.000 Nutzer", False),
    ("30", None, "Team von 30.", True),
    ("Java", None, "JavaScript", False),
    ("C++", None, ["Rust", "C++"], True),
    (30, None, {"team": [{"zahl": 30}]}, True),
    (30, None, "30 Nutzer", False),
    (1, None, [True], False),
    (["A", "B"], None, {"tags": ["A", "B"]}, True),
    (["A", "B"], None, {"tags": ["A"]}, False),
    ("", None, "", False), (" ", None, " ", False), (None, None, [None], False),
    ([], None, {"tags": []}, False), ({}, None, [{}], False),
])
def test_old_value_counts_as_whole_passage_or_equal_value(
    before, after, value, expected,
):
    assert stands_in(value, _eintrag(before, after)) is expected


def _block(name, state="wording", **data):
    turn = SimpleNamespace(state=state, data=data)
    return "\n".join(BLOCKS[name](turn))


def _beleg(text, beleg, wert):
    return {"text": text, "beleg": beleg, "wert": wert, "anforderung": "x"}


def test_evidence_below_a_replaced_list_or_with_the_old_value_is_left_out():
    belege = [
        _beleg("Unter der Liste.", f"{PUNKTE}.1.text", "Tests"),
        _beleg("Die Liste.", PUNKTE, "Liste"),
        _beleg("Für 30 Nutzer.", "lebenslauf:titel", "Titel"),
        _beleg("Im Wert.", "lebenslauf:motivation", "Mit 30 Nutzer"),
        _beleg("Daneben.", f"{PUNKTE}2.0", "Anderes"),
    ]
    block = _block(
        "current_evidence", vorschlag={"aussagen": belege},
        replaced_claims=[
            _eintrag(["Tests"], None, PUNKTE), _eintrag(NUTZER, None, "x:y"),
        ],
    )

    assert "Daneben." in block
    for text in ("Unter der Liste.", "Die Liste.", "30 Nutzer", "Im Wert."):
        assert text not in block


def test_resume_shows_a_mark_instead_of_each_old_value():
    fassung = {
        "a": "Für 30 Nutzer; 30 Nutzer im Quartal", "b": [30, 300],
        "c": "Bleibt\n  so",
    }
    block = _block("current_resume", fassung=fassung, replaced_claims=[
        _eintrag(NUTZER, IM_QUARTAL), _eintrag(30, None),
    ])

    assert yaml.safe_load(block.partition(")\n")[2]) == {
        "a": "Für [abgelöst]; 30 Nutzer im Quartal", "b": ["[abgelöst]", 300],
        "c": "Bleibt\n  so",
    }
    assert fassung["b"] == [30, 300]


def test_without_replaced_claims_the_blocks_are_the_usual_ones():
    data = {
        "fassung": LEBENSLAUF, "replaced_claims": [],
        "vorschlag": {"aussagen": [_beleg(ALT, ORT, ALT)]},
    }

    assert _block("current_resume", **data) == _block("fassung", **data)
    assert _block("current_evidence", **data) == _block("belege", **data)
    for state in ("wording", "auswahl", "freigabe"):
        assert _block("replaced_claims", state, **data) == ""


@pytest.mark.parametrize(("eintrag", "fassung", "hinweis"), [
    (_eintrag(NUTZER, IM_QUARTAL), {"a": NUTZER}, STILL_THERE),
    (_eintrag(NUTZER, IM_QUARTAL), {"a": IM_QUARTAL}, GONE),
    (_eintrag("30", None), {"a": "300"}, GONE),
    (_eintrag(30, None), {"a": 30}, STILL_THERE),
    (_eintrag(["A", "B"], None), {"a": ["A"]}, GONE_AS_WHOLE),
], ids=["alt", "neu-enthaelt-alt", "wortteil", "zahl", "teil-der-liste"])
def test_release_says_whether_the_old_value_is_still_there(
    eintrag, fassung, hinweis,
):
    meldung = _block(
        "replaced_claims", "freigabe", fassung=fassung,
        replaced_claims=[eintrag],
    )

    assert [h for h in (STILL_THERE, GONE, GONE_AS_WHOLE) if h in meldung] == [
        hinweis,
    ]


def _setze(fall, eintrag, *, bestaetigt=(), entwurf=None):
    """Am Halt die Laufdaten so ändern, wie es nach einer Zustimmung wäre."""
    datei = fall.laufordner / "record.json"
    record = json.loads(datei.read_text("utf-8"))
    data = record["data"]
    data["replaced_claims"] = [eintrag]
    data["confirmed_claims"] = [*data["confirmed_claims"], *bestaetigt]
    if entwurf is not None:
        data["pre_drafts"][eintrag["number"] - 1].update(entwurf)
    datei.write_text(json.dumps(record), "utf-8")


def _erste_auswahl():
    antwort = _antwort(ALT, ALT, ORT)
    antwort["vorschlag"]["aussagen"].append(
        _beleg("Kennt Datenbanken.", "lebenslauf:kenntnisse.0.wert", 5)
    )
    return antwort


def _starte(fall, zweite, *urteile, lesungen, pruefungen=()):
    """Bis zum Halt der Vorabfragen; der alte Wert steht auch im Bestand."""
    write_run_claims(fall.ordner, [aussage(ALT)], [])
    status = fall.starte(
        _erste_auswahl(), zweite,
        vorab=[_vorab_antwort(fall.ordner, objection=EINWAND), *urteile],
        blind_reader=(*lesungen, *OHNE_EINDRUCK),
        letter_checker=(*pruefungen, *OHNE_ALARM),
    )
    assert status["state"] == "pre_question"


def _ersetzt():
    """Die zweite Auswahl: der neue Wert mit Beleg ``bestaetigt``."""
    antwort = _antwort()
    antwort["lebenslauf"]["aenderungen"] = [{
        "ziel": ORT, "neu": NEU,
        "belege": [{"beleg": "bestaetigt", "wert": NEU}],
    }]
    return antwort


def test_agreed_value_reaches_wordings_selection_letter_and_release(fall):
    quelle = fall.ordner / "lebenslauf.yaml"
    vorher = quelle.read_bytes()
    _starte(
        fall, _ersetzt(), _einordnung(), GUT,
        lesungen=(_lesung_eins(), _lesung_eins(leser="B")),
        pruefungen=(_einwandpruefung(),),
    )
    _setze(fall, _eintrag(), bestaetigt=[NEU])

    status = fall.beantworte_vorab(
        {"number": 1, "suggestion": 1, "concern": BEDENKEN},
        {"number": 2, "suggestion": 1},
    )

    assert status["state"] == "pre_wording"
    (fassungen,) = fall.uebergaben(ABSTIMMUNG_TEXT)
    assert (
        f"Zugestimmte Angabe, abzustimmen:\n\n    {NEU}\n\n"
        f"Abgelöst, nicht verwenden:\n\n    {ALT}\n\n"
        "Einwand des Menschen gegen die abgelöste Angabe"
    ) in fassungen
    assert (
        f"Alter Wert, abgelöst:\n\n    {ALT}\n\nJetzt gültig:\n\n    {NEU}\n"
    ) in fassungen
    assert "- eingabe/aussagen/belegt.yaml (1 Angaben, " in fassungen
    # Der alte Wert steht nur an den zwei Stellen, die ihn ablösen.
    assert fassungen.count(ALT) == 2
    assert "text: '[abgelöst]'" in fassungen
    assert "Kennt Datenbanken." in fassungen
    assert GRUND not in fassungen
    # Zur anderen Frage steht nur der gewählte Vorschlag.
    assert EINWAND_GRUND in fassungen
    assert EINWAND["suggestions"][1]["text"] not in fassungen

    (pruefung,) = fall.uebergaben(EINWAND_TEXT)
    abstimmung = (fall.ausgabe / "abstimmung.md").read_text("utf-8")
    for text in (pruefung, abstimmung):
        assert (
            f"Zugestimmte Angabe:\n\n    {NEU}\n\n"
            f"Abgelöst, nicht verwenden:\n\n    {ALT}\n\n"
        ) in text
        assert BEDENKEN in text
        assert GRUND not in text

    # Eine ungültige Nummer fragt erneut, ohne neue Auswahl.
    status = _entscheide(fall, {"number": 1, "version": 3})
    assert status["state"] == "pre_wording"
    assert _wege(fall)[-1] == ("wording_answering", "unclear", "pre_wording")
    assert len(fall.uebergaben(ROLLENTEXT)) == 1

    status = _entscheide(fall, {"number": 1, "version": 1})

    assert status["state"] == "freigabe"
    wege = _wege(fall)
    start = wege.index(("wording_answering", "reselect", "auswahl"))
    assert wege[start + 1:start + 4] == [
        ("auswahl", "done", "auswahl_ablage"),
        ("auswahl_ablage", "done", "question_gate"),
        ("question_gate", "skip_questions", "brief"),
    ]
    _, auswahl = fall.uebergaben(ROLLENTEXT)
    assert "## Deine letzte Auswahl: lebenslauf" in auswahl
    assert "## Befunde" not in auswahl
    for rolle in (auswahl, *fall.uebergaben(SCHREIBER_TEXT),
                  *fall.uebergaben(PRUEFER_TEXT)):
        assert f"Jetzt gültig:\n\n    {NEU}\n" in rolle
    assert f"    {FASSUNG}" in fall.uebergaben(SCHREIBER_TEXT)[0]
    assert GONE in _message(fall)
    punkte = _fassung(fall)["berufserfahrung"][0]["stellen"][0]["punkte"]
    assert punkte[0] == {"text": NEU}
    assert quelle.read_bytes() == vorher


@pytest.mark.parametrize("nimmt_heraus", [True, False], ids=["heraus", "bleibt"])
def test_dropped_value_leaves_the_resume_or_is_named(fall, nimmt_heraus):
    auswahl = {PUNKTE: [f"{PUNKTE}.1", f"{PUNKTE}.2"]} if nimmt_heraus else {}
    lesung = _lesung(
        _gelesen("2a", "zum Lernen"), _gelesen("2b", "fachlich weiter"),
    )
    _starte(
        fall, _antwort(auswahl=auswahl),
        _urteil(_wording(2, ZWEITE_FASSUNG, ZWEITE_ANDERE)),
        lesungen=(lesung, lesung),
    )
    fall.beantworte_vorab(
        {"number": 1, "suggestion": 1}, {"number": 2, "text": STICHWORTE},
    )
    # Bis hier ist nichts abgelöst: Alles steht da wie bisher.
    (fassungen,) = fall.uebergaben(ABSTIMMUNG_TEXT)
    assert EINWAND["suggestions"][1]["text"] in fassungen
    assert "## Abgelöste Angaben" not in fassungen
    _setze(fall, _eintrag(after=None), entwurf={"answer": None})

    status = _entscheide(fall, {"number": 2, "version": 1})

    assert status["state"] == "freigabe"
    assert ("auswahl_ablage", "korrektur", "auswahl") not in _wege(fall)
    _, zweite = fall.uebergaben(ROLLENTEXT)
    assert "Entfällt die Angabe ohne Ersatz, nimm sie heraus" in zweite
    assert "Jetzt gültig: nichts, die Angabe entfällt ohne Ersatz." in zweite
    meldung = _message(fall)
    assert f"Alter Wert, abgelöst:\n\n    {ALT}\n" in meldung
    assert (GONE in meldung, STILL_THERE in meldung) == (
        nimmt_heraus, not nimmt_heraus,
    )
    # Der Leser ohne Vorwissen sieht die gebaute Fassung, wie sie ist.
    (leser,) = fall.uebergaben(BLIND_TEXT)
    assert (ALT in leser) is not nimmt_heraus
    assert "abgelöst" not in leser


def test_manual_describes_the_new_selection_and_the_release_note():
    bedienung, rollen = (
        " ".join((WURZEL / "docs" / name).read_text("utf-8").split())
        for name in ("bedienung.md", "rollen.md")
    )

    assert "läuft die Auswahl vor dem Brief erneut" in bedienung
    assert STILL_THERE in bedienung
    assert "nach einer abgelösten Angabe 1 mehr" in rollen
