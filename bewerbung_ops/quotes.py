"""Zitate vergleichen: Leerraum vereinheitlicht; ohne Ein- und Ausgabe."""

import yaml


def normalized(text):
    """Leerraum vereinheitlicht: jede Folge wird ein Leerzeichen."""
    return " ".join(text.split())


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
