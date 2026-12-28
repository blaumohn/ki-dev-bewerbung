"""Sprachkarten: Zuordnung aus ``default`` und Sprachkürzeln zu Text.

Form ``intlString`` der Karriere-Vorlage, etwa ``{default: ..., de: ...,
de-at: ...}``. ``default`` ist sprachneutraler Text und gilt für jede
Sprache. Das Modul kennt nur die Standardbibliothek, damit Pakete mit
unterschiedlichen Abhängigkeiten es gemeinsam nutzen können.
"""

import re

DEFAULT = "default"
LANGUAGE_CODE = re.compile(r"[a-z]{2}(-[a-z]{2})?", re.IGNORECASE)


def is_lang_map(value):
    """Ob ``value`` eine nicht leere Zuordnung aus ``default`` und
    Sprachkürzeln mit Text als Werten ist."""
    return (
        isinstance(value, dict) and bool(value)
        and all(_is_key(key) and isinstance(text, str)
                for key, text in value.items())
    )


def lookup(lang_map, language):
    """Paar (Schlüssel wie in den Daten, Text) der Sprache, sonst von
    ``default``, sonst ``None``; ohne Sprache zählt nur ``default``.

    ``lang_map`` muss eine Sprachkarte sein (siehe ``is_lang_map``).
    Groß- und Kleinschreibung der Sprache bleibt unbeachtet.
    """
    wanted = (DEFAULT,) if language is None else (language.lower(), DEFAULT)
    for name in wanted:
        for key, text in lang_map.items():
            if key.lower() == name:
                return key, text
    return None


def resolved(value, language):
    """``value`` mit Text statt jeder Sprachkarte, auch innerer.

    Es gilt der Text der Sprache, sonst ``default``, sonst der erste.
    """
    if is_lang_map(value):
        found = lookup(value, language)
        return next(iter(value.values())) if found is None else found[1]
    if isinstance(value, dict):
        return {key: resolved(inner, language) for key, inner in value.items()}
    if isinstance(value, list):
        return [resolved(inner, language) for inner in value]
    return value


def _is_key(key):
    return isinstance(key, str) and (
        key == DEFAULT or LANGUAGE_CODE.fullmatch(key) is not None
    )
