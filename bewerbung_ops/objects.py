"""Objekte im Datenordner: Arten, Orte, Schemas und Verweise; ohne KI.

Jedes Objekt ist eine YAML-Datei mit ``art`` und ``id``. ``id`` ist der
Dateiname ohne Endung, bei einer Akte der Name ihres Ordners. Ein Objekt
nennt ein anderes mit dem Text ``ART:ID``; welche Felder das sind, steht nur
im Schema (``REFERS_TO``). Meldungen nennen Datei und Feldpfad, nie einen
Wert.
"""

import os
import re
from dataclasses import dataclass
from datetime import date

from .confirmed_entries import SCOPES
from .entry_files import read_entries, write_entries
from .sprachen import SPRACHE_SCHEMA
from .validierung import pruefen

# Eine ``id`` ist zugleich ein Datei- oder Ordnername.
OBJECT_ID = re.compile(r"[\w-]+")
# Schlüssel im Schema eines Verweises: die Arten, auf die er zeigen darf.
REFERS_TO = "refers_to"
# Die Werte von ``status`` einer Aussage.
OPEN, CONFIRMED, REJECTED = "offen", "bestaetigt", "abgelehnt"
# Wie Ausgaben und Übergaben sie nennen.
STATUS_LABELS = {OPEN: "offen", CONFIRMED: "bestätigt", REJECTED: "abgelehnt"}


@dataclass(frozen=True)
class Kind:
    """Ort und Schema einer Art.

    Ohne ``file`` liegt ein Objekt in ``folder/ID.yaml``, sonst in
    ``folder/ID/file``.
    """

    folder: str
    schema: dict
    file: str | None = None

    def path(self, object_id):
        """Pfad des Objekts relativ zum Datenordner."""
        name = f"{object_id}/{self.file}" if self.file else f"{object_id}.yaml"
        return f"{self.folder}/{name}"


# Bausteine der Schemas
_TEXT = {
    "type": "string", "minLength": 1,
    "description": "nicht leerer Text erwartet",
}
_DAY = {
    "type": "string", "pattern": r"^[0-9]{4}-[0-9]{2}-[0-9]{2}\Z",
    "description": "Tag als Text JJJJ-MM-TT erwartet",
}
_COMMIT = {
    "type": "string", "pattern": r"^[0-9a-f]{40}\Z",
    "description": "40 Hexzeichen erwartet",
}


def _record(required, optional=None):
    """Objekt aus Pflichtfeldern und freiwilligen; kein weiteres erlaubt."""
    return {
        "type": "object", "description": "Objekt erwartet",
        "required": list(required), "additionalProperties": False,
        "properties": {**required, **(optional or {})},
    }


def _list(items):
    return {"type": "array", "description": "Liste erwartet", "items": items}


def _one_of(*values):
    return {
        "enum": list(values),
        "description": f"einer von {', '.join(values)} erwartet",
    }


def _reference(*kinds):
    return {
        "type": "string",
        "pattern": rf"^(?:{'|'.join(kinds)}):{OBJECT_ID.pattern}\Z",
        "description": "Verweis "
                       f"{' oder '.join(f'{kind}:ID' for kind in kinds)} erwartet",
        REFERS_TO: list(kinds),
    }


def _object(kind, required, optional=None):
    """Schema einer Art: ``art`` und ``id`` stehen vor ihren Feldern."""
    head = {
        "art": {"const": kind, "description": f"{kind} erwartet"},
        "id": {
            "type": "string", "pattern": rf"^{OBJECT_ID.pattern}\Z",
            "description": "Name aus Buchstaben, Ziffern, Binde- und "
                           "Unterstrich erwartet",
        },
    }
    return _record({**head, **required}, optional)


# Schemas je Art
_APPLICATION = _object(
    "bewerbung",
    {"titel": _TEXT, "angelegt": _DAY, "stelle": _reference("stelle")},
    {
        "firma": _TEXT, "sprache": SPRACHE_SCHEMA,
        "vorher": _reference("bewerbung"),
    },
)
_JOB = _object(
    "stelle",
    {"text": _TEXT},
    {"firma": _TEXT, "titel": _TEXT, "url": _TEXT, "firmenseite": _TEXT},
)
_SOURCE = _object(
    "quelle",
    {
        "typ": _one_of("projekt", "empfehlung", "aeusserung", "dokument"),
        "titel": _TEXT,
    },
    {
        "projekt": _reference("projekt"), "frage": _TEXT,
        # Name aus [quellen]; ``fundstelle`` ist dann PFAD[:ZEILEN] darin.
        "ordner": _TEXT,
        "fundstelle": _TEXT, "zitat": _TEXT,
        # Tag, an dem das Zitat zuletzt an der Fundstelle stand.
        "gefunden": _DAY,
        "datum": _DAY, "commit": _COMMIT,
    },
)
_CLAIM = _object(
    "aussage",
    {"text": _TEXT, "status": _one_of(OPEN, CONFIRMED, REJECTED)},
    {
        "typ": _one_of("rolle", "tatsache", "zahl"),
        "umfang": _one_of(*SCOPES), "datum": _DAY, "commit": _COMMIT,
        "projekt": _reference("projekt"),
        "quellen": _list(_reference("quelle", "projekt")),
        # Ersetzte Wortlaute, der älteste zuerst.
        "frueher": _list(_TEXT),
        # Nur der Mensch urteilt (Befehl ``urteil``).
        "urteil": _record({"grund": _TEXT, "datum": _DAY}),
    },
)
_PASSAGE = _record({
    "source": {
        "type": "string",
        "pattern": r"^[\s\S]+:[1-9][0-9]*(?:-[1-9][0-9]*)?\Z",
        "description": "PFAD:ZEILE oder PFAD:VON-BIS erwartet",
    },
    "section": {
        "type": ["string", "null"], "minLength": 1,
        "description": "nicht leerer Text oder null erwartet",
    },
    "text": _TEXT,
})
_PART = _record({
    "path": _TEXT, "language": _TEXT,
    "files": {
        "type": "integer", "minimum": 1,
        "description": "ganze Zahl ab 1 erwartet",
    },
    "source": _TEXT,
})
_PROJECT = _object("projekt", {
    "commit": _COMMIT, "date": _DAY, "passages": _list(_PASSAGE),
    "parts": _list(_PART), "packages": _list(_TEXT),
})

KINDS = {
    "bewerbung": Kind("bewerbungen", _APPLICATION, file="akte.yaml"),
    "stelle": Kind("stellen", _JOB),
    "quelle": Kind("quellen", _SOURCE),
    "aussage": Kind("aussagen", _CLAIM),
    "projekt": Kind("projekte", _PROJECT),
}
_REFERENCE = re.compile(rf"(?:{'|'.join(KINDS)}):{OBJECT_ID.pattern}")


def object_files(kind, folder, label):
    """``id`` und Pfad je Datei der Art in ``folder``, sortiert.

    Andere Dateien zählen nicht. Ohne Ordner ist die Liste leer; ``label``
    ist sein Name in der Meldung.
    """
    if not os.path.lexists(folder):
        return []
    if not folder.is_dir():
        raise ValueError(f"{label} ist kein Ordner")
    file = KINDS[kind].file
    if file is None:
        return [(path.stem, path) for path in sorted(folder.glob("*.yaml"))]
    return [
        (path.name, path / file) for path in sorted(folder.iterdir())
        if os.path.lexists(path / file)
    ]


def read_object(kind, object_id, path, label, root=""):
    """Das geprüfte Objekt aus ``path``; ``object_id`` nennt sein Ort.

    Meldungen nennen ``label`` und den Feldpfad ab ``root``.
    """
    data = read_entries(path, KINDS[kind].schema, root, label)
    if data["id"] != object_id:
        place = "Ordnername" if KINDS[kind].file else "Dateiname"
        field = f"{root}.id" if root else "id"
        raise ValueError(f"{label}: {field}: nicht der {place}")
    return data


def write_object(data_folder, data, root=""):
    """Das Objekt prüfen und an seinen Ort schreiben; gibt den Pfad zurück."""
    kind = KINDS[data["art"]]
    pruefen(kind.schema, data, root)
    path = data_folder / kind.path(data["id"])
    write_entries(path, data)
    return path


def references(kind, data):
    """Feldpfad und Verweis ``ART:ID`` je Verweis eines geprüften Objekts."""
    return list(_references(KINDS[kind].schema, data, ()))


def _references(schema, value, path):
    if REFERS_TO in schema:
        yield ".".join(path), value
    for name, field in schema.get("properties", {}).items():
        if name in value:
            yield from _references(field, value[name], (*path, name))
    if "items" in schema:
        for number, item in enumerate(value):
            yield from _references(schema["items"], item, (*path, str(number)))


def today():
    """Der heutige Tag in der Form der Felder ``datum`` und ``gefunden``."""
    return date.today().isoformat()  # noqa: DTZ011  (Ortszeit des Anwenders)


def is_reference(text):
    """Ob ``text`` die Form ``ART:ID`` mit einer bekannten Art hat."""
    return _REFERENCE.fullmatch(text) is not None
