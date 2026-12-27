"""Aus welchen Teilen ein Objekt besteht und in welcher Spalte jeder steht.

Regeln stehen hier keine, nur in ``object_schema/``. Ein Objekt der Art
``ART`` ist eine Zeile der Tabelle ``ART``, jede Liste eine Tabelle
``ART_MERKMAL`` mit ``position``. Ein Verweis ``ART:ID`` steht als ``ID`` in
der Spalte ``ART``.
"""

from dataclasses import dataclass


@dataclass(frozen=True)
class Value:
    """Ein Wert in einer Spalte."""

    column: str

    def to_row(self, value):
        return {self.column: value}

    def from_row(self, row):
        return row[self.column]

    def expressions(self):
        """SQL je Textwert."""
        return [quoted(self.column)]

    def references(self):
        """SQL je Verweis ``ART:ID``."""
        return []


@dataclass(frozen=True)
class Reference:
    """Ein Verweis auf eine der Arten ``kinds``, je Art eine Spalte."""

    kinds: tuple

    def to_row(self, value):
        kind, _, object_id = (value or "").partition(":")
        if value is not None and kind not in self.kinds:
            expected = " oder ".join(f"{kind}:ID" for kind in self.kinds)
            raise ValueError(f"Verweis {expected} erwartet")
        return {k: object_id if k == kind else None for k in self.kinds}

    def from_row(self, row):
        found = [f"{k}:{row[k]}" for k in self.kinds if row[k] is not None]
        return found[0] if found else None

    def expressions(self):
        return self.references()

    def references(self):
        return [f"'{kind}:' || {quoted(kind)}" for kind in self.kinds]


@dataclass(frozen=True)
class Record:
    """Ein inneres Objekt; seine Spalten beginnen mit ``prefix``."""

    names: tuple
    prefix: str = ""

    def to_row(self, value):
        value = value or {}
        check_names(value, self.names)
        return {self.prefix + name: value.get(name) for name in self.names}

    def from_row(self, row):
        record = {name: row[self.prefix + name] for name in self.names}
        return record if any(v is not None for v in record.values()) else None

    def expressions(self):
        return [quoted(self.prefix + name) for name in self.names]

    def references(self):
        return []


@dataclass(frozen=True)
class Items:
    """Eine Liste; eine leere fehlt im Objekt, außer mit ``keeps_empty``."""

    item: Value | Reference | Record
    keeps_empty: bool = False


# Art → Merkmal → Teil, in der Reihenfolge der Ausgabe.
PARTS = {
    "quelle": {
        "typ": Value("typ"), "titel": Value("titel"),
        "projekt": Reference(("projekt",)), "frage": Value("frage"),
        "ordner": Value("ordner"), "fundstelle": Value("fundstelle"),
        "zitat": Value("zitat"), "gefunden": Value("gefunden"),
        "datum": Value("datum"), "commit": Value("commit"),
    },
    "aussage": {
        "text": Value("text"), "status": Value("status"), "typ": Value("typ"),
        "umfang": Value("umfang"), "datum": Value("datum"),
        "commit": Value("commit"), "projekt": Reference(("projekt",)),
        "quellen": Items(Reference(("quelle", "projekt"))),
        "frueher": Items(Value("frueher")),
        "urteil": Record(("grund", "datum"), prefix="urteil_"),
    },
    "projekt": {
        "commit": Value("commit"), "date": Value("date"),
        "passages": Items(Record(("source", "section", "text")), keeps_empty=True),
        "parts": Items(
            Record(("path", "language", "files", "source")), keeps_empty=True,
        ),
        "packages": Items(Value("packages"), keeps_empty=True),
    },
}


def lists(kind):
    """Merkmal → Teil der Listen einer Art."""
    return {n: part for n, part in PARTS[kind].items() if isinstance(part, Items)}


def tables(kind):
    """Tabelle, Spalte der Kennung und Teil je Merkmal."""
    for name, part in PARTS[kind].items():
        if isinstance(part, Items):
            yield f"{kind}_{name}", kind, part.item
        else:
            yield kind, "id", part


def check_names(data, known):
    """Kein Merkmal außer ``known``: Es ginge beim Speichern verloren."""
    unknown = [name for name in data if name not in known]
    if unknown:
        raise ValueError(f"{', '.join(unknown)}: unbekanntes Merkmal")


def quoted(column):
    # ``commit`` ist auch ein Schlüsselwort.
    return f'"{column}"'
