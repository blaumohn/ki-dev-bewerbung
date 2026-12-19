"""Eingaben der Lauftests, wie der Startbefehl sie unter eingabe/ ablegt."""

import json
import tomllib
from pathlib import Path

WURZEL = Path(__file__).resolve().parent.parent


SPRACHEN = tomllib.loads(
    (WURZEL / "bewerbung" / "sprachen.toml").read_text("utf-8")
)["sprachen"]


def _ablauf_schreiben(ordner, korrekturrunden=1, reader_rounds=1):
    """Wie der Startbefehl: ablauf.json unter eingabe/."""
    (ordner / "eingabe").mkdir(exist_ok=True)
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
