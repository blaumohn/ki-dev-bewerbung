"""Suche des Ablaufs in den Quellen: ``python -m bewerbung.run_investigation``.

``bewerbung_ops.source_search`` ruft den Befehl zu einem Einwand auf, zu dem der
Bestand des Laufs nichts Besseres hat. Er geht den Weg von ``untersuchen``
und legt sein Ergebnis zusätzlich in ``--result`` ab. Die Nummer steht dort,
bevor die Untersuchung startet; ein zweiter Aufruf liest sie darum weiter,
statt noch einmal zu bezahlen.
"""

import argparse
import os
import sys
from functools import partial
from pathlib import Path

from bewerbung_ops.entry_files import read_entries
from bewerbung_ops.source_search import (
    ENTRIES_SCHEMA,
    read_result,
    write_result,
)

from .daten import StartFehler, orte_lesen
from .investigate import investigate, resume


def main(arguments=None):
    options = _parser().parse_args(arguments)
    try:
        orte = orte_lesen()
        _check_paths(options, orte)
        return _run(orte, options.question, Path(options.result))
    except (StartFehler, OSError) as error:
        print(f"Fehler: {error}", file=sys.stderr)
        return 1


def _parser():
    parser = argparse.ArgumentParser(
        prog="python -m bewerbung.run_investigation",
    )
    parser.add_argument(
        "--question", required=True, help="Was untersucht werden soll",
    )
    parser.add_argument(
        "--result", required=True, help="Ergebnisdatei, absoluter Pfad",
    )
    parser.add_argument(
        "--data", required=True,
        help="Datenordner des Laufs; muss der aus config.toml sein",
    )
    return parser


def _check_paths(options, orte):
    """Ein relativer Pfad führte ins Paket, ein anderer Datenordner zu fremden
    Quellen und Läufen."""
    if not os.path.isabs(options.result):
        raise StartFehler(
            f"--result braucht einen absoluten Pfad: {options.result}"
        )
    if Path(options.data).resolve() != orte.daten.resolve():
        raise StartFehler(
            f"--data {options.data} ist nicht der Datenordner aus "
            f"{orte.config}: {orte.daten}"
        )


def _run(orte, question, result_file):
    """Beginnen oder weiterlesen, dann die Einträge ins Ergebnis schreiben."""
    earlier = _earlier_result(result_file)
    if "entries" in earlier:
        return 0
    if "number" in earlier:
        # Ohne angaben/NNNN.yaml den Lauf einlesen wie --weiter NNNN.
        if not _entries_file(orte, earlier["number"]).exists():
            resume(orte, earlier["number"])
    elif not orte.quellen:
        write_result(result_file, {"no_sources": True})
        return 0
    else:
        investigate(orte, question, partial(_note_start, result_file))
    _add_entries(orte, result_file)
    return 0


def _note_start(result_file, number, created):
    write_result(result_file, {"number": number})
    created.append(result_file)


def _add_entries(orte, result_file):
    number = _earlier_result(result_file)["number"]
    try:
        entries = read_entries(
            _entries_file(orte, number), ENTRIES_SCHEMA, "angaben",
        )
    except ValueError as error:
        raise StartFehler(str(error)) from error
    write_result(result_file, {"number": number, "entries": entries})


def _earlier_result(result_file):
    """Was schon in der Ergebnisdatei steht; ohne Datei leer."""
    if not os.path.lexists(result_file):
        return {}
    try:
        return read_result(result_file)
    except ValueError as error:
        raise StartFehler(str(error)) from error


def _entries_file(orte, number):
    """Ohne belegte Aussage gibt es die Datei auch nach dem Ende nicht."""
    return orte.daten / "angaben" / f"{number}.yaml"


if __name__ == "__main__":
    sys.exit(main())
