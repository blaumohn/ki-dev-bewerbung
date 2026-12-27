"""Testhilfen zum Bestand der Objekte: ablegen, lesen, an ihm vorbei schreiben."""

import sqlite3
from contextlib import closing

from bewerbung_ops.objects import KINDS, read_objects, write_objects

COMMIT = "a" * 40
# Je Art ein Objekt mit allen Merkmalen (erfunden).
VOLL = {
    "projekt": {
        "art": "projekt", "id": "kiesel", "commit": COMMIT, "date": "2026-11-03",
        "passages": [
            {"source": "README.md:3", "section": None, "text": "Sortiert Steine."},
            {"source": "README.md:5-6", "section": "Aufbau", "text": "Zwei Teile."},
        ],
        "parts": [{"path": "build", "language": "Python", "files": 7,
                   "source": "build/deploy.py"}],
        "packages": ["build/requirements.txt", "web/composer.json"],
    },
    "quelle": {
        "art": "quelle", "id": "lob", "typ": "empfehlung", "titel": "Lob vom Team",
        "projekt": "projekt:kiesel", "frage": "Was lief gut?", "ordner": "ablage",
        "fundstelle": "brief.md:3", "zitat": "Sehr gut.", "gefunden": "2026-12-01",
        "datum": "2026-10-04", "commit": "b" * 40,
    },
    "aussage": {
        "art": "aussage", "id": "deploy", "text": "Baut Deploys.",
        "status": "bestaetigt", "typ": "tatsache", "umfang": "grundentwurf",
        "datum": "2026-09-05", "commit": "c" * 40, "projekt": "projekt:kiesel",
        "quellen": ["quelle:lob", "projekt:kiesel"],
        "frueher": ["Baut alles.", "Baut viel."],
        "urteil": {"grund": "Stimmt so.", "datum": "2026-12-02"},
    },
}


def ablegen(daten, *objekte):
    """Die Objekte speichern, Ziele von Verweisen zuerst."""
    folge = ("projekt", "quelle", "aussage")
    write_objects(daten, sorted(objekte, key=lambda o: folge.index(o["art"])))


def gespeichert(daten):
    """``ART:ID`` → Objekt."""
    return {
        f"{o['art']}:{kennung}": o
        for art in read_objects(daten, *KINDS) for kennung, o in art.items()
    }


def mit_sqlite3(daten, befehl, *werte, pruefe=False, umgehe=False):
    """Ein SQL-Befehl ohne das Paket, wie ihn das Programm sqlite3 ausführt.

    ``pruefe`` prüft Verweise, ``umgehe`` übergeht die Bedingungen.
    """
    with closing(sqlite3.connect(daten / "bewerbung.sqlite", autocommit=True)) as db:
        db.execute(f"PRAGMA foreign_keys = {'ON' if pruefe else 'OFF'}")
        db.execute(f"PRAGMA ignore_check_constraints = {'ON' if umgehe else 'OFF'}")
        return db.execute(befehl, werte).fetchall()
