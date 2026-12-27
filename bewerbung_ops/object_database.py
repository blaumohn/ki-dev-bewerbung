"""Die Datenbank der Objekte: öffnen, Schema-Nummer, Transaktion, Fehler.

``bewerbung.sqlite`` liegt im Datenordner. Ihr Schema steht in nummerierten
SQL-Dateien; die Nummer der letzten angewandten steht in ``user_version``.
Eine niedrigere hebt jedes Öffnen an, auch zum Lesen; eine höhere ist ein
Fehler. Jeder ``sqlite3.Error`` wird ein ``ValueError`` ohne Textwert.
"""

import os
import sqlite3
from contextlib import closing, contextmanager
from pathlib import Path

DATABASE = "bewerbung.sqlite"
# Dateien ``NNN_name.sql``.
SCHEMA_FOLDER = Path(__file__).with_name("object_schema")


def exists(data_folder):
    return os.path.lexists(data_folder / DATABASE)


@contextmanager
def reading(data_folder):
    """Verbindung mit einem festen Stand; ohne Datei ist er leer.

    Der leere Stand liegt im Speicher: Lesen legt keine Datei an.
    """
    target = _uri(data_folder, "rw") if exists(data_folder) else ":memory:"
    with _connection(target) as db:
        if _version(db) < _latest():
            with _transaction(db):
                _upgrade(db)
        with _transaction(db, "BEGIN"):
            yield db


@contextmanager
def writing(data_folder):
    """Verbindung in einer Transaktion: Ein Fehler lässt den Stand davor.

    Fehlt die Datei, entsteht sie.
    """
    with _connection(_uri(data_folder, "rwc")) as db, _transaction(db):
        _upgrade(db)
        yield db


@contextmanager
def rehearsing():
    """Leere Datenbank im Speicher, um das erste Schreiben zu proben."""
    with _connection(":memory:") as db, _transaction(db):
        _upgrade(db)
        yield db


def damage(db):
    """Meldungen von SQLite zu Schäden und umgangenen Bedingungen."""
    lines = [line for (line,) in db.execute("PRAGMA integrity_check")]
    return [] if lines == ["ok"] else [f"{DATABASE}: {line}" for line in lines]


@contextmanager
def _connection(target):
    try:
        # Mit autocommit beendet executescript die Transaktion nicht.
        with closing(sqlite3.connect(target, uri=True, autocommit=True)) as db:
            db.row_factory = sqlite3.Row
            db.execute("PRAGMA foreign_keys = ON")
            yield db
    except sqlite3.Error as error:
        raise ValueError(f"{DATABASE}: {_reason(error)}") from error


@contextmanager
def _transaction(db, begin="BEGIN IMMEDIATE"):
    """Bei einem Fehler schließt der Aufrufer ``db``; das verwirft alles."""
    db.execute(begin)
    yield
    db.execute("COMMIT")


def _uri(data_folder, mode):
    return f"{(data_folder / DATABASE).absolute().as_uri()}?mode={mode}"


def _upgrade(db):
    """Die fehlenden SQL-Dateien anwenden; braucht eine Transaktion."""
    version = _version(db)
    for number, path in _scripts():
        if number > version:
            db.executescript(path.read_text("utf-8"))
            db.execute(f"PRAGMA user_version = {number}")


def _version(db):
    (version,) = db.execute("PRAGMA user_version").fetchone()
    if version > _latest():
        raise ValueError(
            f"{DATABASE}: Schema-Nummer {version} ist höher als die des Pakets "
            f"({_latest()}); aktualisiere das Paket"
        )
    return version


def _latest():
    return max(number for number, _path in _scripts())


def _scripts():
    """Nummer und Pfad je SQL-Datei, aufsteigend."""
    return [
        (int(path.name.partition("_")[0]), path)
        for path in sorted(SCHEMA_FOLDER.glob("*.sql"))
    ]


def _reason(error):
    if getattr(error, "sqlite_errorcode", None) == sqlite3.SQLITE_NOTADB:
        return "ist keine SQLite-Datenbank"
    if str(error).startswith("Could not decode"):
        # Diese Meldung des Moduls sqlite3 zitiert den Text.
        return "enthält Text, der kein UTF-8 ist"
    return str(error)
