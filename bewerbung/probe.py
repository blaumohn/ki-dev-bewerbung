"""Urteilsprobe: Bemängelte Briefe durch die Kontrollen schicken.

Ein Fall ist ``faelle/<name>.toml`` im Datenordner. Die Probe startet je
Fall ``revise --nur-pruefen`` oder, mit ``brief``, ``revise --brief`` und
urteilt, ob eine Kontrolle den bemängelten Punkt mit Folge nennt. Sie ruft
echte KI auf.
"""

import sys
from dataclasses import dataclass
from pathlib import Path

from bewerbung_ops.validierung import pruefen

from .daten import StartFehler, toml_lesen
from .overview import WAITING, run_status
from .previous import frueher_lesen
from .probe_verdict import HIT, INCOMPLETE, verdict
from .start import Programme, starten

# Nur an der Freigabe haben alle Kontrollen den Brief gesehen; jeder andere
# Halt beim Menschen ist eine Rückfrage davor.
_APPROVAL = "freigabe"

_TEXT = {
    "type": "string", "pattern": r"\S",
    "description": "nicht leerer Text erwartet",
}

CASE_SCHEMA = {
    "type": "object",
    "required": ["nummer", "mangel", "treffer"],
    "additionalProperties": False,
    "properties": {
        "nummer": {
            "type": "string", "pattern": r"\A[0-9]{4}\Z",
            "description": 'vierstellige Nummer als Text erwartet, wie "0001"',
        },
        "mangel": _TEXT,
        "treffer": {
            "type": "array", "minItems": 1, "items": _TEXT,
            "description": "nicht leere Liste von Texten erwartet",
        },
        "brief": _TEXT,
    },
}


@dataclass(frozen=True)
class Case:
    name: str
    number: str
    entries: list
    letter: Path | None


def probe(orte, names):
    """Exitcode 0 nur, wenn jeder Fall getroffen ist.

    Alle Fälle sind geprüft, bevor der erste Lauf startet. Ein
    gescheiterter Lauf steht als Fehler in der Liste, die übrigen laufen
    weiter.
    """
    cases = read_cases(orte.daten / "faelle", names)
    programs = Programme.finden()
    lines, hits = [], 0
    for case in cases:
        print(f"\nFall: {case.name}", flush=True)
        outcome, line = _check_case(programs, orte, case)
        print(line, flush=True)
        lines.append(line)
        hits += outcome == HIT
    print(
        "", "Urteilsprobe:", *lines,
        f"Getroffen: {hits} von {len(cases)}.", sep="\n", flush=True,
    )
    return 0 if hits == len(cases) else 1


def read_cases(folder, names):
    """Die Fälle ``names`` aus ``folder``, ohne Namen alle, geprüft."""
    available = {path.stem: path for path in sorted(folder.glob("*.toml"))}
    if not available:
        raise StartFehler(f"{folder}: keine Fälle (*.toml)")
    for name in names:
        if name not in available:
            raise StartFehler(f"Fall {name} gibt es nicht in {folder}")
    return [_read_case(available[name]) for name in names or available]


def _read_case(path):
    _, content = toml_lesen(path)
    try:
        pruefen(CASE_SCHEMA, content)
    except ValueError as error:
        raise StartFehler(f"{path}: {error}") from error
    letter = content.get("brief")
    if letter is not None:
        letter = _letter_path(path, letter)
    return Case(path.stem, content["nummer"], content["treffer"], letter)


def _letter_path(case_file, name):
    """Die Datei ``name`` neben dem Fall."""
    if Path(name).name != name:
        raise StartFehler(
            f"{case_file}: brief: Dateiname neben dem Fall erwartet"
        )
    path = case_file.parent / name
    if not path.is_file():
        raise StartFehler(f"{case_file}: brief: Datei fehlt neben dem Fall")
    return path


def _check_case(programs, orte, case):
    """Urteil (bei einem Fehler ``None``) und Zeile des Berichts."""
    number = None
    try:
        number = orte.naechste_nummer()
        _start_run(orte, case)
        state = _require_halt(programs, orte, number)
        outcome = verdict(orte.laeufe / number, case.entries)
    except (StartFehler, OSError) as error:
        created = number and (orte.bewerbungen / number).is_dir()
        where = f" · Bewerbung {number}" if created else ""
        print(f"Fehler: {case.name}: {error}", file=sys.stderr, flush=True)
        return None, f"{case.name}: Fehler{where}: {error}"
    if outcome != HIT and state != _APPROVAL:
        outcome = f"{INCOMPLETE} (Halt: {state})"
    return outcome, f"{case.name}: {outcome} · Bewerbung {number}"


def _start_run(orte, case):
    """Wie ``revise NUMMER --nur-pruefen`` oder ``--brief DATEI``."""
    previous = frueher_lesen(orte, case.number, None, brief=case.letter)
    code = starten(
        orte, previous.stelle, previous.titel, orte.max_zeichen,
        previous.sprache, previous,
    )
    if code != 0:
        raise StartFehler(f"ki-dev endet mit Exitcode {code}")


def _require_halt(programs, orte, number):
    """Zustand, in dem der Lauf beim Menschen hält; sonst ist er gescheitert."""
    status = run_status(programs, orte, number)
    if status["status"] != WAITING:
        reason = status["reason"] or "ohne Grund"
        raise StartFehler(f"Lauf endet mit {status['status']}: {reason}")
    return status["state"]
