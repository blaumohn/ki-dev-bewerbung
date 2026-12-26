"""Lesemappe für ``rat``: Kopien der Unterlagen und ``index.md`` dazu.

Nur diese Mappe sehen die Rollen. ``documents`` ist die eine Stelle, die
sagt, was hineinkommt: die Stelle, alle Lebenslauf-Fassungen und die
bestätigten Angaben, die auch der Hauptablauf als bestätigt liest
(``confirmed/*.yaml``). Unbestätigtes aus ``angaben/``, Antworten auf
Vorabfragen, Anschreiben-Bögen und Kontaktdaten kommen nicht hinein.
"""

import shutil
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

from bewerbung_ops.confirmed_entries import read_confirmed_dir

from .daten import (
    StartFehler,
    _datei_oder_ordner,
    _datei_pruefen,
    _frueheren_dateien,
)

FOLDER = "lesemappe"
INDEX_FILE = "index.md"


@dataclass(frozen=True)
class Document:
    """Eine Unterlage: Name in der Mappe, Art und Quelldatei."""

    name: str
    label: str
    source: Path

    @property
    def changed(self):
        """Tag der letzten Änderung der Quelldatei, Ortszeit."""
        moment = datetime.fromtimestamp(self.source.stat().st_mtime).astimezone()
        return moment.date().isoformat()


def documents(orte, job):
    """Alle Unterlagen, geprüft; ``job`` ist die Datei der Stelle."""
    _datei_pruefen(job)
    return [
        Document("stelle.md", "Stelle", job),
        *_resumes(orte.daten),
        *_confirmed(orte.confirmed),
    ]


def _resumes(data):
    """Die Fassungen wie im Hauptablauf: eine Datei oder ``lebenslauf/*.yaml``."""
    found = _datei_oder_ordner(data, "lebenslauf", "yaml", "YAML")
    files = sorted(found.glob("*.yaml")) if found.is_dir() else [found]
    return [
        Document(str(file.relative_to(data)), "Lebenslauf-Fassung", file)
        for file in files
    ]


def _confirmed(folder):
    files = _frueheren_dateien(folder).values()
    try:
        read_confirmed_dir(folder, str(folder))
    except ValueError as error:
        raise StartFehler(str(error)) from error
    return [
        Document(f"{folder.name}/{file.name}", "bestätigte Angaben", file)
        for file in files
    ]


def write_folder(target, found):
    """Mappe ``target`` mit Kopien und dem Tag der letzten Änderung je Datei."""
    target.mkdir()
    for document in found:
        copy = target / document.name
        copy.parent.mkdir(exist_ok=True)
        shutil.copyfile(document.source, copy)
    lines = [f"- `{d.name}`: {_describe(d)}" for d in found]
    (target / INDEX_FILE).write_text(
        "\n".join(["# Lesemappe", "", *lines, ""]), "utf-8"
    )


def source_refs(found):
    """Je Datei ihr Pfad im Container mit Art und Tag."""
    root = f"/references/{FOLDER}"
    return [
        f"Verzeichnis: {root}/{INDEX_FILE}",
        *(f"{root}/{d.name}: {_describe(d)}" for d in found),
    ]


def _describe(document):
    return f"{document.label}, letzte Änderung {document.changed}"
