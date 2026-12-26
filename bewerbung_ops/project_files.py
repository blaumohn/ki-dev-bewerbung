"""Projektdateien ``projekte/NAME.yaml`` im Lauf lesen und belegen; ohne KI.

Eine Projektdatei ist ein Objekt der Art ``projekt`` (Schema:
``objects``). Der Befehl ``projekte`` schreibt sie aus den Git-Repos des
Bewerbers: Text der README, Sprachen je Ordner und Paketdateien, je mit
Fundstelle, dazu der gelesene Commit. Sie enthalten keine Aussage über den
Bewerber. Meldungen zum Einlesen nennen Datei und Feldpfad, nie einen Wert.

Als Beleg nennt ``projekt:NAME:FUNDSTELLE`` eine Textstelle (``passages``)
mit ihrer ``source``, etwa ``projekt:kiesel:README.md:3-4``. Sie gilt für den
Commit, der in der Datei steht.
"""

from pathlib import Path

from .objects import object_files, read_object
from .quotes import quoted_in

# Ort der Kopien im Arbeitsordner einer Bewerbung.
PROJECT_FOLDER = "eingabe/projekte"
# Anfang eines Verweises auf eine Textstelle: ``ART:`` vor der ``id``.
PROJECT_PREFIX = "projekt:"
SHORT_COMMIT = 7


def read_project_dir(folder, label):
    """Inhalt je ``id`` aus ``folder/*.yaml``, nach Dateinamen sortiert.

    Jede Datei wird geprüft, auch dass ``id`` ihr Dateiname ist. Ohne
    Ordner leer. Meldungen nennen ``label/DATEI``.
    """
    return {
        name: read_object(
            "projekt", name, path, f"{label}/{path.name}", "project",
        )
        for name, path in object_files("projekt", folder, label)
    }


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
