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
    except (ValueError, yaml.YAMLError):
        # ValueError: kein UTF-8 oder ein Datum, das es nicht gibt.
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
    entries = []
    for path in list_entry_files(folder, label):
        entries.extend(
            read_entries(path, schema, root, f"{label}/{path.name}")
        )
    return entries


def list_entry_files(folder, label):
    """Die Pfade ``folder/*.yaml``, sortiert; ohne Ordner leer."""
    if not os.path.lexists(folder):
        return []
    if not folder.is_dir():
        raise ValueError(f"{label} ist kein Ordner")
    return sorted(folder.glob("*.yaml"))


def dump_entries(entries):
    """Die Daten als YAML-Text, wie ``write_entries`` ihn schreibt."""
    return yaml.dump(
        entries, Dumper=_Dumper, allow_unicode=True, sort_keys=False,
    )


def write_entries(path, entries):
    """Die Daten atomar über eine temporäre Datei schreiben."""
    path.parent.mkdir(parents=True, exist_ok=True)
    temp = path.with_name(f".{path.name}.neu")
    try:
        temp.write_text(dump_entries(entries), encoding="utf-8")
        temp.replace(path)
    finally:
        # Nach einem Fehler bleibt sonst die halbe Datei liegen.
        temp.unlink(missing_ok=True)


class _Dumper(yaml.SafeDumper):
    """Wie ``safe_dump``, aber jeder Text bleibt beim Lesen wortgleich."""


def _represent_text(dumper, text):
    # Neben diesen Zeilentrennern fügt PyYAML sonst Leerzeichen ein; in
    # doppelten Anführungszeichen schreibt es sie als Escape.
    style = '"' if any(mark in text for mark in "\x85\u2028\u2029") else None
    return dumper.represent_scalar("tag:yaml.org,2002:str", text, style=style)


_Dumper.add_representer(str, _represent_text)
