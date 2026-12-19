"""YAML-Listen im Datenordner prüfen, lesen und schreiben; ohne KI.

So liegen die bestätigten Angaben (``confirmed/``) und die Antworten auf
die Vorabfragen (``antworten/``). Jeder Aufrufer bringt das Schema seiner
Liste mit. Meldungen nennen Datei und Feldpfad, nie einen Wert.
"""

import os

import yaml

from .validierung import pruefen


def read_entries(path, schema, root, name=None):
    """Einträge der Datei; ohne Datei leer, ungültig ist ein Fehler.

    Die Meldungen nennen die Datei (``name``, sonst ``path``) und den
    Feldpfad ab ``root``; bei YAML- und Zeichenfehlern fehlt darum auch die
    Meldung der Bibliothek.
    """
    name = name or path
    if not path.exists() and not path.is_symlink():
        return []
    try:
        data = yaml.safe_load(path.read_text(encoding="utf-8"))
    except OSError as error:
        raise ValueError(f"{name} nicht lesbar: {error.strerror}") from error
    except (UnicodeDecodeError, yaml.YAMLError):
        raise ValueError(f"{name} ist kein gültiges YAML") from None
    try:
        pruefen(schema, data, root)
    except ValueError as error:
        raise ValueError(f"{name}: {error}") from error
    return data


def read_entry_dir(folder, label, schema, root):
    """Die Einträge aller ``folder/*.yaml``, nach Dateinamen sortiert.

    Jede Datei wird geprüft. Ohne Ordner ist die Liste leer. Meldungen
    nennen ``label/DATEI``.
    """
    if not os.path.lexists(folder):
        return []
    if not folder.is_dir():
        raise ValueError(f"{label} ist kein Ordner")
    entries = []
    for path in sorted(folder.glob("*.yaml")):
        entries.extend(
            read_entries(path, schema, root, f"{label}/{path.name}")
        )
    return entries


def write_entries(path, entries):
    """Die Liste atomar über eine temporäre Datei schreiben."""
    path.parent.mkdir(parents=True, exist_ok=True)
    temp = path.with_name(f".{path.name}.neu")
    try:
        temp.write_text(
            yaml.safe_dump(entries, allow_unicode=True, sort_keys=False),
            encoding="utf-8",
        )
        temp.replace(path)
    finally:
        # Nach einem Fehler bleibt sonst die halbe Datei liegen.
        temp.unlink(missing_ok=True)
