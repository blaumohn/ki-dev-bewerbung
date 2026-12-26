"""Zwei Lesungen der Fassungen: Übergabe, Anzeige, Datei, Abweisung."""

import re
import tomllib

import pytest
from ablauf_beispiele import _wege
from ablauf_hilfen import ABLAUF
from jsonschema import Draft202012Validator
from test_confirmation import _message
from test_pre_questions import EINWAND, _abgelegt
from wording_hilfen import (
    ABSICHT,
    ANDERE,
    ANDERE_ABSICHT,
    ANFORDERUNG,
    AUFGABE,
    FASSUNG,
    FEHLT,
    LESER_TEXT,
    STICHWORTE,
    ZWEITE_ANDERE,
    ZWEITE_FASSUNG,
    ZWEITE_STICHWORTE,
    _entscheide,
    _gelesen,
    _lesung,
    _lesung_eins,
    _stimme_ab,
    _zum_zweiten_halt,
)

from bewerbung_ops.wording_reads import check_readings

EINIGKEIT = re.compile(
    r"^(?:Beide lesen weiter|Beide legen weg|Uneinig)$", re.MULTILINE
)


def _zeile(leser, kennung, weiter):
    """Die Zeile eines Lesers am Halt."""
    nummer = {"A": 1, "B": 2}[leser]
    return (
        f"Leser {nummer}: {'weiterlesen' if weiter else 'weglegen'}. "
        f"Schluss {leser} zu {kennung}.\n"
    )


def _vollstaendig(leser, kennung, weiter, stelle, unklar="nichts"):
    """Eine Lesung in der Datei."""
    nummer = {"A": 1, "B": 2}[leser]
    return (
        f"Lesung {nummer}: {'weiterlesen' if weiter else 'weglegen'}\n\n"
        f"Schluss:\n\n    Schluss {leser} zu {kennung}.\n\n"
        f"Zweck:\n\n    Zweck {leser} zu {kennung}.\n\n"
        f"Ausschlaggebende Stelle:\n\n    {stelle}\n\n"
        f"Nicht einzuordnen:\n\n    {unklar}\n"
    )


def _datei(fall):
    return fall.ausgabe / "abstimmung.md"


@pytest.mark.parametrize(("erste", "zweite", "zeilen"), [
    ((True, False), (True, False), ["Beide lesen weiter", "Beide legen weg"]),
    ((True, False), (False, True), ["Uneinig", "Uneinig"]),
], ids=["einig", "uneinig"])
def test_halt_shows_both_readings_of_each_version(fall, erste, zweite, zeilen):
    _stimme_ab(fall, _lesung_eins(*erste), _lesung_eins(*zweite, leser="B"))

    meldung = _message(fall)
    assert EINIGKEIT.findall(meldung) == zeilen
    for nummer, fassung, zitat, kennung, stimmen, einig in (
        (1, FASSUNG, ANFORDERUNG, "1a", (erste[0], zweite[0]), zeilen[0]),
        (2, ANDERE, AUFGABE, "1b", (erste[1], zweite[1]), zeilen[1]),
    ):
        # Ohne unklare Stelle fehlt die Zeile dazu.
        assert (
            f"\nFassung {nummer}: {fassung}\nAnzeige: „{zitat}“\n"
            f"{_zeile('A', kennung, stimmen[0])}"
            f"{_zeile('B', kennung, stimmen[1])}{einig}\n"
        ) in meldung
    assert "Nicht einzuordnen" not in meldung


def test_halt_names_unclear_passages_of_both_readers_once(fall):
    _stimme_ab(
        fall,
        _lesung(
            _gelesen("1a", "Cluster", unklar=["Cluster", "lange Zeit"]),
            _gelesen("1b", "nachts"),
        ),
        _lesung(
            _gelesen("1a", "Cluster", unklar=["lange\n Zeit", "betrieben"]),
            _gelesen("1b", "nachts", unklar=["am Laufen"]),
        ),
    )

    zeilen = [
        z for z in _message(fall).splitlines()
        if z.startswith("Nicht einzuordnen")
    ]
    assert zeilen == [
        "Nicht einzuordnen: „Cluster“, „lange Zeit“, „betrieben“",
        "Nicht einzuordnen: „am Laufen“",
    ]
    assert "Nicht einzuordnen:\n\n    Cluster\n    lange Zeit\n" in (
        _datei(fall).read_text("utf-8")
    )


def test_halt_is_short_and_the_file_holds_everything(fall):
    _zum_zweiten_halt(fall)

    meldung = _message(fall)
    datei = _datei(fall).read_text("utf-8")
    assert "ausgabe/abstimmung.md" in meldung
    for lang in (
        "Warum dieses Unternehmen?", EINWAND["text"], STICHWORTE,
        ZWEITE_STICHWORTE, ABSICHT, ANDERE_ABSICHT, "Zweck A", "Zweck B",
        "Ausschlaggebende Stelle", "über lange Zeit\n",
    ):
        assert lang not in meldung
    assert (
        f"## Frage 1 (motivation)\n\n    Warum dieses Unternehmen?\n\n"
        f"Deine Antwort:\n\n    {STICHWORTE}\n\nEs fehlt:\n\n    {FEHLT}\n"
    ) in datei
    assert f"## Frage 2 (objection)\n\n    {EINWAND['text']}\n" in datei
    for kopf, absicht, zitat, fassung, kennung, stelle in (
        ("Frage 1, Fassung 1", ABSICHT, ANFORDERUNG, FASSUNG, "1a",
         "über lange Zeit"),
        ("Frage 1, Fassung 2", ANDERE_ABSICHT, AUFGABE, ANDERE, "1b",
         "auch nachts"),
        ("Frage 2, Fassung 1", ABSICHT, ANFORDERUNG, ZWEITE_FASSUNG, "2a",
         "zum Lernen"),
        ("Frage 2, Fassung 2", ANDERE_ABSICHT, AUFGABE, ZWEITE_ANDERE, "2b",
         "fachlich weiter"),
    ):
        assert (
            f"### {kopf}\n\nAbsicht:\n\n    {absicht}\n\n"
            f"Stelle der Anzeige:\n\n    {zitat}\n\n"
            f"Wortlaut:\n\n    {fassung}\n\n"
            f"{_vollstaendig('A', kennung, True, stelle)}\n"
            f"{_vollstaendig('B', kennung, True, stelle)}\n"
            "Beide lesen weiter\n"
        ) in datei


def test_two_put_aways_do_not_stop_the_run(fall):
    _stimme_ab(fall, _lesung_eins(False, False), _lesung_eins(False, False))
    assert EINIGKEIT.findall(_message(fall)) == ["Beide legen weg"] * 2

    status = _entscheide(fall, {"number": 1, "version": 2})

    assert status["state"] == "freigabe"
    assert [e["wording"] for e in _abgelegt(fall)] == [ANDERE]


def test_reader_gets_only_job_and_versions_in_fresh_sessions(fall):
    _zum_zweiten_halt(fall)

    uebergaben = fall.uebergaben(LESER_TEXT)
    assert len(uebergaben) == 2
    for uebergabe in uebergaben:
        assert "## Stelle" in uebergabe
        for kennung, fassung in (
            ("1a", FASSUNG), ("1b", ANDERE),
            ("2a", ZWEITE_FASSUNG), ("2b", ZWEITE_ANDERE),
        ):
            assert f"{kennung}:\n\n    {fassung}\n" in uebergabe
        for fremd in (
            ABSICHT, ANDERE_ABSICHT, "Der Leser soll", FEHLT, STICHWORTE,
            ZWEITE_STICHWORTE, "Warum dieses Unternehmen?", EINWAND["text"],
            "Schluss A", "Zweck A", "## Befunde", "job_quote",
        ):
            assert fremd not in uebergabe
        # In der Stelle steht das Zitat ohnehin, bei den Texten nicht.
        _, texte = uebergabe.split("## Texte")
        assert ANFORDERUNG not in texte
        assert AUFGABE not in texte
    assert ("wording_read_check", "read_again", "wording_read") in _wege(fall)
    (zustand,) = [
        s for s in tomllib.loads(ABLAUF.read_text("utf-8"))["state"]
        if s["id"] == "wording_read"
    ]
    assert [o["session"] for o in zustand["operation"]] == ["fresh"]


# Je Fehler eine Lesung und die Meldung an den Leser.
FEHLER = {
    "fehlt": (
        _lesung(_gelesen("1a", "Cluster")),
        "Kennung 1b: 0-mal gelesen statt genau einmal.",
    ),
    "doppelt": (
        _lesung(
            _gelesen("1a", "Cluster"), _gelesen("1a", "Cluster"),
            _gelesen("1b", "Cluster"),
        ),
        "Kennung 1a: 2-mal gelesen statt genau einmal.",
    ),
    "unbekannt": (
        _lesung(*_lesung_eins()["readings"], _gelesen("3a", "Cluster")),
        "readings.2.id: unbekannte Kennung.",
    ),
    # Das Zitat steht nur in der anderen Fassung.
    "zitat": (
        _lesung(_gelesen("1a", "auch nachts"), _gelesen("1b", "Cluster")),
        "readings.0.quote: steht nicht wörtlich in 1a.",
    ),
    "unklar": (
        _lesung(
            _gelesen("1a", "Cluster", unklar=["Cluster", "auch nachts"]),
            _gelesen("1b", "Cluster"),
        ),
        "readings.0.unclear.1: steht nicht wörtlich in 1a.",
    ),
    "unklar-leer": (
        _lesung(
            _gelesen("1a", "Cluster"), _gelesen("1b", "Cluster", unklar=[" "]),
        ),
        "readings.1.unclear.0: steht nicht wörtlich in 1b.",
    ),
}


def _context(lesung, gelesen=(), rejections=0):
    texte = [{"id": "1a", "text": FASSUNG}, {"id": "1b", "text": ANDERE}]
    inputs = {
        "texts_to_read": texte, "readings": lesung["readings"],
        "text_readings": list(gelesen), "reading_rejections": rejections,
    }
    return type("Context", (), {"inputs": inputs})()


@pytest.mark.parametrize("gelesen", [(), (_lesung_eins()["readings"],)],
                         ids=["erste", "zweite"])
@pytest.mark.parametrize("fehler", list(FEHLER))
def test_bad_reading_is_rejected_once_then_an_error(fehler, gelesen):
    lesung, meldung = FEHLER[fehler]

    ergebnis = check_readings(_context(lesung, gelesen))

    assert ergebnis == {
        "event": "rejected", "text_readings": list(gelesen),
        "reading_findings": [meldung], "reading_rejections": 1,
    }
    with pytest.raises(ValueError, match=f"^Lesung {len(gelesen) + 1} zweimal"):
        check_readings(_context(lesung, gelesen, rejections=1))


def test_quote_may_differ_in_whitespace_but_not_be_blank():
    gut = _lesung(_gelesen("1a", "über\n lange  Zeit"), _gelesen("1b", "nachts"))
    leer = _lesung(_gelesen("1a", " "), _gelesen("1b", "nachts"))

    assert check_readings(_context(gut))["event"] == "read_again"
    assert check_readings(_context(leer))["event"] == "rejected"


def test_answer_schema_wants_unclear_and_allows_an_empty_list():
    zustand = next(
        s for s in tomllib.loads(ABLAUF.read_text("utf-8"))["state"]
        if s["id"] == "wording_read"
    )
    pruefer = Draft202012Validator(zustand["answer_schema"])
    antwort = _lesung(_gelesen("1a", "Cluster"))
    assert antwort["readings"][0]["unclear"] == []
    assert pruefer.is_valid(antwort)

    del antwort["readings"][0]["unclear"]

    assert not pruefer.is_valid(antwort)


def test_task_asks_for_everything_a_stranger_cannot_place():
    auftrag = " ".join(LESER_TEXT.split())
    assert "unclear: alles in diesem Text, was ein Fremder nicht" in auftrag
    assert "Zahlen ohne Bezug" in auftrag


@pytest.mark.parametrize("fehler", ["zitat", "unklar", "unklar-leer"])
def test_each_reading_may_be_repeated_once(fall, fehler):
    falsch, meldung = FEHLER[fehler]

    status = _stimme_ab(
        fall, falsch, _lesung_eins(), falsch, _lesung_eins(leser="B"),
    )

    assert status["state"] == "pre_wording"
    mit_befund = [meldung in t for t in fall.uebergaben(LESER_TEXT)]
    assert mit_befund == [False, True, False, True]
    assert "Schluss A" not in "".join(fall.uebergaben(LESER_TEXT))


@pytest.mark.parametrize("davor", [(), (_lesung_eins(),)],
                         ids=["erste", "zweite"])
@pytest.mark.parametrize("fehler", ["fehlt", "unklar-leer"])
def test_bad_reading_twice_halts_without_a_proposal(fall, davor, fehler):
    falsch, _ = FEHLER[fehler]

    # Eine weitere, gültige Lesung wird nicht mehr geholt.
    status = _stimme_ab(fall, *davor, falsch, falsch, _lesung_eins())

    assert (status["status"], status["state"]) == (
        "stopped", "wording_read_check",
    )
    assert "zweimal unbrauchbar" in status["reason"]
    assert len(fall.uebergaben(LESER_TEXT)) == len(davor) + 2
    assert all(ziel != "pre_wording" for _, _, ziel in _wege(fall))
    assert not _datei(fall).exists()
