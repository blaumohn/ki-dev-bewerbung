"""Projektdateien ``projekte/NAME.yaml``: Vertrag und Lesen; ohne KI.

Der Befehl ``projekte`` schreibt sie aus den Git-Repos des Bewerbers: Text
der README, Sprachen je Ordner und Paketdateien, je mit Fundstelle, dazu der
gelesene Commit. Sie enthalten keine Aussage über den Bewerber. Meldungen
nennen Datei und Feldpfad, nie einen Wert.
"""

import os
import re
from pathlib import Path

from .entry_files import read_entries

# Ort der Kopien im Arbeitsordner einer Bewerbung.
PROJECT_FOLDER = "eingabe/projekte"
# Ein Name ist zugleich der Dateiname ohne Endung.
PROJECT_NAME = re.compile(r"[\w-]+")

_TEXT = {
    "type": "string", "minLength": 1,
    "description": "nicht leerer Text erwartet",
}


def _record(**fields):
    """Objekt, in dem jedes Feld Pflicht und kein weiteres erlaubt ist."""
    return {
        "type": "object", "description": "Objekt erwartet",
        "required": list(fields), "additionalProperties": False,
        "properties": fields,
    }


def _list(items):
    return {"type": "array", "description": "Liste erwartet", "items": items}


PROJECT_SCHEMA = _record(
    name={
        "type": "string", "pattern": rf"^{PROJECT_NAME.pattern}\Z",
        "description": "Name aus Buchstaben, Ziffern, Binde- und "
                       "Unterstrich erwartet",
    },
    commit={
        "type": "string", "pattern": r"^[0-9a-f]{40}\Z",
        "description": "40 Hexzeichen erwartet",
    },
    date={
        "type": "string", "pattern": r"^[0-9]{4}-[0-9]{2}-[0-9]{2}\Z",
        "description": "Tag als Text JJJJ-MM-TT erwartet",
    },
    passages=_list(_record(
        source={
            "type": "string",
            "pattern": r"^[\s\S]+:[1-9][0-9]*(?:-[1-9][0-9]*)?\Z",
            "description": "PFAD:ZEILE oder PFAD:VON-BIS erwartet",
        },
        section={
            "type": ["string", "null"], "minLength": 1,
            "description": "nicht leerer Text oder null erwartet",
        },
        text=_TEXT,
    )),
    parts=_list(_record(
        path=_TEXT, language=_TEXT,
        files={
            "type": "integer", "minimum": 1,
            "description": "ganze Zahl ab 1 erwartet",
        },
        source=_TEXT,
    )),
    packages=_list(_TEXT),
)


def read_project_dir(folder, label):
    """Inhalt je Name aus ``folder/*.yaml``, nach Dateinamen sortiert.

    Jede Datei wird geprüft, auch dass ``name`` ihr Dateiname ist. Ohne
    Ordner leer. Meldungen nennen ``label/DATEI``.
    """
    if not os.path.lexists(folder):
        return {}
    if not folder.is_dir():
        raise ValueError(f"{label} ist kein Ordner")
    projects = {}
    for path in sorted(folder.glob("*.yaml")):
        file = f"{label}/{path.name}"
        project = read_entries(path, PROJECT_SCHEMA, "project", file)
        if project["name"] != path.stem:
            raise ValueError(f"{file}: project.name: nicht der Dateiname")
        projects[path.stem] = project
    return projects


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
