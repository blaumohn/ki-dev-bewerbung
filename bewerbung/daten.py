"""Config, Datenordner und Eingaben des Anwenders; ohne ki-dev."""

import os
import re
import shutil
from dataclasses import dataclass
from pathlib import Path

import tomllib

WURZEL = Path(__file__).resolve().parent.parent
BEISPIELORDNER = WURZEL / "beispiele" / "fall"
NUMMER = re.compile(r"[0-9]{4}")


class StartFehler(Exception):
    """Meldung an den Anwender, ohne Traceback."""


@dataclass(frozen=True)
class Orte:
    """Config und Datenordner mit vollem Pfad."""

    config: Path
    daten: Path
    config_fehlt: bool

    @property
    def profil(self):
        return self.config.with_name("profil.toml")

    @property
    def bewerbungen(self):
        return self.daten / "bewerbungen"

    @property
    def basis(self):
        return self.daten / "basis"

    @property
    def profile(self):
        return self.daten / "profile"

    @property
    def laeufe(self):
        return self.daten / "laeufe"

    def nummern(self, *ordner):
        """Vorhandene Nummern in den Ordnern, aufsteigend."""
        namen = {
            pfad.name for o in ordner if o.is_dir() for pfad in o.iterdir()
        }
        return sorted(n for n in namen if NUMMER.fullmatch(n))

    def belegt(self, nummer):
        """Ob die Nummer schon einen Lauf oder ein Profil hat."""
        return any(
            os.path.lexists(pfad)
            for pfad in (self.laeufe / nummer, self.profile / f"{nummer}.toml")
        )

    def naechste_nummer(self):
        vorhanden = self.nummern(self.bewerbungen, self.basis)
        zahl = int(vorhanden[-1]) + 1 if vorhanden else 1
        while zahl <= 9999 and self.belegt(f"{zahl:04d}"):
            zahl += 1
        if zahl > 9999:
            raise StartFehler(f"{self.daten}: keine Nummer mehr frei")
        return f"{zahl:04d}"

    def zeilen(self):
        zusatz = " (fehlt)" if self.config_fehlt else ""
        zeilen = [f"Config: {self.config}{zusatz}"]
        if self.config_fehlt:
            zeilen.append("Ohne config.toml gilt der Beispielordner.")
        zusatz = "" if self.profil.is_file() else " (fehlt)"
        return [
            *zeilen,
            f"Profil: {self.profil}{zusatz}",
            f"Datenordner: {self.daten}",
        ]


def config_ordner():
    eingestellt = os.environ.get("XDG_CONFIG_HOME", "")
    ordner = (
        Path(eingestellt) if os.path.isabs(eingestellt)
        else Path.home() / ".config"
    )
    return ordner / "ki-dev-bewerbung"


def toml_lesen(pfad):
    """Text und Inhalt; ein Fehler nennt die Datei."""
    try:
        text = pfad.read_text("utf-8")
        return text, tomllib.loads(text)
    except OSError as fehler:
        raise StartFehler(f"{pfad}: {fehler.strerror}") from fehler
    except ValueError as fehler:
        raise StartFehler(
            f"{pfad}: ist kein gültiges TOML: {fehler}"
        ) from fehler


def orte_lesen():
    config = config_ordner() / "config.toml"
    if not os.path.lexists(config):
        return Orte(config, BEISPIELORDNER, config_fehlt=True)
    if config.is_symlink():
        raise StartFehler(link_meldung(config))
    _, inhalt = toml_lesen(config)
    fremd = sorted(set(inhalt) - {"daten"})
    if fremd:
        raise StartFehler(f"{config}: unbekanntes Feld {fremd[0]}")
    if "daten" not in inhalt:
        return Orte(config, BEISPIELORDNER, config_fehlt=False)
    wert = inhalt["daten"]
    if not isinstance(wert, str) or not os.path.isabs(wert):
        raise StartFehler(f"{config}: daten braucht einen absoluten Pfad")
    daten = Path(wert)
    if daten.is_symlink():
        raise StartFehler(f"{config}: daten: {link_meldung(daten)}")
    if not daten.is_dir():
        raise StartFehler(f"{config}: daten: kein Ordner: {wert}")
    return Orte(config, daten, config_fehlt=False)


def link_meldung(pfad):
    return (
        f"{pfad} ist ein symbolischer Link; trage den echten Pfad ein"
    )


def eingaben_pruefen(stelle, daten):
    """Quellen je Zielname; ein Fehler nennt die Datei."""
    datei, ordner = daten / "lebenslauf.yaml", daten / "lebenslauf"
    vorhanden = [p for p in (datei, ordner) if os.path.lexists(p)]
    if not vorhanden:
        raise StartFehler(f"{datei} fehlt, ebenso {ordner}")
    if len(vorhanden) == 2:
        raise StartFehler(f"Es gibt {datei} und {ordner}; nur eines geht")
    (lebenslauf,) = vorhanden
    if lebenslauf == ordner:
        _ordner_pruefen(ordner)
    else:
        _datei_pruefen(datei)
    vorlage = daten / "vorlage.md"
    for pfad in (stelle, vorlage):
        _datei_pruefen(pfad)
    return {
        "stelle.md": stelle,
        lebenslauf.name: lebenslauf,
        "vorlage.md": vorlage,
    }


def _datei_pruefen(pfad):
    if pfad.is_symlink():
        raise StartFehler(f"{pfad} ist ein symbolischer Link")
    if not pfad.is_file():
        raise StartFehler(f"{pfad} fehlt oder ist keine Datei")
    if not os.access(pfad, os.R_OK):
        raise StartFehler(f"{pfad} ist nicht lesbar")


def _ordner_pruefen(ordner):
    if ordner.is_symlink():
        raise StartFehler(f"{ordner} ist ein symbolischer Link")
    if not ordner.is_dir():
        raise StartFehler(f"{ordner} ist kein Ordner")
    for pfad in sorted(ordner.rglob("*")):
        if pfad.is_symlink() or not pfad.is_dir():
            _datei_pruefen(pfad)
    if not any(p.is_file() for p in ordner.glob("*.yaml")):
        raise StartFehler(f"{ordner} enthält keine YAML-Datei (*.yaml)")


def eingaben_kopieren(quellen, ziel):
    for name, quelle in quellen.items():
        if quelle.is_dir():
            shutil.copytree(quelle, ziel / name, symlinks=True)
        else:
            shutil.copyfile(quelle, ziel / name)
