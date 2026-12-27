"""Bausteine der JSON Schemas für Kopien eines Laufs unter ``eingabe/``.

Für gespeicherte Objekte gilt dagegen das Schema der Datenbank
(``object_schema/``).
"""

from .objects import OBJECT_ID

TEXT = {
    "type": "string", "minLength": 1,
    "description": "nicht leerer Text erwartet",
}
IDENTIFIER = {
    "type": "string", "pattern": rf"^{OBJECT_ID.pattern}\Z",
    "description": "Name aus Buchstaben, Ziffern, Binde- und Unterstrich erwartet",
}


def constant(value):
    return {"const": value, "description": f"{value} erwartet"}


def list_of(items):
    return {"type": "array", "description": "Liste erwartet", "items": items}


def record(required, optional=None):
    """Objekt aus Pflichtfeldern und freiwilligen; kein weiteres erlaubt."""
    return {
        "type": "object", "description": "Objekt erwartet",
        "required": list(required), "additionalProperties": False,
        "properties": {**required, **(optional or {})},
    }
