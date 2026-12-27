"""Ob ein Zitat in einer Datei steht; ohne KI.

Verglichen wird im Rohtext und in jedem Textwert von JSON, JSONL (je Zeile)
und YAML: Dort steht ein Umbruch im Rohtext als ``\\n``. Bei einem Git-Repo
zählt der Stand HEAD, sonst die Datei.
"""

import json
import os
from dataclasses import dataclass

import yaml

from bewerbung_ops import project_git
from bewerbung_ops.quotes import quoted_in

from .daten import link_meldung


class SourceError(Exception):
    """Die Datei ist nicht lesbar; Meldung für den Anwender."""


@dataclass(frozen=True)
class Finding:
    """Ob das Zitat dort steht; ``commit`` nur bei einem Git-Repo."""

    found: bool
    commit: str | None


def find_quote(folder, path, quote):
    """``quote`` in der Datei ``path`` des Ordners ``folder`` suchen."""
    text, commit = _read(folder, path)
    return Finding(quote_in_text(quote, text, path), commit)


def quote_in_text(quote, text, path):
    """Steht ``quote`` in ``text``? Die Endung von ``path`` nennt das Format."""
    return any(quoted_in(quote, value) for value in searchable(text, path))


def searchable(text, path):
    """Der Rohtext, dann jeder Textwert; die Endung nennt das Format."""
    yield text
    yield from text_values(_parsed(text, path))


def is_git_repo(folder):
    return os.path.lexists(folder / ".git")


def text_values(value):
    """Alle Textwerte, auch in Listen und inneren Objekten."""
    if isinstance(value, str):
        yield value
    elif isinstance(value, dict):
        for inner in value.values():
            yield from text_values(inner)
    elif isinstance(value, list):
        for inner in value:
            yield from text_values(inner)


def _read(folder, path):
    """Text der Datei und bei einem Git-Repo der gelesene Commit."""
    if folder.is_symlink():
        raise SourceError(link_meldung(folder))
    if not folder.is_dir():
        raise SourceError(f"Ordner fehlt: {folder}")
    try:
        if is_git_repo(folder):
            commit, _day = project_git.head(folder)
            return project_git.read_text(folder, commit, path), commit
        return (folder / path).read_text("utf-8-sig"), None
    except project_git.GitError as error:
        raise SourceError(str(error)) from error
    except OSError as error:
        raise SourceError(f"Datei nicht lesbar: {error.strerror}") from error
    except UnicodeDecodeError:
        raise SourceError("Datei ist kein UTF-8") from None


def _parsed(text, path):
    """Die Daten der Datei; leer, wenn sie kein lesbares Format hat."""
    suffix = os.path.splitext(path)[1].lower()
    if suffix == ".json":
        return _json(text)
    if suffix == ".jsonl":
        # Nicht splitlines(): U+2028 darf roh in einem JSON-Text stehen.
        return [_json(line) for line in text.split("\n")]
    if suffix in (".yaml", ".yml"):
        return _yaml(text)
    return None


def _json(text):
    try:
        return json.loads(text)
    except ValueError:
        return None


def _yaml(text):
    try:
        return list(yaml.safe_load_all(text))
    except (ValueError, yaml.YAMLError):
        # ValueError: ein Datum, das es nicht gibt.
        return None
