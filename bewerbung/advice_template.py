"""Vorlagen der Arten von ``rat``: je Art ein Ordner in ``advice_kinds/``.

Er enthält ``advice.toml`` (Ablauf), ``question.md`` (Frage und Ziel),
``criteria.md`` (Abnahmekriterien) und ``profile.toml`` (Rollen und Grenzen).
Eine neue Art ist ein neuer Ordner; das Programm nennt keine Art.
"""

from dataclasses import dataclass
from pathlib import Path

from bewerbung_ops.validierung import pruefen

from .daten import StartFehler, toml_lesen

KINDS_FOLDER = Path(__file__).with_name("advice_kinds")
SETTINGS_FILE = "advice.toml"
_SETTINGS = {
    "type": "object", "required": ["flow"], "additionalProperties": False,
    "properties": {
        "flow": {
            "type": "string", "pattern": r"\S",
            "description": "nicht leerer Text erwartet",
        },
    },
}


@dataclass(frozen=True)
class Template:
    """Inhalt der Vorlage einer Art."""

    flow: str
    question: str
    criteria: str
    profile: str


def read_template(kind):
    """Vorlage der Art; eine unbekannte Art nennt die vorhandenen."""
    check_kind(kind)
    folder = KINDS_FOLDER / kind
    _, settings = toml_lesen(folder / SETTINGS_FILE)
    try:
        pruefen(_SETTINGS, settings)
    except ValueError as error:
        raise StartFehler(f"{folder / SETTINGS_FILE}: {error}") from error
    return Template(
        settings["flow"],
        *(_text(folder / name)
          for name in ("question.md", "criteria.md", "profile.toml")),
    )


def check_kind(kind):
    kinds = sorted(
        path.parent.name for path in KINDS_FOLDER.glob(f"*/{SETTINGS_FILE}")
    )
    if kind not in kinds:
        raise StartFehler(
            f"unbekannte ART {kind!r}; vorhanden: {', '.join(kinds)}"
        )


def _text(path):
    try:
        text = path.read_text("utf-8")
    except OSError as error:
        raise StartFehler(f"{path}: {error.strerror}") from error
    if not text.strip():
        raise StartFehler(f"{path} ist leer")
    return text
