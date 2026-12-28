"""Gemeinsame Bausteine der Kontextblöcke; kein Block, kein Paketimport."""

import yaml


def befundliste(kopf, gefunden):
    """Überschrift ``kopf`` und je Befund eine Zeile; ohne Befund nichts."""
    if not gefunden:
        return []
    return ["", kopf, "", *(f"- {befund}" for befund in gefunden)]


def indented(text, spaces=4):
    """Jede Zeile eingerückt: Keine wird Überschrift."""
    return [f"{' ' * spaces}{line}" for line in text.splitlines()]


def as_yaml(data):
    return yaml.safe_dump(data, allow_unicode=True, sort_keys=False)


def value_text(value):
    """Ein Wert der Daten als Text; ein Text bleibt, wie er ist."""
    if isinstance(value, str):
        return value
    # Einen einzelnen Wert schließt YAML mit der Endmarke "..." ab.
    return as_yaml(value).removesuffix("...\n").rstrip()


def evidence_lines(claims):
    """Der Abschnitt mit den Belegen des Vorschlags."""
    return ["", "## Belege", "", as_yaml(claims)]


def resume_lines(resume):
    """Der Abschnitt mit der gebauten Fassung."""
    return ["", "## Lebenslauf (gebaute Fassung)", "", as_yaml(resume)]


# Vermerk für Schreiber und Korrektor; ihre Rollentexte erklären ihn.
FORMER_WORDING = "Früherer Wortlaut, nicht übernehmen"
