"""Befehle ``objekte`` und ``suchen`` über den Datenordner, ohne KI.

Beide lesen jedes Objekt aller Arten (Schemas und Orte:
``bewerbung_ops.objects``). Eine ungültige Datei steht mit Feldpfad auf
stderr und hält die übrigen nicht auf; am Ende ist der Exitcode 1.
Fehlermeldungen nennen nie einen Textwert, auch keinen Verweis.
"""

import sys
from dataclasses import dataclass, field

from bewerbung_ops.objects import KINDS, object_files, read_object, references

from .daten import StartFehler


@dataclass(frozen=True)
class Stored:
    """Ein gültiges Objekt; ``file`` ist relativ zum Datenordner."""

    kind: str
    id: str
    file: str
    data: dict


@dataclass
class Index:
    """Gültige Objekte, alle vorhandenen ``ART:ID`` und die Fehler.

    ``present`` nennt auch ungültige Dateien: Ein Verweis darauf zeigt
    nicht ins Leere, der Fehler steht schon bei der Datei.
    """

    objects: list = field(default_factory=list)
    present: set = field(default_factory=set)
    errors: list = field(default_factory=list)


def count(orte):
    """Zahl der gültigen Objekte je Art; Exitcode 1 bei Fehlern."""
    index = _read_all(orte.daten)
    for kind in KINDS:
        print(f"{kind}: {sum(o.kind == kind for o in index.objects)}")
    return _report([*index.errors, *_dangling(index)])


def search(orte, text=None, kind=None, reference=None):
    """Objekte, auf die jede Angabe zutrifft; Exitcode 1 bei Fehlern."""
    if not text and kind is None and reference is None:
        raise StartFehler("suchen braucht TEXT, --art oder --verweis")
    index = _read_all(orte.daten)
    hits = [o for o in index.objects if _matches(o, text, kind, reference)]
    for hit in hits:
        print(f"{hit.kind}:{hit.id}  {hit.file}")
    if not hits:
        print("Kein Objekt gefunden.")
    return _report(index.errors)


def _read_all(data_folder):
    index = Index()
    for name, kind in KINDS.items():
        try:
            files = object_files(name, data_folder / kind.folder, kind.folder)
        except ValueError as error:
            index.errors.append(str(error))
            continue
        for object_id, path in files:
            index.present.add(f"{name}:{object_id}")
            file = kind.path(object_id)
            try:
                data = read_object(name, object_id, path, file)
            except ValueError as error:
                index.errors.append(str(error))
            else:
                index.objects.append(Stored(name, object_id, file, data))
    return index


def _dangling(index):
    """Meldung je Verweis, dessen Ziel es nicht gibt."""
    return [
        f"{stored.file}: {path}: Verweis ins Leere"
        for stored in index.objects
        for path, target in references(stored.kind, stored.data)
        if target not in index.present
    ]


def _matches(stored, text, kind, reference):
    if kind is not None and stored.kind != kind:
        return False
    if reference is not None and reference not in {
        target for _, target in references(stored.kind, stored.data)
    }:
        return False
    return not text or any(
        text.casefold() in value.casefold() for value in _texts(stored.data)
    )


def _texts(value):
    """Alle Textwerte, auch in Listen und inneren Objekten."""
    if isinstance(value, str):
        yield value
    elif isinstance(value, dict):
        for inner in value.values():
            yield from _texts(inner)
    elif isinstance(value, list):
        for inner in value:
            yield from _texts(inner)


def _report(errors):
    sys.stdout.flush()
    for error in errors:
        print(f"Fehler: {error}", file=sys.stderr)
    return 1 if errors else 0
