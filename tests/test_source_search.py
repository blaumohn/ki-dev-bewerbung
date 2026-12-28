"""Suche in den Quellen: der Weg im echten Ablauf und die Operation allein."""

import json
import subprocess
import sys
from types import SimpleNamespace

import pytest
from search_hilfen import SourceFolder, resume_run
from test_confirmation import _entries, _message
from test_data_answers import _starte
from test_untersuchen import BERICHT, HALT, PASS
from wording_hilfen import (
    BEDENKEN,
    EINORDNUNG_TEXT,
    SUCHFRAGE,
    _einordnung,
    _entscheide,
    _sort,
)

from bewerbung_ops.data_concerns import OMIT_PROPOSED, SEARCH_NOTES
from bewerbung_ops.source_search import ROOT, read_result, search_sources

FUND = {
    "text": "Er entwarf den Ablauf selbst.", "projekt": "ki-dev",
    "umfang": "grundentwurf", "quelle": "/references/quellen/a.md Zeilen 3-4",
    "zitat": "Ich will den Ablauf als Daten.",
}
OHNE_KANDIDAT = _einordnung(_sort(1, "replace"))


@pytest.fixture
def sources(fall):
    return SourceFolder(fall.ordner.parent, fall.env)


def _object(fall):
    """Der Einwand am Halt der Vorabfragen; auch ein Fehler ist erlaubt."""
    return resume_run(fall, "--answer", json.dumps({
        "event": "answered", "answers": [
            {"number": 1, "suggestion": 1, "concern": BEDENKEN},
        ],
    }))


def _fail_search(fall, monkeypatch):
    """Lauf bis zur gescheiterten Suche; dessen Ausgabe."""
    monkeypatch.setattr(
        type(fall), "beantworte_vorab", lambda self, *_: _object(self),
    )
    process = _starte(fall, urteile=(OHNE_KANDIDAT,))
    assert json.loads(process.stdout)["state"] == "source_search"
    return process.stdout + process.stderr


def _resume(fall):
    process = resume_run(fall)
    assert process.returncode == 0, process.stdout + process.stderr
    return json.loads(process.stdout)


def test_hits_become_candidates_and_an_agreed_one_is_confirmed(fall, sources):
    status = _starte(fall, urteile=(OHNE_KANDIDAT,))

    assert (status["status"], status["state"]) == (
        "awaiting_input", "data_question",
    )
    message = _message(fall)
    assert f"Kandidat 1 (candidate), nachher:\n\n    {FUND['text']}\n" in message
    assert f"Quelle: {FUND['quelle']}\nProjekt: ki-dev\n" in message
    assert f"Zitat:\n\n        {FUND['zitat']}\n" in message
    assert "Kandidat 2 (candidate), nachher:" in message
    assert OMIT_PROPOSED not in message
    assert not fall.confirmed_file.exists()
    # Das Ergebnis liegt im Arbeitsordner, nicht im Paket.
    result = read_result(fall.ausgabe / "untersuchung-1.json")
    assert (result["number"], result["entries"][0]) == ("0001", FUND)
    assert not (ROOT / "ausgabe").exists()
    assert sources.starts == 1

    status = _entscheide(fall, {"number": 1, "candidate": 1})

    # Ohne weitere Antwort hält der mock-Executor bei den Fassungen.
    assert status["state"] == "wording"
    assert _entries(fall) == [FUND]


def test_candidates_from_the_stock_start_no_search(fall, sources):
    status = _starte(fall, urteile=(_einordnung(_sort(1, "correct", candidates=[
        {"text": "Neu.", "source": "lebenslauf:kenntnisse.0.wert"},
    ])),))

    assert status["state"] == "data_question"
    assert sources.starts == 0
    assert not (fall.ausgabe / "untersuchung-1.json").exists()


def test_search_without_hits_says_so_and_proposes_omission(fall, sources):
    sources.set_answers("Die Quellen belegen nichts dazu.")

    status = _starte(fall, urteile=(OHNE_KANDIDAT,))

    assert status["state"] == "data_question"
    message = _message(fall)
    assert OMIT_PROPOSED in message
    assert f"{SEARCH_NOTES['no_hits']}\n\n    {SUCHFRAGE}\n" in message
    assert sources.starts == 1


def test_missing_source_folder_stops_and_resume_searches_again(
    fall, sources, monkeypatch,
):
    missing = sources.root / "weg"
    sources.set_sources(sources.source, missing)

    output = _fail_search(fall, monkeypatch)

    assert f"quellen.q1: Ordner fehlt: {missing}" in output
    assert sources.starts == 0
    assert not (fall.ausgabe / "untersuchung-1.json").exists()

    missing.mkdir()
    status = _resume(fall)

    assert status["state"] == "data_question"
    assert FUND["text"] in _message(fall)
    assert sources.starts == 1
    assert len(fall.uebergaben(EINORDNUNG_TEXT)) == 1


def test_started_investigation_is_read_on_and_not_started_again(
    fall, sources, monkeypatch,
):
    sources.set_answers(BERICHT, BERICHT, review=(HALT, PASS))
    output = _fail_search(fall, monkeypatch)
    assert "Lauf untersuchung-0001 hält" in output
    result = fall.ausgabe / "untersuchung-1.json"
    assert read_result(result) == {"number": "0001"}

    # Solange die Untersuchung hält, hält auch die Bewerbung wieder.
    again = resume_run(fall)
    assert "Lauf untersuchung-0001 hält" in again.stdout + again.stderr
    _continue_investigation(sources, fall)
    status = _resume(fall)

    assert status["state"] == "data_question"
    assert FUND["text"] in _message(fall)
    assert sources.starts == 1
    assert len(fall.uebergaben(EINORDNUNG_TEXT)) == 1


def _continue_investigation(sources, fall):
    """Der Mensch setzt die Untersuchung mit dem gemeldeten Befehl fort."""
    process = subprocess.run(
        ["ki-dev", "-f", "investigate", "resume", "untersuchung-0001",
         "--answer", json.dumps(
             {"event": "correct", "decision_text": "Bitte prüfen."}),
         "--profile", str(sources.root / "untersuchungen" / "0001.toml"),
         "--runs-dir", str(fall.laeufe)],
        env=fall.env, capture_output=True, text=True, check=False, timeout=180,
    )
    assert process.returncode == 0, process.stderr


def _search(tmp_path, monkeypatch, script, *proposals):
    """``search_sources`` mit ``script`` anstelle des Befehls."""
    program = tmp_path / "befehl"
    program.write_text(
        f"#!{sys.executable}\nimport json, sys\n"
        "from pathlib import Path\n"
        "args = dict(a[2:].split('=', 1) for a in sys.argv[3:])\n"
        f"{script}\n", "utf-8",
    )
    program.chmod(0o755)
    monkeypatch.setattr(sys, "executable", str(program))
    (tmp_path / "ausgabe").mkdir()
    monkeypatch.chdir(tmp_path)
    return search_sources(SimpleNamespace(workdir=".", inputs={
        "data_proposals": list(proposals),
        "confirmed_file": str(tmp_path / "daten" / "confirmed" / "0001.yaml"),
    }))


def _writes(text):
    """Skript, das nur ``text`` als Ergebnis ablegt."""
    return f"Path(args['result']).write_text({text!r})"


def _proposal(number=1, *candidates):
    return {
        "number": number, "candidates": list(candidates),
        "search_question": "--wirklich allein?", "search_note": None,
    }


def test_only_proposals_without_candidate_call_the_command(
    tmp_path, monkeypatch,
):
    known = _proposal(1, {"text": "Da.", "evidence": {"quelle": "cv:a"}})

    result = _search(
        tmp_path, monkeypatch,
        f"Path({str(tmp_path / 'aufruf')!r}).open('a').write("
        "json.dumps([str(Path.cwd()), args]) + '\\n')\n"
        "Path(args['result']).write_text(json.dumps("
        f"{{'number': '0007', 'entries': [{FUND!r}]}}))",
        known, _proposal(3),
    )

    (call,) = (tmp_path / "aufruf").read_text("utf-8").splitlines()
    # Der Ergebnispfad ist absolut, auch wenn der Arbeitsordner es nicht ist.
    assert json.loads(call) == [str(ROOT), {
        "question": "--wirklich allein?", "data": str(tmp_path / "daten"),
        "result": str(tmp_path / "ausgabe" / "untersuchung-3.json"),
    }]
    evidence = {k: v for k, v in FUND.items() if k != "text"}
    assert result == {"event": "done", "data_proposals": [known, {
        **_proposal(3), "candidates": [
            {"text": FUND["text"], "evidence": evidence},
        ],
    }]}


@pytest.mark.parametrize(("content", "note"), [
    ({"number": "0001", "entries": []}, "no_hits"),
    ({"no_sources": True}, "no_sources"),
])
def test_note_says_why_there_is_no_hit(tmp_path, monkeypatch, content, note):
    result = _search(
        tmp_path, monkeypatch,
        _writes(json.dumps(content)),
        _proposal(),
    )

    assert result["data_proposals"] == [{**_proposal(), "search_note": note}]


@pytest.mark.parametrize(("script", "message"), [
    ("sys.exit('Fehler: Ordner fehlt: /weg')",
     "Exitcode 1: Fehler: Ordner fehlt: /weg"),
    ("", "untersuchung-1.json: No such file"),
    (_writes("{"), "kein gültiges JSON"),
    (_writes('{"number": "0001"}'), "entries fehlt"),
    (_writes(json.dumps({"number": "0001", "entries": [
        {"text": "Geheim.", "quelle": "a.md"},
    ]})), r"entries\.0\.zitat: fehlt"),
    (_writes('{"number": "0001", "no_sources": true}'),
     "entweder number oder no_sources"),
], ids=["exitcode", "ohne-datei", "json", "unfertig", "ohne-zitat", "beides"])
def test_failed_command_or_invalid_result_is_an_error(
    tmp_path, monkeypatch, script, message,
):
    with pytest.raises(ValueError, match=message) as error:
        _search(tmp_path, monkeypatch, script, _proposal())

    assert "Geheim" not in str(error.value)
