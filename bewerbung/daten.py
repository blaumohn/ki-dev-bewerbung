"""Config, Datenordner und Eingaben des Anwenders; ohne ki-dev."""

import json
import os
import posixpath
import re
import shutil
from dataclasses import dataclass
from pathlib import Path
from urllib.parse import unquote, urlsplit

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
    schema: Path | None = None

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
            f"Schema: {self.schema or 'kein Schema'}",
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
    fremd = sorted(set(inhalt) - {"daten", "schema"})
    if fremd:
        raise StartFehler(f"{config}: unbekanntes Feld {fremd[0]}")
    schema = None
    if "schema" in inhalt:
        schema = _absolut(config, inhalt, "schema")
        if not schema.is_file():
            raise StartFehler(f"{config}: schema: keine Datei: {schema}")
    if "daten" not in inhalt:
        return Orte(config, BEISPIELORDNER, False, schema)
    daten = _absolut(config, inhalt, "daten")
    if not daten.is_dir():
        raise StartFehler(f"{config}: daten: kein Ordner: {daten}")
    return Orte(config, daten, False, schema)


def _absolut(config, inhalt, feld):
    wert = inhalt[feld]
    if not isinstance(wert, str) or not os.path.isabs(wert):
        raise StartFehler(f"{config}: {feld} braucht einen absoluten Pfad")
    pfad = Path(wert)
    if pfad.is_symlink():
        raise StartFehler(f"{config}: {feld}: {link_meldung(pfad)}")
    return pfad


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


def schema_pruefen(schema):
    """Relative Namen des Schemas und aller verwiesenen Dateien.

    Folgt jedem ``$ref`` mit Dateiteil, auch in verwiesenen Dateien;
    ein Name ist relativ zum Ordner des Schemas. Prüft nur, dass jede
    Datei da und JSON ist; ein Fehler nennt die Datei.
    """
    ordner = schema.parent
    namen, offen = [], [schema.name]
    while offen:
        name = offen.pop(0)
        if name in namen:
            continue
        namen.append(name)
        pfad = ordner / name
        _datei_pruefen(pfad)
        try:
            inhalt = json.loads(pfad.read_text("utf-8"))
        except (OSError, UnicodeDecodeError) as fehler:
            raise StartFehler(f"{pfad} ist nicht lesbar: {fehler}") from fehler
        except ValueError as fehler:
            raise StartFehler(
                f"{pfad} ist kein gültiges JSON: {fehler}"
            ) from fehler
        for verweis in _verweise(inhalt):
            offen.append(_verwiesen(name, verweis, pfad))
    return namen


def _verweise(inhalt):
    if isinstance(inhalt, dict):
        for schluessel, wert in inhalt.items():
            if schluessel == "$ref" and isinstance(wert, str):
                yield wert
            else:
                yield from _verweise(wert)
    elif isinstance(inhalt, list):
        for wert in inhalt:
            yield from _verweise(wert)


def _verwiesen(name, verweis, pfad):
    """Name der Datei hinter ``verweis`` aus der Datei ``name``."""
    teile = urlsplit(verweis)
    if teile.scheme or teile.netloc or teile.path.startswith("/"):
        raise StartFehler(
            f"{pfad}: $ref {verweis} ist nicht relativ; nur Dateien neben "
            "dem Schema gehen"
        )
    if not teile.path:
        return name
    ziel = posixpath.normpath(
        posixpath.join(posixpath.dirname(name), unquote(teile.path))
    )
    if ziel == ".." or ziel.startswith("../"):
        raise StartFehler(
            f"{pfad}: $ref {verweis} führt aus dem Ordner des Schemas hinaus"
        )
    return ziel


def schema_kopieren(schema, namen, ziel):
    """Dateien nach ``ziel/eingabe/schema/``, die Datei des Schemas in
    ``ziel/eingabe/schema.txt``."""
    eingabe = ziel / "eingabe"
    for name in namen:
        datei = eingabe / "schema" / name
        datei.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(schema.parent / name, datei)
    (eingabe / "schema.txt").write_text(f"{schema.name}\n", "utf-8")
