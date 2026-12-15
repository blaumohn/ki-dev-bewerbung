"""Sprachen der Bewerbung: mitgelieferte Datumsformen und die der config.toml.

``sprachen.toml`` neben diesem Modul ist die einzige Quelle für de und en.
Ein Eintrag ``[sprachen.XX]`` in config.toml ersetzt den mitgelieferten
Eintrag dieser Sprache ganz, ohne Mischen auf Feldebene.
"""

import tomllib
from pathlib import Path

from bewerbung_ops.inputs import SPRACHEN_SCHEMA
from bewerbung_ops.validierung import pruefen

DATEI = Path(__file__).resolve().with_name("sprachen.toml")


def sprachen_zusammenlegen(eigene):
    """Mitgelieferte Sprachen, je Sprache ersetzt durch die ``eigene``.

    Ein Fehler in der mitgelieferten Datei ist ein ``ValueError`` mit
    Datei und Feldpfad; Lesefehler der Datei bleiben ``OSError``.
    """
    return {**_mitgelieferte_lesen(), **eigene}


def _mitgelieferte_lesen():
    try:
        inhalt = tomllib.loads(DATEI.read_text("utf-8"))
        pruefen(SPRACHEN_SCHEMA, inhalt.get("sprachen"), "sprachen")
    except ValueError as fehler:
        raise ValueError(f"{DATEI}: {fehler}") from fehler
    return inhalt["sprachen"]
