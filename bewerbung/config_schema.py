"""Vertrag der config.toml des Anwenders."""

from bewerbung_ops.inputs import KORREKTURRUNDEN_REGEL, SPRACHEN_SCHEMA

_PFAD = {"type": "string", "minLength": 1,
         "description": "nicht leerer Text erwartet"}

# Quellen für ``untersuchen`` und ``projekte``: Name → absoluter Ordner. Ob
# er da ist, prüfen erst diese Befehle; start und revise nutzen die Quellen
# nicht.
_QUELLEN = {
    "type": "object", "description": "Tabelle erwartet",
    "propertyNames": {"minLength": 1, "description": "nicht leerer Name"},
    "additionalProperties": {
        "type": "string", "pattern": r"\A/",
        "description": "absoluter Pfad erwartet",
    },
}

# Vertrag der config.toml; ``daten`` ist Pflicht, sonst landeten Bewerbungen
# still im Beispielordner. Sprachen und Korrekturrunden haben ihre Regel
# in bewerbung_ops.inputs, dieselbe wie für die Dateien des Laufs.
CONFIG_SCHEMA = {
    "type": "object", "description": "Tabelle erwartet",
    "required": ["daten"], "additionalProperties": False,
    "properties": {
        "daten": _PFAD, "schema": _PFAD, "quellen": _QUELLEN,
        "sprachen": SPRACHEN_SCHEMA,
        "korrekturrunden": KORREKTURRUNDEN_REGEL,
        "reader_rounds": KORREKTURRUNDEN_REGEL,
        "max_zeichen": {
            "type": "integer", "minimum": 1,
            "description": "ganze Zahl ab 1 erwartet",
        },
    },
}

# Meldung der Befehle, die [quellen] brauchen.
NO_SOURCES = (
    "config.toml nennt keine Quellen; trage sie unter [quellen] "
    "als Name = absoluter Ordner ein"
)

# Grenze der Übergabe in Zeichen; mehrere Fassungen brauchen mehr.
MAX_ZEICHEN = 60000

# Die Beispielkonfiguration nennt keinen Datenordner: Ohne config.toml
# gilt der Beispielordner.
BEISPIEL_SCHEMA = {**CONFIG_SCHEMA, "required": []}
