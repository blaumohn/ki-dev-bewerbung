"""Projektdateien ``projekte/NAME.yaml`` im Lauf lesen; ohne KI.

Eine Projektdatei ist ein Objekt der Art ``projekt`` (Schema:
``objects``). Der Befehl ``projekte`` schreibt sie aus den Git-Repos des
Bewerbers: Text der README, Sprachen je Ordner und Paketdateien, je mit
Fundstelle, dazu der gelesene Commit. Sie enthalten keine Aussage über den
Bewerber. Meldungen nennen Datei und Feldpfad, nie einen Wert.
"""

from pathlib import Path

from .objects import object_files, read_object

# Ort der Kopien im Arbeitsordner einer Bewerbung.
PROJECT_FOLDER = "eingabe/projekte"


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


def project_list(workdir):
    """Je Projektdatei der Bewerbung ``path``, ``name`` und ``chars``."""
    folder = Path(workdir) / PROJECT_FOLDER
    return [
        {
            "path": f"{PROJECT_FOLDER}/{name}.yaml", "name": name,
            "chars": len((folder / f"{name}.yaml").read_text("utf-8")),
        }
        for name in read_project_dir(folder, PROJECT_FOLDER)
    ]
