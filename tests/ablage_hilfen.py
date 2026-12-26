"""Testhilfen zur Ablage der Aussagen: erfundener Datenordner mit Quellen."""

import shutil

import yaml
from test_object_index import Bestand
from test_projects import _repo

ZITAT = "Ich will den Ablauf als Daten."


class Ablage(Bestand):
    """Datenordner mit ``[quellen]``; im PATH steht nur ``git``."""

    def __init__(self, wurzel, dateien, **quellen):
        super().__init__(wurzel, dateien)
        (wurzel / "git").symlink_to(shutil.which("git"))
        config = wurzel / "config" / "ki-dev-bewerbung" / "config.toml"
        zeilen = [f'{name} = "{ordner}"' for name, ordner in quellen.items()]
        with config.open("a", encoding="utf-8") as datei:
            datei.write("\n".join(["[quellen]", *zeilen, ""]))

    def gut(self, *argumente):
        ergebnis = self.rufe(*argumente)
        assert (ergebnis.returncode, ergebnis.stderr) == (0, ""), ergebnis.stderr
        return ergebnis.stdout

    def objekte(self, ordner):
        """Kennung → Objekt aus ``aussagen`` oder ``quellen``."""
        return {
            pfad.stem: yaml.safe_load(pfad.read_text("utf-8"))
            for pfad in (self.daten / ordner).glob("*.yaml")
        }

    def aussage(self, text):
        (treffer,) = [
            a for a in self.objekte("aussagen").values() if a["text"] == text
        ]
        return treffer

    def quellen(self, text):
        """Die Quellen der Aussage mit ``text`` in ihrer Reihenfolge."""
        alle = self.objekte("quellen")
        return [
            alle[verweis.removeprefix("quelle:")]
            for verweis in self.aussage(text)["quellen"]
        ]

    def stand(self):
        """Pfad → Inhalt und Änderungszeit jeder Datei im Datenordner."""
        return {
            str(pfad.relative_to(self.daten)): (
                pfad.read_bytes(), pfad.stat().st_mtime_ns,
            )
            for pfad in self.daten.rglob("*") if pfad.is_file()
        }


def git_ordner(ordner, dateien):
    return _repo(ordner, dateien)


def dokumente(ordner, dateien):
    ordner.mkdir(parents=True)
    for name, inhalt in dateien.items():
        (ordner / name).write_text(inhalt, "utf-8")
    return ordner


def antwort(text, **felder):
    """Eine Antwort auf eine Vorabfrage, wie ein Lauf sie ablegt."""
    return {
        "kind": "motivation", "question": "Warum diese Stelle?",
        "answer": text, "title": "Erste Bewerbung", **felder,
    }
