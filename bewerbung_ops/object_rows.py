"""Ein Objekt aus seinen Zeilen lesen und in Zeilen schreiben."""

import sqlite3

from .object_parts import PARTS, Items, Reference, check_names, lists, quoted


# Lesen
def read(db, kind, object_id=None):
    """Kennung → Objekt, sortiert wie Dateien ``ID.yaml``; mit Kennung nur eines."""
    chosen = {"id": object_id}
    items = {
        name: _read_items(db, kind, name, part, chosen)
        for name, part in lists(kind).items()
    }
    rows = db.execute(
        f"SELECT * FROM {kind} WHERE :id IS NULL OR id = :id ORDER BY id || '.'",
        chosen,
    )
    return {row["id"]: _object(kind, row, items) for row in rows}


def _read_items(db, kind, name, part, chosen):
    """Kennung → Einträge der Liste ``name``."""
    found = {}
    for row in db.execute(
        f"SELECT * FROM {kind}_{name} WHERE :id IS NULL OR {kind} = :id "
        f"ORDER BY {kind}, position", chosen,
    ):
        found.setdefault(row[kind], []).append(part.item.from_row(row))
    return found


def _object(kind, row, items):
    data = {"art": kind, "id": row["id"]}
    for name, part in PARTS[kind].items():
        if isinstance(part, Items):
            value = items[name].get(row["id"], [])
            present = value or part.keeps_empty
        else:
            value = part.from_row(row)
            present = value is not None
        if present:
            data[name] = value
    return data


# Schreiben
def write(db, data):
    """Das Objekt speichern, außer es steht schon genau so da.

    Ein Verstoß ist ein ``ValueError`` mit ``ART:ID`` und Merkmal.
    """
    kind, object_id = data["art"], data["id"]
    place = f"{kind}:{object_id}"
    own, items = _rows(place, data)
    stored = read(db, kind, object_id).get(object_id)
    if stored is not None and _rows(place, stored) == (own, items):
        return
    _write_own(db, place, kind, own)
    for name, rows in items.items():
        db.execute(f"DELETE FROM {kind}_{name} WHERE {kind} = ?", (object_id,))
        for row in rows:
            _write_item(db, place, kind, name, row)


def _rows(place, data):
    """Die Zeile des Objekts und je Liste ihre Zeilen."""
    kind = data["art"]
    try:
        check_names(data, ("art", "id", *PARTS[kind]))
    except ValueError as error:
        raise ValueError(f"{place}: {error}") from error
    own, items = {"id": data["id"]}, {}
    for name, part in PARTS[kind].items():
        value = data.get(name)
        if not isinstance(part, Items):
            own.update(_to_row(f"{place}: {name}", part, value))
            continue
        if not isinstance(value, list | None):
            # Ein ungültiges Objekt ist laut Vertrag immer ein ValueError.
            raise ValueError(f"{place}: {name}: Liste erwartet")  # noqa: TRY004
        items[name] = [
            {kind: data["id"], "position": position,
             **_to_row(f"{place}: {name}.{position}", part.item, entry)}
            for position, entry in enumerate(value or [])
        ]
    return own, items


def _to_row(place, part, value):
    try:
        return part.to_row(value)
    except ValueError as error:
        raise ValueError(f"{place}: {error}") from error


def _write_own(db, place, kind, row):
    changes = ", ".join(
        f"{quoted(c)} = excluded.{quoted(c)}" for c in row if c != "id"
    )
    try:
        db.execute(
            f"{_insert(kind, row)} ON CONFLICT (id) DO UPDATE SET {changes}", row,
        )
    except sqlite3.IntegrityError as error:
        name, reason = _violation(error)
        raise ValueError(f"{place}: {name or _reference(kind)}: {reason}") from error


def _reference(kind):
    """Das Merkmal mit dem Verweis der Zeile; sie hat höchstens einen.

    SQLite nennt es bei einem Verweis ins Leere nicht.
    """
    return next(n for n, p in PARTS[kind].items() if isinstance(p, Reference))


def _write_item(db, place, kind, name, row):
    try:
        db.execute(_insert(f"{kind}_{name}", row), row)
    except sqlite3.IntegrityError as error:
        field, reason = _violation(error)
        entry = f"{place}: {name}.{row['position']}"
        if field not in (None, name):
            entry += f".{field}"
        raise ValueError(f"{entry}: {reason}") from error


def _insert(table, row):
    columns = ", ".join(map(quoted, row))
    marks = ", ".join(f":{column}" for column in row)
    return f"INSERT INTO {table} ({columns}) VALUES ({marks})"


def _violation(error):
    """Merkmal, soweit SQLite es nennt, und Grund."""
    # Der Name der Bedingung oder TABELLE.SPALTE.
    detail = str(error).partition(": ")[2]
    if error.sqlite_errorcode == sqlite3.SQLITE_CONSTRAINT_FOREIGNKEY:
        return None, "Verweis ins Leere"
    if error.sqlite_errorcode == sqlite3.SQLITE_CONSTRAINT_NOTNULL:
        return detail.partition(".")[2], "fehlt"
    if error.sqlite_errorcode == sqlite3.SQLITE_CONSTRAINT_CHECK:
        return detail, "unzulässiger Wert"
    raise error
