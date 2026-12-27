"""Config, Datenordner und Eingaben des Anwenders; ohne ki-dev."""

import json
import os
import re
import shutil
import tomllib
from dataclasses import dataclass, field
from pathlib import Path

from bewerbung_ops.inputs import KORREKTURRUNDEN, READER_ROUNDS
from bewerbung_ops.sprachen import SPRACHE
from bewerbung_ops.validierung import pruefen

from .config_schema import BEISPIEL_SCHEMA, CONFIG_SCHEMA, MAX_ZEICHEN
from .sprachen import sprachen_zusammenlegen

WURZEL = Path(__file__).resolve().parent.parent
BEISPIELORDNER = WURZEL / "beispiele" / "fall"
BEISPIELSCHEMA = WURZEL / "beispiele" / "schemas" / "lebenslauf.schema.json"
BEISPIELCONFIG = WURZEL / "beispiele" / "config.toml"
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
    # Mitgelieferte Sprachen, je Sprache ersetzt durch [sprachen.XX] aus
    # config.toml; geprüft.
    sprachen: dict = field(default_factory=dict)
    # Korrekturrunden des Schreibers, danach übernimmt der Korrektor.
    korrekturrunden: int = 1
    # Korrekturrunden, die der HR-Leser auslösen darf.
    reader_rounds: int = READER_ROUNDS
    max_zeichen: int = MAX_ZEICHEN
    # Name → Ordner aus [quellen] für untersuchen und projekte; ungeprüft.
    quellen: dict = field(default_factory=dict)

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
    def confirmed(self):
        return self.daten / "confirmed"

    @property
    def antworten(self):
        return self.daten / "antworten"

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
    """Orte aus ``config.toml``; fehlt sie ganz, gilt das Beispiel."""
    config = config_ordner() / "config.toml"
    if not os.path.lexists(config):
        _, beispiel = toml_lesen(BEISPIELCONFIG)
        _config_pruefen(BEISPIELCONFIG, beispiel, BEISPIEL_SCHEMA)
        return Orte(
            config, BEISPIELORDNER, config_fehlt=True, schema=BEISPIELSCHEMA,
            sprachen=_sprachen(beispiel.get("sprachen", {})),
            korrekturrunden=beispiel.get("korrekturrunden", KORREKTURRUNDEN),
            reader_rounds=beispiel.get("reader_rounds", READER_ROUNDS),
        )
    if config.is_symlink():
        raise StartFehler(link_meldung(config))
    _, inhalt = toml_lesen(config)
    _vermerk_pruefen(config, inhalt)
    _config_pruefen(config, inhalt)
    schema = None
    if "schema" in inhalt:
        schema = _absolut(config, inhalt, "schema")
        if not schema.is_file():
            raise StartFehler(f"{config}: schema: keine Datei: {schema}")
    daten = _absolut(config, inhalt, "daten")
    if not daten.is_dir():
        raise StartFehler(f"{config}: daten: kein Ordner: {daten}")
    return Orte(
        config, daten, False, schema,
        sprachen=_sprachen(inhalt.get("sprachen", {})),
        korrekturrunden=inhalt.get("korrekturrunden", KORREKTURRUNDEN),
        reader_rounds=inhalt.get("reader_rounds", READER_ROUNDS),
        max_zeichen=inhalt.get("max_zeichen", MAX_ZEICHEN),
        quellen={n: Path(p) for n, p in inhalt.get("quellen", {}).items()},
    )


def _sprachen(eigene):
    """Mitgelieferte Sprachen, je Sprache ersetzt durch die der config."""
    try:
        return sprachen_zusammenlegen(eigene)
    except ValueError as fehler:
        raise StartFehler(str(fehler)) from fehler


def _vermerk_pruefen(config, inhalt):
    """Das gestrichene Feld ``vermerk`` weist auf den Baustein hin."""
    if "vermerk" in inhalt:
        raise StartFehler(
            f"{config}: Feld vermerk gibt es nicht mehr; lege den Text als "
            "Baustein vermerk in anschreiben/<sprache>/bausteine/vermerk.md "
            "und nenne ihn im Bogen mit {{baustein.vermerk}}"
        )


def _config_pruefen(config, inhalt, schema=CONFIG_SCHEMA):
    """Typen, Grenzen und erlaubte Felder gegen ``schema``."""
    try:
        pruefen(schema, inhalt)
    except ValueError as fehler:
        raise StartFehler(f"{config}: {fehler}") from fehler


def _absolut(config, inhalt, feld):
    """Pfad des Feldes: absolut und kein symbolischer Link."""
    wert = inhalt[feld]
    if not os.path.isabs(wert):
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
    """Quellen je Zielname; ein Fehler nennt die Datei.

    Lebenslauf und Anschreiben-Bögen sind je eine Datei oder ein Ordner;
    Bögen dürfen in Sprachordnern wie ``anschreiben/de/`` liegen. Dazu
    kommt jede ``*.yaml`` aus ``antworten/`` und ``projekte/``; sie landet unter
    ``eingabe/``. Fehlt der Ordner, kommt nichts dazu. Bestätigtes kommt aus
    der Ablage der Aussagen (``claim_inputs``).
    """
    _datei_pruefen(stelle)
    lebenslauf = _datei_oder_ordner(daten, "lebenslauf", "yaml", "YAML")
    boegen = _datei_oder_ordner(daten, "anschreiben", "md", "Markdown")
    return {
        "stelle.md": stelle,
        lebenslauf.name: lebenslauf,
        boegen.name: boegen,
        **_frueheren_dateien(daten / "antworten"),
        **_frueheren_dateien(daten / "projekte"),
    }


def _frueheren_dateien(ordner):
    """Zielname und Quelle je ``ordner/*.yaml``; kein Ordner: leer."""
    if not os.path.lexists(ordner):
        return {}
    if ordner.is_symlink():
        raise StartFehler(f"{ordner} ist ein symbolischer Link")
    if not ordner.is_dir():
        raise StartFehler(f"{ordner} ist kein Ordner")
    dateien = sorted(ordner.glob("*.yaml"))
    for datei in dateien:
        _datei_pruefen(datei)
    return {f"eingabe/{ordner.name}/{d.name}": d for d in dateien}


def _datei_oder_ordner(daten, name, endung, art):
    datei, ordner = daten / f"{name}.{endung}", daten / name
    vorhanden = [p for p in (datei, ordner) if os.path.lexists(p)]
    if not vorhanden:
        raise StartFehler(f"{datei} fehlt, ebenso {ordner}")
    if len(vorhanden) == 2:
        raise StartFehler(f"Es gibt {datei} und {ordner}; nur eines geht")
    (gefunden,) = vorhanden
    if gefunden == ordner:
        _ordner_pruefen(ordner, endung, art, sprachen=name == "anschreiben")
    else:
        _datei_pruefen(datei)
    return gefunden


def _datei_pruefen(pfad):
    if pfad.is_symlink():
        raise StartFehler(f"{pfad} ist ein symbolischer Link")
    if not pfad.is_file():
        raise StartFehler(f"{pfad} fehlt oder ist keine Datei")
    if not os.access(pfad, os.R_OK):
        raise StartFehler(f"{pfad} ist nicht lesbar")


def _ordner_pruefen(ordner, endung, art, sprachen=False):
    """Mit ``sprachen`` gelten Sprachordner wie ``de/``; daneben ist
    keine Datei ``*.ENDUNG`` erlaubt."""
    if ordner.is_symlink():
        raise StartFehler(f"{ordner} ist ein symbolischer Link")
    if not ordner.is_dir():
        raise StartFehler(f"{ordner} ist kein Ordner")
    for pfad in sorted(ordner.rglob("*")):
        if pfad.is_symlink() or not pfad.is_dir():
            _datei_pruefen(pfad)
    if sprachen and _sprachordner(ordner):
        direkt = sorted(ordner.glob(f"*.{endung}"))
        if direkt:
            raise StartFehler(
                f"{direkt[0]}: neben Sprachordnern liegen Bögen nur in "
                "einem Sprachordner, etwa anschreiben/de/"
            )
        return
    if not any(p.is_file() for p in ordner.glob(f"*.{endung}")):
        raise StartFehler(
            f"{ordner} enthält keine {art}-Datei (*.{endung})"
        )


def _sprachordner(ordner):
    return any(
        p.is_dir() and SPRACHE.fullmatch(p.name) for p in ordner.iterdir()
    )


def eingaben_kopieren(quellen, ziel):
    for name, quelle in quellen.items():
        if quelle.is_dir():
            shutil.copytree(quelle, ziel / name, symlinks=True)
        else:
            (ziel / name).parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(quelle, ziel / name)


def schema_pruefen(schema):
    """Relative Namen des Schemas und aller verwiesenen Dateien.

    Folgt jedem ``$ref`` mit Dateiteil an Schema-Stellen, auch in
    verwiesenen Dateien; ein Name ist relativ zum Ordner des Schemas.
    Prüft, dass jede Datei da und JSON ist, ihr ``$schema`` bekannt ist
    und kein absolutes ``$id`` über einem relativen Verweis steht; ein
    Fehler nennt die Datei.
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
        for verweis in _verweise(inhalt, pfad):
            offen.append(_verwiesen(name, verweis, pfad))
    return namen


def _verweise(inhalt, pfad):
    from bewerbung_ops.schema import verweise

    try:
        return verweise(inhalt, str(pfad))
    except ValueError as fehler:
        raise StartFehler(str(fehler)) from fehler


def _verwiesen(name, verweis, pfad):
    """Name der Datei hinter ``verweis`` aus der Datei ``name``."""
    from bewerbung_ops.schema import verwiesen

    try:
        return verwiesen(name, verweis)
    except ValueError as fehler:
        raise StartFehler(f"{pfad}: {fehler}") from fehler


def schema_kopieren(schema, namen, ziel):
    """Dateien nach ``ziel/eingabe/schema/``, die Datei des Schemas in
    ``ziel/eingabe/schema.txt``."""
    eingabe = ziel / "eingabe"
    for name in namen:
        datei = eingabe / "schema" / name
        datei.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(schema.parent / name, datei)
    (eingabe / "schema.txt").write_text(f"{schema.name}\n", "utf-8")


def bewerbung_schreiben(sprachen, titel, ziel, korrekturrunden,
                        confirmed_file, sprache=None, *, reader_rounds,
                        answers_file, without_translator=False):
    """``ziel/eingabe/sprachen.json``, ``ziel/eingabe/bewerbung.json``
    mit dem Titel (und der Sprache, wenn es eine gibt) und
    ``ziel/eingabe/ablauf.json`` mit den Korrekturrunden (auch denen des
    HR-Lesers) und der Datei
    der bestätigten Angaben und der Antworten auf Vorabfragen.
    ``without_translator``: Das Profil nennt keinen Übersetzer."""
    eingabe = ziel / "eingabe"
    eingabe.mkdir(exist_ok=True)
    ablauf = {
        "korrekturrunden": korrekturrunden,
        "reader_rounds": reader_rounds,
        "confirmed_file": str(confirmed_file),
        "answers_file": str(answers_file),
    }
    bewerbung = {"titel": titel}
    if sprache is not None:
        bewerbung["sprache"] = sprache
    if without_translator:
        bewerbung["without_translator"] = True
    for name, inhalt in (
        ("sprachen.json", sprachen), ("bewerbung.json", bewerbung),
        ("ablauf.json", ablauf),
    ):
        text = json.dumps(inhalt, ensure_ascii=False, indent=2)
        (eingabe / name).write_text(f"{text}\n", "utf-8")
