"""Objekte im Datenordner: Begriffe und der Zugriff auf ihren Bestand; ohne KI.

Ein Objekt ist ein ``dict`` mit ``art`` und ``id`` und nennt ein anderes mit
dem Text ``ART:ID``. Der Bestand liegt in einer SQLite-Datenbank
(``object_database``); welche Werte sie annimmt, steht nur in ihrem Schema
(``object_schema/``). Nur dieses Modul öffnet sie. Fehler sind
``ValueError``; sie nennen ``ART:ID`` und Merkmal, nie einen Wert.
"""

import re
from datetime import date

from . import object_database, object_queries, object_rows
from .object_parts import PARTS

KINDS = tuple(PARTS)
# Eine ``id`` ist in den Kopien eines Laufs auch ein Dateiname.
OBJECT_ID = re.compile(r"[\w-]+")
_REFERENCE = re.compile(rf"(?:{'|'.join(KINDS)}):{OBJECT_ID.pattern}")
# Die Werte von ``status`` einer Aussage.
OPEN, CONFIRMED, REJECTED = "offen", "bestaetigt", "abgelehnt"
# Wie Ausgaben und Übergaben sie nennen.
STATUS_LABELS = {OPEN: "offen", CONFIRMED: "bestätigt", REJECTED: "abgelehnt"}


def store_exists(data_folder):
    """Ob es die Datenbank gibt; sie entsteht mit dem ersten Objekt."""
    return object_database.exists(data_folder)


def read_objects(data_folder, *kinds):
    """Je Art Kennung → Objekt, alle vom selben Stand."""
    with object_database.reading(data_folder) as db:
        return tuple(object_rows.read(db, kind) for kind in kinds)


def read_object(data_folder, reference):
    """Das Objekt zu ``ART:ID``; gibt es keines, ein ``ValueError``."""
    kind, _, object_id = reference.partition(":")
    with object_database.reading(data_folder) as db:
        found = object_rows.read(db, kind, object_id)
    if object_id not in found:
        raise ValueError(f"{reference} gibt es nicht")
    return found[object_id]


def write_objects(data_folder, objects):
    """Alle Objekte speichern oder keines, in der gegebenen Reihenfolge.

    Ein Ziel steht vor dem Objekt, das darauf verweist. Ein gleiches Objekt
    wird nicht neu geschrieben.
    """
    if not objects:
        return
    if not store_exists(data_folder):
        # Sonst bliebe nach einem ungültigen Objekt eine leere Datenbank.
        with object_database.rehearsing() as db:
            _write(db, objects)
    with object_database.writing(data_folder) as db:
        _write(db, objects)


def _write(db, objects):
    for data in objects:
        object_rows.write(db, data)


def count_objects(data_folder):
    """Art → Zahl ihrer Objekte, auch 0."""
    with object_database.reading(data_folder) as db:
        return object_queries.count(db)


def search_objects(data_folder, text=None, kind=None, reference=None):
    """``ART:ID`` je Objekt, auf das jede Angabe zutrifft."""
    with object_database.reading(data_folder) as db:
        return object_queries.search(db, text, kind, reference)


def check_objects(data_folder):
    """Eine Meldung je Verstoß, den ein anderes Programm gespeichert hat."""
    with object_database.reading(data_folder) as db:
        return [*object_queries.dangling(db), *object_database.damage(db)]


def today():
    """Der heutige Tag in der Form der Felder ``datum`` und ``gefunden``."""
    return date.today().isoformat()  # noqa: DTZ011  (Ortszeit des Anwenders)


def is_reference(text):
    """Ob ``text`` die Form ``ART:ID`` mit einer bekannten Art hat."""
    return _REFERENCE.fullmatch(text) is not None
