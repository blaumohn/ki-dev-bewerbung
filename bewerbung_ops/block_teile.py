"""Gemeinsame Bausteine der Kontextblöcke; kein Block, keine Abhängigkeit."""


def befundliste(kopf, gefunden):
    """Überschrift ``kopf`` und je Befund eine Zeile; ohne Befund nichts."""
    if not gefunden:
        return []
    return ["", kopf, "", *(f"- {befund}" for befund in gefunden)]


def indented(text, spaces=4):
    """Jede Zeile eingerückt: Keine wird Überschrift."""
    return [f"{' ' * spaces}{line}" for line in text.splitlines()]


# Vermerk für Schreiber und Korrektor; ihre Rollentexte erklären ihn.
FORMER_WORDING = "Früherer Wortlaut, nicht übernehmen"
