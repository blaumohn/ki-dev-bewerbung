"""Bestätigte Angaben im Datenordner: Vertrag, lesen und anhängen; ohne KI.

Ein Eintrag in ``confirmed/*.yaml`` hat einen ``text``. Freiwillig nennt
er dazu ``projekt``, ``quelle`` (Kennung der Fundstelle), ``zitat``
(kurzer Wortlaut dort) und ``umfang`` (einer der Werte aus ``SCOPES``).
Vergleiche und Entdoppelung gehen nur über den Text.
"""

from .entry_files import read_entries, read_entry_dir, write_entries
from .validierung import pruefen

# Die Werte von ``umfang`` und was sie Schreiber und Prüfer sagen.
SCOPES = {
    "grundentwurf": "eigener Grundentwurf",
    "wiederkehrende_rolle": "wiederkehrende Rolle, nicht nur einmal",
    "einzelbeispiel": "ein einzelnes Beispiel, nicht verallgemeinern",
}
SCOPE_SCHEMA = {
    "enum": list(SCOPES),
    "description": f"einer von {', '.join(SCOPES)} erwartet",
}

# Die freiwilligen Felder neben ``text``, in der Reihenfolge der Anzeige.
DETAIL_FIELDS = ("projekt", "umfang", "quelle", "zitat")

_TEXT = {
    "type": "string", "minLength": 1,
    "description": "nicht leerer Text erwartet",
}

CONFIRMED_SCHEMA = {
    "type": "array", "description": "Liste erwartet",
    "items": {
        "type": "object", "description": "Objekt erwartet",
        "required": ["text"], "additionalProperties": False,
        "properties": {
            "text": _TEXT, "projekt": _TEXT, "quelle": _TEXT, "zitat": _TEXT,
            "umfang": SCOPE_SCHEMA,
        },
    },
}


def append_confirmed(path, texts):
    """Noch nicht enthaltene ``texts`` an die Datei ``path`` anhängen."""
    append_confirmed_entries(path, [{"text": t} for t in texts])


def append_confirmed_entries(path, entries):
    """Einträge mit noch nicht enthaltenem Text an ``path`` anhängen.

    Jeder Eintrag behält seine Felder; von mehreren mit demselben Text
    zählt der erste. Prüft die neuen Einträge und die vorhandene Datei gegen
    ``CONFIRMED_SCHEMA``, bevor etwas geschrieben wird (``write_entries``);
    ein Verstoß ist ein ``ValueError``.
    """
    pruefen(CONFIRMED_SCHEMA, entries, "confirmed")
    existing = read_entries(path, CONFIRMED_SCHEMA, "confirmed")
    known = {entry["text"] for entry in existing}
    new = {}
    for entry in entries:
        if entry["text"] not in known:
            new.setdefault(entry["text"], entry)
    if new:
        write_entries(path, [*existing, *new.values()])


def read_confirmed_dir(folder, label):
    """Texte und Zusatzfelder aus ``folder/*.yaml`` in Lesereihenfolge.

    Gibt die Texte, jeden einmal, und je Text die freiwilligen Felder
    zurück; diese stammen vom ersten Eintrag des Texts, der welche hat.
    Ein Text ohne Zusatzfelder fehlt in der Zuordnung. Ohne Ordner ist
    beides leer: noch nichts bestätigt.
    """
    entries = read_entry_dir(folder, label, CONFIRMED_SCHEMA, "confirmed")
    details = {}
    for entry in entries:
        extra = {k: entry[k] for k in DETAIL_FIELDS if k in entry}
        if extra:
            details.setdefault(entry["text"], extra)
    return list(dict.fromkeys(e["text"] for e in entries)), details
