"""Profil des Anwenders für den Startbefehl lesen und prüfen.

Das Profil nennt die Rollen des Ablaufs und freie Tabellen; was der
Startbefehl selbst setzt, darf es nicht enthalten. Eine Rolle aus
``FREIWILLIGE_ROLLEN`` darf fehlen: Dann ergänzt der Startbefehl für
ki-dev, das jede Rolle des Ablaufs im Profil verlangt, einen Platzhalter,
und ein Lauf, der die Rolle braucht, hält vorher (``without_translator``
in ``eingabe/bewerbung.json``).
"""

from dataclasses import dataclass

from .daten import StartFehler, link_meldung, toml_lesen

VOM_BEFEHL_GESETZT = ("workdir", "access_profile", "finalization")
FREIE_TABELLEN = ("container", "limits")
FREIWILLIGE_ROLLEN = ("uebersetzer",)
# Ohne vorgegebene Antworten scheitert der Platzhalter sichtbar, falls er
# je aufgerufen wird.
PLATZHALTER = """
# Vom Startbefehl: Das Profil nennt keinen Übersetzer.
[uebersetzer]
executor = "mock"
answers = []
"""


@dataclass(frozen=True)
class Profiltext:
    """Text des Profils und ob die Rolle uebersetzer fehlt."""

    text: str
    ohne_uebersetzer: bool

    def fuer_lauf(self):
        """Der Text, mit Platzhalter, wenn der Übersetzer fehlt."""
        return self.text + (PLATZHALTER if self.ohne_uebersetzer else "")


def profil_lesen(pfad, ablaufdatei):
    """Profil prüfen gegen die Rollen in ``ablaufdatei``.

    Was der Befehl selbst setzt, ist ein Fehler; ebenso eine fehlende
    Rolle, außer einer aus ``FREIWILLIGE_ROLLEN``.
    """
    if pfad.is_symlink():
        raise StartFehler(link_meldung(pfad))
    text, inhalt = toml_lesen(pfad)
    _, ablauf = toml_lesen(ablaufdatei)
    for feld in VOM_BEFEHL_GESETZT:
        if feld in inhalt:
            raise StartFehler(
                f"{pfad}: Feld {feld} setzt der Startbefehl, "
                "bitte entfernen"
            )
    for feld in inhalt:
        if feld not in (*ablauf["roles"], *FREIE_TABELLEN):
            raise StartFehler(
                f"{pfad}: Feld {feld} ist hier nicht erlaubt"
            )
    for rolle in ablauf["roles"]:
        if rolle not in inhalt and rolle not in FREIWILLIGE_ROLLEN:
            raise StartFehler(f"{pfad}: Rolle {rolle} fehlt")
    return Profiltext(text, "uebersetzer" not in inhalt)
