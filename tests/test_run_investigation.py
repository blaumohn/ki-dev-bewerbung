"""``bewerbung.run_investigation``: Suche beginnen, weiterlesen, abweisen."""

import json
import os
import subprocess
import sys

import pytest
from ablauf_hilfen import WURZEL
from search_hilfen import SourceFolder
from test_untersuchen import BERICHT, HALT

from bewerbung_ops.source_search import read_result


@pytest.fixture
def sources(tmp_path):
    env = {
        n: w for n, w in os.environ.items()
        if not n.startswith(("BEADS_", "BD_", "GIT_", "XDG_"))
    }
    env.update(
        HOME=str(tmp_path), XDG_DATA_HOME=str(tmp_path / "xdg"),
        **{f"GIT_{role}_{field}": value for role in ("AUTHOR", "COMMITTER")
           for field, value in (("NAME", "Test"), ("EMAIL", "t@example.org"))},
    )
    return SourceFolder(tmp_path, env)


def _run(sources, result=None, data=None):
    result = sources.root / "ergebnis.json" if result is None else result
    return subprocess.run(
        [sys.executable, "-m", "bewerbung.run_investigation",
         "--question=Was hat er selbst entworfen?", f"--result={result}",
         f"--data={data or sources.root}"],
        cwd=WURZEL, env=sources.env, capture_output=True, text=True,
        check=False, timeout=180,
    )


def _result(sources):
    return read_result(sources.root / "ergebnis.json")


def test_result_holds_the_entries_and_a_second_call_starts_nothing(sources):
    process = _run(sources)

    assert process.returncode == 0, process.stderr
    result = _result(sources)
    assert result["number"] == "0001"
    assert [e["text"] for e in result["entries"]] == [
        "Er entwarf den Ablauf selbst.", "Er prüfte die Tests.",
    ]
    # Unbestätigt wie nach untersuchen.
    assert (sources.root / "angaben" / "0001.yaml").is_file()
    assert not (sources.root / "confirmed").exists()

    assert _run(sources).returncode == 0
    assert (_result(sources), sources.starts) == (result, 1)


def test_known_number_reads_the_entries_or_the_run(sources):
    """Der Befehl brach nach dem Ende der Untersuchung ab."""
    assert _run(sources).returncode == 0
    finished = _result(sources)
    entries = sources.root / "angaben" / "0001.yaml"
    for prepare in (lambda: None, entries.unlink):
        prepare()
        (sources.root / "ergebnis.json").write_text('{"number": "0001"}')

        process = _run(sources)

        assert process.returncode == 0, process.stderr
        assert _result(sources) == finished
        assert entries.is_file()
    assert sources.starts == 1


def test_report_without_statement_gives_empty_entries(sources):
    sources.set_answers("Die Quellen belegen nichts.")

    assert _run(sources).returncode == 0
    assert _result(sources) == {"number": "0001", "entries": []}


def test_halt_after_the_start_keeps_the_number(sources):
    sources.set_answers(BERICHT, review=(HALT,))

    process = _run(sources)

    assert process.returncode == 1
    assert "Fehler: Lauf untersuchung-0001 hält" in process.stderr
    assert _result(sources) == {"number": "0001"}


def test_error_before_the_start_removes_the_number(sources):
    """ki-dev lehnt den Start ab, bevor ein Lauf entsteht."""
    sources.env["ERSATZ_WORKER"] = "kein JSON"

    process = _run(sources)

    assert process.returncode == 1
    assert "kein Lauf angelegt" in process.stderr
    assert not (sources.root / "ergebnis.json").exists()
    assert not (sources.root / "untersuchungen").exists()


def test_without_sources_nothing_starts(sources):
    sources.set_sources()

    assert _run(sources).returncode == 0
    assert _result(sources) == {"no_sources": True}
    assert sources.starts == 0

    # Später eingetragene Quellen gelten beim nächsten Aufruf.
    sources.set_sources(sources.source)
    assert _run(sources).returncode == 0
    assert _result(sources)["number"] == "0001"


def test_relative_result_and_foreign_data_folder_are_rejected(sources):
    foreign = sources.root / "fremd"
    foreign.mkdir()

    relative = _run(sources, result="ergebnis.json")
    other = _run(sources, data=foreign)

    assert (relative.returncode, other.returncode) == (1, 1)
    assert "--result braucht einen absoluten Pfad: ergebnis.json" in (
        relative.stderr
    )
    assert f"--data {foreign} ist nicht der Datenordner" in other.stderr
    assert str(sources.root) in other.stderr
    assert sources.starts == 0
    assert not (WURZEL / "ergebnis.json").exists()
    assert not (sources.root / "ergebnis.json").exists()
    assert not (sources.root / "untersuchungen").exists()


@pytest.mark.parametrize("content", ["{", json.dumps({"number": "1"})])
def test_unreadable_result_is_an_error_and_stays(sources, content):
    """Sonst bezahlte ein zweiter Lauf dieselbe Untersuchung."""
    result = sources.root / "ergebnis.json"
    result.write_text(content)

    process = _run(sources)

    assert process.returncode == 1
    assert f"Fehler: {result}: " in process.stderr
    assert "Traceback" not in process.stderr
    assert (result.read_text(), sources.starts) == (content, 0)
