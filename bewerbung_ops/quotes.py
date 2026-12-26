"""Zitate vergleichen: Leerraum vereinheitlicht; ohne Ein- und Ausgabe."""

import re

import yaml

# Zitate mit "…", »…«, «…» und “…”, der Reihe nach gepaart, ohne Schachtelung.
_PAIRED_QUOTES = re.compile(r"""(["»«“])([^"»«“”]*)["»«”]""")


def normalized(text):
    """Leerraum vereinheitlicht: jede Folge wird ein Leerzeichen."""
    return " ".join(text.split())


def quoted_in(quote, text):
    """Steht ``quote`` wörtlich in ``text``? Ein leeres Zitat steht nirgends."""
    needle = normalized(quote)
    return bool(needle) and needle in normalized(text)


def quoted_passages(text):
    """Jeder Text in Anführungszeichen, bei „…“ auch über innere hinweg."""
    ends = [i for i, char in enumerate(text) if char in "“”"]
    nested = [
        text[start + 1:end]
        for start, char in enumerate(text) if char == "„"
        for end in ends if start < end
    ]
    return nested + [match[2] for match in _PAIRED_QUOTES.finditer(text)]


def resume_text(fassung):
    """Die gebaute Fassung als YAML, wie die Übergabe sie zeigt."""
    return yaml.safe_dump(fassung, allow_unicode=True, sort_keys=False)


def fassung_texts(fassung):
    """Die Texte der gebauten Fassung, Leerraum vereinheitlicht.

    Die Fassung als Ganzes (wie die Übergabe sie zeigt) und jeder Wert
    einzeln, auch Zahlen.
    """
    return [
        normalized(text)
        for text in (resume_text(fassung), *_strings(fassung))
    ]


def _strings(value):
    """Jeder Wert der Fassung als Text, auch Zahlen, einzeln."""
    if isinstance(value, dict):
        for inner in value.values():
            yield from _strings(inner)
    elif isinstance(value, list):
        for inner in value:
            yield from _strings(inner)
    elif value is not None:
        yield str(value)
