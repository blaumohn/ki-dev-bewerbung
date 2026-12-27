"""Projektdateien ``projekte/NAME.yaml`` im Lauf lesen und belegen; ohne KI.

Eine Projektdatei ist die Kopie eines Objekts der Art ``projekt``; der
Startbefehl schreibt sie. Sie nennt aus einem Git-Repo des Bewerbers den Text
der README, Sprachen je Ordner und Paketdateien, je mit Fundstelle, dazu den
gelesenen Commit. Sie enthält keine Aussage über den Bewerber. Meldungen zum Einlesen nennen Datei und Feldpfad, nie einen Wert.

Als Beleg nennt ``projekt:NAME:FUNDSTELLE`` eine Textstelle (``passages``)
mit ihrer ``source``, etwa ``projekt:kiesel:README.md:3-4``. Sie gilt für den
Commit, der in der Datei steht.
"""

from pathlib import Path

from .contract_parts import IDENTIFIER, TEXT, constant, list_of, record
from .entry_files import list_entry_files, read_entries
from .quotes import quoted_in

# Ort der Kopien im Arbeitsordner einer Bewerbung.
PROJECT_FOLDER = "eingabe/projekte"
# Anfang eines Verweises auf eine Textstelle: ``ART:`` vor der ``id``.
PROJECT_PREFIX = "projekt:"
SHORT_COMMIT = 7
_ROOT = "project"

PROJECT_SCHEMA = record({
    "art": constant("projekt"), "id": IDENTIFIER,
    "commit": {
        "type": "string", "pattern": r"^[0-9a-f]{40}\Z",
        "description": "40 Hexzeichen erwartet",
    },
    "date": {
        "type": "string", "pattern": r"^[0-9]{4}-[0-9]{2}-[0-9]{2}\Z",
        "description": "Tag als Text JJJJ-MM-TT erwartet",
    },
    "passages": list_of(record({
        "source": {
            "type": "string",
            "pattern": r"^[\s\S]+:[1-9][0-9]*(?:-[1-9][0-9]*)?\Z",
            "description": "PFAD:ZEILE oder PFAD:VON-BIS erwartet",
        },
        "section": {
            "type": ["string", "null"], "minLength": 1,
            "description": "nicht leerer Text oder null erwartet",
        },
        "text": TEXT,
    })),
    "parts": list_of(record({
        "path": TEXT, "language": TEXT,
        "files": {
            "type": "integer", "minimum": 1,
            "description": "ganze Zahl ab 1 erwartet",
        },
        "source": TEXT,
    })),
    "packages": list_of(TEXT),
})


def read_project_dir(folder, label):
    """Inhalt je ``id`` aus ``folder/*.yaml``, nach Dateinamen sortiert.

    Jede Datei wird geprüft, auch dass ``id`` ihr Dateiname ist. Ohne
    Ordner leer. Meldungen nennen ``label/DATEI``.
    """
    return {
        path.stem: _read_project(path, f"{label}/{path.name}")
        for path in list_entry_files(folder, label)
    }


def _read_project(path, name):
    project = read_entries(path, PROJECT_SCHEMA, _ROOT, name)
    if project["id"] != path.stem:
        raise ValueError(f"{name}: {_ROOT}.id: nicht der Dateiname")
    return project


def read_projects(workdir):
    """Die Projektdateien der Bewerbung je Name, ohne Ordner leer."""
    return read_project_dir(Path(workdir) / PROJECT_FOLDER, PROJECT_FOLDER)


def project_list(workdir):
    """Je Projektdatei der Bewerbung ``path``, ``name`` und ``chars``."""
    folder = Path(workdir) / PROJECT_FOLDER
    return [
        {
            "path": f"{PROJECT_FOLDER}/{name}.yaml", "name": name,
            "chars": len((folder / f"{name}.yaml").read_text("utf-8")),
        }
        for name in read_projects(workdir)
    ]


def evidence_problem(projects, reference, value):
    """Meldung zu einem Beleg mit ``PROJECT_PREFIX`` oder ``None``.

    ``value`` ist ein Zitat aus der genannten Stelle, Leerraum zählt nicht;
    ein Teil der Stelle genügt.
    """
    name, _ = _split(reference)
    if name not in projects:
        return f"Beleg {reference} nennt ein Projekt ohne Projektdatei"
    found = locate(projects, reference)
    if found is None:
        return (
            f"Beleg {reference} nennt keine Fundstelle der Projektdatei; "
            "erlaubt ist nur die source einer Textstelle unter passages"
        )
    if not isinstance(value, str) or not quoted_in(value, found["text"]):
        return (
            f"Beleg {reference} enthält den angegebenen wert nicht "
            "wörtlich; zitiere aus genau dieser Textstelle"
        )
    return None


def locate(projects, reference):
    """``origin`` und ``text`` der Textstelle zum Verweis oder ``None``."""
    if not reference.startswith(PROJECT_PREFIX):
        return None
    name, source = _split(reference)
    if name not in projects:
        return None
    project = projects[name]
    for passage in project["passages"]:
        if passage["source"] == source:
            commit = project["commit"][:SHORT_COMMIT]
            return {
                "origin": f"Projekt {name}, {source} (Commit {commit})",
                "text": passage["text"],
            }
    return None


def _split(reference):
    """Name und Fundstelle; die Fundstelle enthält selbst Doppelpunkte."""
    name, _, source = reference.removeprefix(PROJECT_PREFIX).partition(":")
    return name, source
