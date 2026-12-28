"""Suche in den Quellen des Menschen zu einem Einwand ohne Kandidaten; ohne KI.

Hat der Bestand des Laufs keine bessere Angabe, startet ``search_sources`` je
Vorschlag den Befehl ``bewerbung.run_investigation`` als eigenen Prozess; er
geht den Weg von ``untersuchen``. Seine Funde werden Kandidaten in
``data_proposals`` und bleiben unbestätigt, bis der Mensch zustimmt. Der
Vertrag der Ergebnisdatei steht hier, der Befehl nutzt ihn. Dieses Paket
importiert ``bewerbung`` nicht.
"""

import json
import os
import sys
from pathlib import Path

from plumbum import local
from plumbum.commands.processes import ProcessExecutionError

from .confirmed_entries import CONFIRMED_SCHEMA, DETAIL_FIELDS
from .data_concerns import NO_HITS, NO_SOURCES
from .store import AUSGABE_ORDNER
from .validierung import pruefen

ROOT = Path(__file__).resolve().parent.parent
COMMAND = "bewerbung.run_investigation"
MESSAGE_LINES = 5

# Ein Fund ohne Quelle und Zitat wäre kein Beleg.
ENTRIES_SCHEMA = {
    **CONFIRMED_SCHEMA, "items": {
        **CONFIRMED_SCHEMA["items"], "required": ["text", "quelle", "zitat"],
    },
}
RESULT_SCHEMA = {
    "type": "object",
    "description": "Objekt mit entweder number oder no_sources erwartet",
    "additionalProperties": False,
    "oneOf": [{"required": ["number"]}, {"required": ["no_sources"]}],
    "dependentRequired": {"entries": ["number"]},
    "properties": {
        # Nummer der Untersuchung; steht da, sobald sie beginnt.
        "number": {
            "type": "string", "pattern": r"\A[0-9]{4}\Z",
            "description": "vierstellige Nummer erwartet",
        },
        # Erst nach dem Ende; leer heißt: nichts Belegtes gefunden.
        "entries": ENTRIES_SCHEMA,
        "no_sources": {"const": True, "description": "true erwartet"},
    },
}


def search_sources(context):
    """Je Vorschlag ohne Kandidaten in den Quellen suchen; immer ``done``.

    Wiederholbar: Was der Befehl schon begonnen oder beendet hat, steht in
    der Ergebnisdatei im Arbeitsordner, und er liest es dort weiter.
    """
    data = context.inputs
    output = Path(os.path.abspath(context.workdir)) / AUSGABE_ORDNER
    # confirmed_file ist DATENORDNER/confirmed/NNNN.yaml.
    data_folder = Path(data["confirmed_file"]).parent.parent
    return {"event": "done", "data_proposals": [
        proposal if proposal["candidates"]
        else _searched(proposal, output, data_folder)
        for proposal in data["data_proposals"]
    ]}


def _searched(proposal, output, data_folder):
    """Der Vorschlag mit den Funden oder dem Grund, warum es keine gibt."""
    result_file = output / f"untersuchung-{proposal['number']}.json"
    _run_command(proposal, result_file, data_folder)
    result = read_result(result_file)
    if "no_sources" in result:
        return {**proposal, "search_note": NO_SOURCES}
    if "entries" not in result:
        raise ValueError(f"{result_file}: entries fehlt")
    candidates = [_candidate(entry) for entry in result["entries"]]
    return {
        **proposal, "candidates": candidates,
        "search_note": None if candidates else NO_HITS,
    }


def _run_command(proposal, result_file, data_folder):
    """Den Befehl ausführen; ein Fehler ist ein ``ValueError`` mit Meldung.

    Bewusst ohne Zeitgrenze: Eine Untersuchung begrenzen ``timeout_s`` je
    Aufruf und ``max_agent_calls`` der Vorlage
    ``bewerbung/investigate_profile.toml``; eine zweite Grenze hier bräche
    einen bezahlten Lauf ab.
    """
    name = f"Suche in den Quellen zu Frage {proposal['number']}"
    # Mit ``=``, damit eine Frage mit Strich am Anfang keine Option ist.
    command = local[sys.executable][[
        "-m", COMMAND, f"--question={proposal['search_question']}",
        f"--result={result_file}", f"--data={data_folder}",
    ]]
    try:
        with open(os.devnull, encoding="utf-8") as empty:
            command.run(retcode=0, timeout=None, cwd=ROOT, stdin=empty)
    except ProcessExecutionError as error:
        end = "\n".join(str(error.stderr).strip().splitlines()[-MESSAGE_LINES:])
        raise ValueError(
            f"{name} endet mit Exitcode {error.retcode}: {end}"
        ) from error
    except OSError as error:
        raise ValueError(
            f"{name} startet nicht: {error.strerror or type(error).__name__}"
        ) from error


def read_result(path):
    """Die geprüfte Ergebnisdatei; ein Fehler nennt Datei und Feldpfad."""
    try:
        result = json.loads(path.read_text("utf-8"))
    except OSError as error:
        raise ValueError(f"{path}: {error.strerror}") from error
    except ValueError:
        raise ValueError(f"{path}: kein gültiges JSON") from None
    try:
        pruefen(RESULT_SCHEMA, result)
    except ValueError as error:
        raise ValueError(f"{path}: {error}") from error
    return result


def write_result(path, result):
    """Das Ergebnis geprüft und atomar über eine temporäre Datei schreiben."""
    pruefen(RESULT_SCHEMA, result)
    temp = path.with_name(f".{path.name}.neu")
    try:
        temp.write_text(
            json.dumps(result, ensure_ascii=False, indent=2) + "\n", "utf-8",
        )
        temp.replace(path)
    finally:
        # Nach einem Fehler bleibt sonst die halbe Datei liegen.
        temp.unlink(missing_ok=True)


def _candidate(entry):
    return {
        "text": entry["text"],
        "evidence": {f: entry[f] for f in DETAIL_FIELDS if f in entry},
    }
