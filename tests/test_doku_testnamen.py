"""Jeder in README.md oder docs/ genannte Test (`tests/datei.py::name`) existiert."""

import re

from doku_hilfen import WURZEL, doku_dateien

TESTNAME = re.compile(r"`?\b(tests/[\w/]+\.py)::(\w+)")


def unbekannte_tests(dateien, wurzel):
    """Meldungen „Datei: Testdatei::Name“ für jeden genannten Test, den es nicht gibt."""
    meldungen = []
    for datei in dateien:
        for pfad, name in TESTNAME.findall(datei.read_text("utf-8")):
            if not _definiert(wurzel / pfad, name):
                meldungen.append(f"{datei.relative_to(wurzel)}: {pfad}::{name}")
    return meldungen


def _definiert(testdatei, name):
    """Ob die Testdatei existiert und eine Funktion `name` auf oberster Ebene definiert."""
    if not testdatei.is_file():
        return False
    return re.search(rf"^(?:async )?def {re.escape(name)}\(", testdatei.read_text("utf-8"), re.MULTILINE) is not None


def test_jeder_genannte_testname_der_doku_existiert():
    namen = [m for d in doku_dateien() for m in TESTNAME.findall(d.read_text("utf-8"))]
    assert namen, "README und docs/ nennen keinen Test"
    assert unbekannte_tests(doku_dateien(), WURZEL) == []


def test_unbekannter_testname_nennt_datei_und_test(tmp_path):
    (tmp_path / "tests").mkdir()
    (tmp_path / "tests" / "test_a.py").write_text("def test_da():\n    pass\n", "utf-8")
    (tmp_path / "docs").mkdir()
    (tmp_path / "README.md").write_text(
        "Belegt von `tests/test_a.py::test_da`, `tests/test_a.py::test_fehlt` "
        "und `tests/test_weg.py::test_da`.\n", "utf-8")

    assert unbekannte_tests(doku_dateien(tmp_path), tmp_path) == [
        "README.md: tests/test_a.py::test_fehlt",
        "README.md: tests/test_weg.py::test_da",
    ]
