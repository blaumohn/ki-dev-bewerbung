"""Lesemappe für ``rat``: Kopien der Unterlagen und ``index.md`` dazu.

Nur diese Mappe sehen die Rollen. ``DOCUMENT_SETS`` ist die eine Stelle, die
sagt, was hineinkommt; ``advice.toml`` einer Art nennt den Namen:

- ``applicant`` (ohne Angabe): die Stelle, alle Lebenslauf-Fassungen und die
  bestätigten Angaben, die auch der Hauptablauf als bestätigt liest
  (``confirmed/*.yaml``).
- ``letter``: die Stelle und der fertige Brief einer Bewerbung, sonst nichts.

Unbestätigtes aus ``angaben/``, Antworten auf Vorabfragen, Anschreiben-Bögen
und Kontaktdaten kommen nie hinein.
"""

import shutil
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

from bewerbung_ops.confirmed_entries import read_confirmed_dir
from bewerbung_ops.letter_reading import (
    FOLDER,
    JOB_FILE,
    LETTER_FILE,
    split_letter,
)
from bewerbung_ops.store import ANSCHREIBEN_DATEI, AUSGABE_ORDNER

from .daten import (
    StartFehler,
    _datei_oder_ordner,
    _datei_pruefen,
    _frueheren_dateien,
)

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


def documents(orte, name, job, application):
    """Alle Unterlagen aus ``DOCUMENT_SETS[name]``, geprüft.

    ``job`` ist die Datei der Stelle, ``application`` der Ordner der
    Bewerbung oder ``None``, wenn das Ziel eine Stellendatei ist.
    """
    _datei_pruefen(job)
    return [
        Document(JOB_FILE, "Stelle", job),
        *DOCUMENT_SETS[name](orte, job, application),
    ]


def _applicant(orte, _job, _application):
    return [*_resumes(orte.daten), *_confirmed(orte.confirmed)]


def _letter(_orte, job, application):
    """Der fertige Brief; er braucht eine Bewerbung und einen Absatz."""
    if application is None:
        raise StartFehler(
            f"{job}: ZIEL muss hier die Nummer einer Bewerbung sein; ohne "
            "Bewerbung gibt es keinen Brief"
        )
    letter = application / AUSGABE_ORDNER / ANSCHREIBEN_DATEI
    _datei_pruefen(letter)
    _utf8_text(job)
    paragraphs, _ = split_letter(_utf8_text(letter))
    if not paragraphs:
        raise StartFehler(
            f"{letter} enthält keinen Absatz: Kein Block endet auf Punkt, "
            "Ausrufe- oder Fragezeichen oder ist eine Aufzählung"
        )
    return [Document(LETTER_FILE, "Brief", letter)]


def _utf8_text(path):
    try:
        return path.read_text("utf-8")
    except UnicodeDecodeError as error:
        raise StartFehler(f"{path} ist kein UTF-8-Text") from error


APPLICANT = "applicant"
# Je Name die Unterlagen neben der Stelle.
DOCUMENT_SETS = {APPLICANT: _applicant, "letter": _letter}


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
