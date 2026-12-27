"""Eingaben der Lauftests, wie der Startbefehl sie unter eingabe/ ablegt."""

import json
import tomllib
from pathlib import Path

from bewerbung_ops.run_claims import write_run_claims

WURZEL = Path(__file__).resolve().parent.parent


SPRACHEN = tomllib.loads(
    (WURZEL / "bewerbung" / "sprachen.toml").read_text("utf-8")
)["sprachen"]


def _ablauf_schreiben(ordner, korrekturrunden=1, reader_rounds=1):
    """Wie der Startbefehl: ablauf.json und leere Aussagen unter eingabe/."""
    (ordner / "eingabe").mkdir(exist_ok=True)
    write_run_claims(ordner, [], [])
    ablauf = {
        "korrekturrunden": korrekturrunden,
        "reader_rounds": reader_rounds,
        "confirmed_file": str(ordner.parent / "confirmed" / "0001.yaml"),
        "answers_file": str(ordner.parent / "antworten" / "0001.yaml"),
    }
    (ordner / "eingabe/ablauf.json").write_text(json.dumps(ablauf), "utf-8")


def _sprachen_schreiben(ordner):
    """Wie der Startbefehl: sprachen.json unter eingabe/."""
    (ordner / "eingabe/sprachen.json").write_text(
        json.dumps(SPRACHEN, ensure_ascii=False), "utf-8"
    )


def aussage(text, status="bestaetigt", **felder):
    """Eine Aussage, wie der Startbefehl sie nach eingabe/aussagen/ legt."""
    return {
        "id": "a1", "text": text, "status": status,
        "quellen": [{"titel": "Eigene Angabe"}], **felder,
    }
