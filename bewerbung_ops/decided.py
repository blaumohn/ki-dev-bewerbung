"""Entschiedene Punkte für den HR-Leser; ohne Ein- und Ausgabe prüfbar.

Das Paket liefert ``decided.yaml``; dazu kommt freiwillig
``anschreiben/entschieden.yaml`` des Datenordners. Beide sind eine Liste
aus ``id`` und ``text``; jede ``id`` kommt nur einmal vor.
"""

from pathlib import Path

import yaml

from .validierung import pruefen

PACKAGE_FILE = Path(__file__).with_name("decided.yaml")

_TEXT = {
    "type": "string", "pattern": r"\S",
    "description": "nicht leerer Text erwartet",
}

DECIDED_SCHEMA = {
    "type": "array", "description": "Liste erwartet",
    "items": {
        "type": "object", "description": "Objekt erwartet",
        "required": ["id", "text"], "additionalProperties": False,
        "properties": {"id": _TEXT, "text": _TEXT},
    },
}


def decided_points(user_text=None, user_name=None):
    """Die Punkte des Pakets, dahinter die aus ``user_text``.

    ``user_name`` ist der Name der Datei für die Meldung; ein Fehler ist
    ein ``ValueError`` mit Dateiname und Feldpfad, nie mit einem Wert.
    """
    package = PACKAGE_FILE.read_text(encoding="utf-8")
    points = _parse(package, PACKAGE_FILE.name, set())
    if user_text is None:
        return points
    known = {point["id"] for point in points}
    return [*points, *_parse(user_text, user_name, known)]


def _parse(text, name, known):
    try:
        data = yaml.safe_load(text)
    # ValueError: etwa ein unmögliches Datum.
    except (yaml.YAMLError, ValueError):
        raise ValueError(f"{name} ist kein gültiges YAML") from None
    try:
        pruefen(DECIDED_SCHEMA, data, "entschieden")
    except ValueError as error:
        raise ValueError(f"{name}: {error}") from error
    seen = set(known)
    for number, point in enumerate(data):
        if point["id"] in seen:
            raise ValueError(f"{name}: entschieden.{number}.id: doppelte id")
        seen.add(point["id"])
    return data
