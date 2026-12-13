"""Zitate vergleichen: Leerraum vereinheitlicht; ohne Ein- und Ausgabe."""


def normalized(text):
    """Leerraum vereinheitlicht: jede Folge wird ein Leerzeichen."""
    return " ".join(text.split())
