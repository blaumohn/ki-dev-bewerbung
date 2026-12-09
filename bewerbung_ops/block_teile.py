"""Gemeinsame Bausteine der Kontextblöcke; kein Block, keine Abhängigkeit."""


def befundliste(kopf, gefunden):
    """Überschrift ``kopf`` und je Befund eine Zeile; ohne Befund nichts."""
    if not gefunden:
        return []
    return ["", kopf, "", *(f"- {befund}" for befund in gefunden)]
