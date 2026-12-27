"""Abfragen über alle Objekte: zählen, suchen und Verweise prüfen."""

from .object_parts import PARTS, tables


def count(db):
    """Art → Zahl ihrer Objekte."""
    return {
        kind: db.execute(f"SELECT count(*) FROM {kind}").fetchone()[0]
        for kind in PARTS
    }


def search(db, text, kind, reference):
    """``ART:ID`` je Objekt, auf das jede Angabe außer ``None`` zutrifft."""
    db.create_function("casefold", 1, _casefold, deterministic=True)
    rows = db.execute(
        f"""
        WITH value (kind, id, value) AS ({_union(_value_queries())}),
             reference (kind, id, target) AS ({_union(_reference_queries())})
        SELECT DISTINCT kind, id FROM value
        WHERE (:kind IS NULL OR kind = :kind)
          AND (:text IS NULL OR instr(casefold(value), casefold(:text)) > 0)
          AND (:reference IS NULL OR (kind, id) IN (
              SELECT kind, id FROM reference WHERE target = :reference
          ))
        ORDER BY kind, id || '.'
        """,
        {"text": text, "kind": kind, "reference": reference},
    )
    return [f"{row['kind']}:{row['id']}" for row in rows]


def _casefold(value):
    """Zahlen wie ``files`` sind kein Text und werden nie gefunden."""
    return value.casefold() if isinstance(value, str) else None


def _value_queries():
    for kind in PARTS:
        yield _select(kind, kind, "id", f"'{kind}'")
        yield _select(kind, kind, "id", "id")
        for table, key, part in tables(kind):
            for expression in part.expressions():
                yield _select(kind, table, key, expression)


def _reference_queries():
    for kind in PARTS:
        for table, key, part in tables(kind):
            for expression in part.references():
                yield _select(kind, table, key, expression)


def _select(kind, table, key, expression):
    return f"SELECT '{kind}', {key}, {expression} FROM {table}"


def _union(queries):
    return " UNION ALL ".join(queries)


def dangling(db):
    """Meldung je Verweis ins Leere, auch von außen geschriebene."""
    messages = []
    for violation in db.execute("PRAGMA foreign_key_check").fetchall():
        table = violation["table"]
        kind, _, name = table.partition("_")
        column = next(
            key["from"] for key in db.execute(f"PRAGMA foreign_key_list({table})")
            if key["id"] == violation["fkid"]
        )
        row = db.execute(
            f"SELECT * FROM {table} WHERE rowid = ?", (violation["rowid"],),
        ).fetchone()
        if not name:
            messages.append(f"{kind}:{row['id']}: {column}: Verweis ins Leere")
            continue
        entry = f"{kind}:{row[kind]}: {name}.{row['position']}"
        reason = "Objekt fehlt" if column == kind else "Verweis ins Leere"
        messages.append(f"{entry}: {reason}")
    return messages
