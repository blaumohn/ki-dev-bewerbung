"""Testhilfen zu Projektdateien: Inhalt, Ablage im Arbeitsordner, Verweis."""

import yaml

FUNDSTELLE = "README.md:3-4"
NUTZUNG = "Das Werkzeug plant Schichten in drei Werkstätten."
BAU = "Build und Deploy laufen in Python."
ANDERE_FUNDSTELLE = "README.md:6"
ANDERER_TEXT = "Die Daten liegen in SQLite."


def projekt(name):
    """Eine gültige Projektdatei mit zwei Textstellen."""
    return {
        "art": "projekt", "id": name, "commit": "1a2b3c4" + "d" * 33,
        "date": "2026-11-03",
        "passages": [
            {"source": FUNDSTELLE, "section": None, "text": f"{NUTZUNG}\n{BAU}"},
            {"source": ANDERE_FUNDSTELLE, "section": "Daten",
             "text": ANDERER_TEXT},
        ],
        "parts": [{"path": "build", "language": "Python", "files": 1,
                   "source": "build/deploy.py"}],
        "packages": [],
    }


def projekt_schreiben(ordner, inhalt, name="kiesel.yaml"):
    """Projektdatei unter ``eingabe/projekte/``; Text bleibt, wie er ist."""
    ziel = ordner / "eingabe" / "projekte"
    ziel.mkdir(parents=True, exist_ok=True)
    text = inhalt if isinstance(inhalt, str) else yaml.safe_dump(inhalt)
    (ziel / name).write_text(text, "utf-8")
    return ziel / name


def verweis(name="kiesel", fundstelle=FUNDSTELLE):
    return f"projekt:{name}:{fundstelle}"
