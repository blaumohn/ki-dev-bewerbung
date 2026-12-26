"""Vorlagen der Arten von ``rat``: je Art ein Ordner in ``advice_kinds/``.

Er enthält ``advice.toml`` (Ablauf und Unterlagen), ``question.md`` (Frage
und Ziel), ``criteria.md`` (Abnahmekriterien) und ``profile.toml`` (Rollen
und Grenzen).
Eine neue Art ist ein neuer Ordner; das Programm nennt keine Art.
"""

from dataclasses import dataclass
from pathlib import Path

from bewerbung_ops.validierung import pruefen

from .daten import WURZEL, StartFehler, toml_lesen
from .reading_folder import APPLICANT, DOCUMENT_SETS

KINDS_FOLDER = Path(__file__).with_name("advice_kinds")
SETTINGS_FILE = "advice.toml"
# So beginnt der Pfad eines Ablaufs relativ zur Wurzel des Pakets.
PACKAGE_PATH = "./"
_SETTINGS = {
    "type": "object", "required": ["flow"], "additionalProperties": False,
    "properties": {
        "flow": {
            "type": "string", "pattern": r"\S",
            "description": "nicht leerer Text erwartet",
        },
        "documents": {
            "enum": sorted(DOCUMENT_SETS),
            "description": f"erwartet: {' oder '.join(sorted(DOCUMENT_SETS))}",
        },
    },
}


@dataclass(frozen=True)
class Template:
    """Inhalt der Vorlage einer Art."""

    flow: str
    # Name der Unterlagen in ``reading_folder.DOCUMENT_SETS``.
    documents: str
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
        _flow(settings["flow"]),
        settings.get("documents", APPLICANT),
        *(_text(folder / name)
          for name in ("question.md", "criteria.md", "profile.toml")),
    )


def _flow(name):
    """``./DATEI`` als absoluter Pfad im Paket; anderes geht so an ki-dev."""
    return str(WURZEL / name) if name.startswith(PACKAGE_PATH) else name


def check_kind(kind):
    # Absteigend, weil tests/test_rat.py „vorhanden: passung“ erwartet und
    # unverändert bleibt; fachlich ist die Reihenfolge gleich.
    kinds = sorted(
        (path.parent.name for path in KINDS_FOLDER.glob(f"*/{SETTINGS_FILE}")),
        reverse=True,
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
