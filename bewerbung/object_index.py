"""Befehle ``objekte``, ``suchen`` und ``zeigen`` über den Bestand, ohne KI.

Fehlermeldungen nennen nie einen Textwert, auch keinen Verweis.
"""

import sys

from bewerbung_ops.entry_files import dump_entries
from bewerbung_ops.objects import (
    check_objects,
    count_objects,
    read_object,
    search_objects,
    store_exists,
)

from .daten import StartFehler


def count(orte):
    """Zahl der Objekte je Art; Exitcode 1 bei Verstößen."""
    try:
        numbers = count_objects(orte.daten)
        errors = check_objects(orte.daten)
    except ValueError as error:
        raise StartFehler(str(error)) from error
    for kind, number in numbers.items():
        print(f"{kind}: {number}")
    if not store_exists(orte.daten):
        print("Es gibt noch keine Datenbank; sie entsteht mit dem ersten Objekt.")
    sys.stdout.flush()
    for error in errors:
        print(f"Fehler: {error}", file=sys.stderr)
    return 1 if errors else 0


def search(orte, text=None, kind=None, reference=None):
    """``ART:ID`` je Objekt, auf das jede Angabe zutrifft."""
    if not text and kind is None and reference is None:
        raise StartFehler("suchen braucht TEXT, --art oder --verweis")
    try:
        hits = search_objects(orte.daten, text or None, kind, reference)
    except ValueError as error:
        raise StartFehler(str(error)) from error
    print(*hits or ["Kein Objekt gefunden."], sep="\n", flush=True)
    return 0


def show(orte, reference):
    """Das Objekt ``ART:ID`` als YAML."""
    try:
        data = read_object(orte.daten, reference)
    except ValueError as error:
        raise StartFehler(str(error)) from error
    print(dump_entries(data), end="", flush=True)
    return 0
