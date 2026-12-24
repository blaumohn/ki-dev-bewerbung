"""Eine Bewerbung anlegen und den Ablauf dafür starten."""

import json
import os
import re
import shlex
import shutil
from contextlib import contextmanager
from dataclasses import dataclass
from pathlib import Path

from plumbum import local
from plumbum.commands.processes import ProcessExecutionError, ProcessTimedOut

from .daten import (
    WURZEL,
    StartFehler,
    bewerbung_schreiben,
    eingaben_kopieren,
    eingaben_pruefen,
    link_meldung,
    schema_kopieren,
    schema_pruefen,
    toml_lesen,
)
from .laufsprache import sprache_pruefen
from .previous import previous_schreiben

ABLAUF = WURZEL / "bewerbung.toml"
PROGRAMME = ("ki-dev", "bd", "git")
VOM_BEFEHL_GESETZT = ("workdir", "access_profile", "finalization")
FREIE_TABELLEN = ("container", "limits")
ZWEIG = "refs/heads/main"
# Zeitgrenze in Sekunden für jeden Aufruf von Programme.rufe (git, bd und
# ki-dev workdir init); sie laufen ohne Rückfrage und enden von selbst.
AUFRUF_ZEITGRENZE_S = 300
MELDUNG_ZEILEN = 5
FREIGEBEN = json.dumps({"event": "freigeben"})
AENDERN = json.dumps(
    {"event": "aendern", "hinweis": "Anschreiben kürzer, drei Absätze."},
    ensure_ascii=False,
)
BRIEF_AENDERN = json.dumps(
    {"event": "brief_aendern", "hinweis": "Anschreiben kürzer, drei Absätze."},
    ensure_ascii=False,
)
# Frage 1 mit dem ersten Vorschlag; Nummern und Texte trägt der Mensch ein.
VORABFRAGEN = json.dumps(
    {"event": "answered", "answers": [{"number": 1, "suggestion": 1}]}
)
# Nennt keine Nummer: Die Nummern der bestätigten (confirmed) und der nicht
# bestätigten Aussagen (rejected) trägt der Mensch selbst ein.
FREIGEBEN_CONFIRMED = json.dumps(
    {"event": "freigeben", "confirmed": [], "rejected": []}
)


@dataclass(frozen=True)
class Programme:
    """Volle Pfade aus PATH und die Umgebung für die Aufrufe."""

    pfade: dict
    env: dict

    @classmethod
    def finden(cls):
        pfade = {}
        for name in PROGRAMME:
            gefunden = shutil.which(name)
            if gefunden is None:
                raise StartFehler(f"{name} fehlt im PATH")
            pfade[name] = os.path.abspath(gefunden)
        return cls(pfade, _umgebung(pfade["git"]))

    def rufe(self, name, *argumente, ordner=None, **env):
        """Ausgabe des Programms; ein Fehler nennt Art und Ende der Meldung."""
        return _ausgabe_lesen(
            name, self.pfade[name], argumente, ordner, {**self.env, **env}
        )


def _umgebung(git):
    """Umgebung ohne Verweise auf ein anderes Repo oder anderes Beads.

    Namen und E-Mail für Git (GIT_AUTHOR_…) bleiben. Scheitert git, ist
    die Liste der Verweise unbekannt; das ist ein Fehler.
    """
    ausgabe = _ausgabe_lesen(
        "git", git, ("rev-parse", "--local-env-vars"), None, dict(os.environ)
    )
    return {
        name: wert for name, wert in os.environ.items()
        if name not in ausgabe.split()
        and not name.startswith(("BEADS_", "BD_"))
    }


def _ausgabe_lesen(name, pfad, argumente, ordner, env):
    """stdout eines Programms mit Exitcode 0 innerhalb der Zeitgrenze.

    Startfehler, Zeitüberschreitung und Exitcode melden sich getrennt.
    """
    befehl = local[pfad][list(argumente)]
    try:
        with _nur_umgebung(env), open(os.devnull, encoding="utf-8") as leer:
            _, ausgabe, _ = befehl.run(
                retcode=0, timeout=AUFRUF_ZEITGRENZE_S, cwd=ordner, stdin=leer
            )
    except ProcessTimedOut as fehler:
        raise StartFehler(
            f"{name} überschreitet die Zeitgrenze von "
            f"{AUFRUF_ZEITGRENZE_S} s"
        ) from fehler
    except ProcessExecutionError as fehler:
        raise StartFehler(
            _exit_meldung(name, fehler.retcode, fehler.stderr)
        ) from fehler
    except OSError as fehler:
        raise StartFehler(_start_meldung(name, fehler)) from fehler
    return ausgabe


def _start_meldung(name, fehler):
    return f"{name} startet nicht: {fehler.strerror or type(fehler).__name__}"


def _exit_meldung(name, code, stderr):
    """Exitcode und die letzten Zeilen von stderr."""
    ende = "\n".join(str(stderr).strip().splitlines()[-MELDUNG_ZEILEN:])
    meldung = f"{name} endet mit Exitcode {code}"
    return f"{meldung}: {ende}" if ende else meldung


@contextmanager
def _nur_umgebung(env):
    """Plumbum ergänzt sonst die eigene Umgebung; hier gilt nur ``env``."""
    with local.env():
        local.env.clear()
        local.env.update(env)
        yield


def _ablauf_starten(programme, argumente):
    """Exitcode von ki-dev; bei einem Signal 128 plus Signalnummer.

    Ein-/Ausgabe und Arbeitsordner sind die des Befehls: Der Lauf hält
    beim Menschen. Darum gibt es hier bewusst keine Zeitgrenze.
    """
    befehl = local[programme.pfade["ki-dev"]][list(argumente)]
    try:
        with _nur_umgebung(programme.env), befehl.popen(
            stdin=None, stdout=None, stderr=None, cwd=os.getcwd()
        ) as prozess:
            code = prozess.wait()
    except OSError as fehler:
        raise StartFehler(_start_meldung("ki-dev", fehler)) from fehler
    # Ein Signal meldet Plumbum als negative Zahl.
    return code if code >= 0 else 128 - code


def starten(orte, stelle, titel, max_zeichen, sprache=None, frueher=None):
    """Exitcode des Ablaufs.

    ``sprache`` ist die Sprache der Bewerbung, ohne Angabe ``None``; sie
    braucht eine Datumsform in ``orte.sprachen`` und steht dann in
    ``eingabe/bewerbung.json``. Mit ``frueher`` (eine
    ``FruehereBewerbung``) beginnt der Lauf bei dieser Bewerbung:
    ``eingabe/previous.json`` kommt dazu.
    """
    sprache_pruefen(sprache, orte.sprachen)
    programme = Programme.finden()
    profiltext = _profil_lesen(orte.profil)
    quellen = eingaben_pruefen(Path(os.path.abspath(stelle)), orte.daten)
    schemadateien = []
    if orte.schema is not None:
        schemadateien = schema_pruefen(orte.schema)
    if titel is not None and not titel.strip():
        raise StartFehler("--titel ist leer")
    if titel is not None and ("{{" in titel or "}}" in titel):
        raise StartFehler(
            "--titel enthält doppelte geschweifte Klammern ({{ oder }})"
        )
    nummer = orte.naechste_nummer()
    if titel is None:
        titel = f"Bewerbung {nummer}"
    basis = orte.basis / nummer
    arbeit = orte.bewerbungen / nummer
    profil = orte.profile / f"{nummer}.toml"
    angelegt = []
    with _aufraeumen(angelegt):
        with _schritt("Basis-Repo anlegen (ki-dev workdir init)"):
            _ordner_anlegen(basis, angelegt)
            bead = _basis_anlegen(programme, basis, titel, max_zeichen)
        with _schritt("Vorgang beschreiben (bd update)"):
            programme.rufe(
                "bd", "update", bead, f"--description={titel}",
                ordner=basis, BEADS_DIR=str(basis / ".beads"),
            )
        with _schritt("Arbeitsbaum anlegen"):
            _ordner_anlegen(arbeit, angelegt)
            _arbeitsbaum_anlegen(programme, basis, arbeit, nummer)
        with _schritt("Eingaben kopieren"):
            eingaben_kopieren(quellen, arbeit)
        if orte.schema is not None:
            with _schritt("Schema kopieren"):
                schema_kopieren(orte.schema, schemadateien, arbeit)
        with _schritt("Sprachen, Titel, Sprache und Korrekturrunden schreiben"):
            bewerbung_schreiben(
                orte.sprachen, titel, arbeit, orte.korrekturrunden,
                orte.confirmed / f"{nummer}.yaml", sprache,
                reader_rounds=orte.reader_rounds,
                answers_file=orte.antworten / f"{nummer}.yaml",
            )
        if frueher is not None:
            with _schritt("Frühere Bewerbung schreiben (previous.json)"):
                previous_schreiben(frueher.previous, arbeit)
        with _schritt("Profil schreiben"):
            _ordner_merken(profil.parent, angelegt)
            with profil.open("x", encoding="utf-8") as datei:
                angelegt.append(profil)
                datei.write(
                    _profil(profiltext, arbeit, basis, nummer)
                )
    programm = programme.pfade["ki-dev"]
    ablauf = ["-f", str(ABLAUF)]
    laeufe = ["--runs-dir", str(orte.laeufe)]
    start = [
        *ablauf, "start", bead, "--profile", str(profil),
        "--run-id", nummer, *laeufe,
    ]
    weiter = [*ablauf, "resume", nummer, "--answer", FREIGEBEN, *laeufe]
    aendern = [*ablauf, "resume", nummer, "--answer", AENDERN, *laeufe]
    brief_aendern = [
        *ablauf, "resume", nummer, "--answer", BRIEF_AENDERN, *laeufe,
    ]
    bestaetigt = [
        *ablauf, "resume", nummer, "--answer", FREIGEBEN_CONFIRMED, *laeufe,
    ]
    vorab = [
        *ablauf, "resume", nummer, "--answer", VORABFRAGEN, *laeufe,
    ]
    ueberarbeitet = [f"Überarbeitet: {frueher.nummer}"] if frueher else []
    print(
        f"Bewerbung: {nummer} {titel}",
        *ueberarbeitet,
        f"Arbeitsordner: {arbeit}",
        f"Profil dieser Bewerbung: {profil}",
        f"Läufe: {orte.laeufe}",
        f"Start: {shlex.join([programm, *start])}",
        f"Vorabfragen beantworten: {shlex.join([programm, *vorab])}",
        f"Fortsetzen: {shlex.join([programm, *weiter])}",
        f"Ändern: {shlex.join([programm, *aendern])}",
        f"Brief ändern: {shlex.join([programm, *brief_aendern])}",
        f"Mit unbelegten Aussagen: {shlex.join([programm, *bestaetigt])}",
        sep="\n", flush=True,
    )
    code = _ablauf_starten(programme, start)
    if code != 0 and not (orte.laeufe / nummer).exists():
        # ki-dev lehnt ab, bevor ein Lauf entsteht, etwa am Profil; seine
        # Meldung steht schon darüber. Ein Lauf dagegen bleibt mit allem.
        with _aufraeumen(angelegt), _schritt("Ablauf starten (ki-dev start)"):
            raise StartFehler(
                f"Exitcode {code}, kein Lauf angelegt; Meldung von ki-dev "
                "siehe oben"
            )
    return code


def _basis_anlegen(programme, basis, titel, max_zeichen, prefix="bewerbung"):
    """ID des Vorgangs im neuen Basis-Repo; ``prefix`` ist sein Präfix."""
    ausgabe = programme.rufe(
        "ki-dev", "workdir", "init", str(basis),
        f"--bead-title={titel}", "--prefix", prefix,
        "--handoff-max-chars", str(max_zeichen),
    )
    treffer = re.search(r"^Vorgang: (\S+)$", ausgabe, re.MULTILINE)
    if treffer is None:
        raise StartFehler("ki-dev nennt keinen Vorgang")
    return treffer[1]


def _arbeitsbaum_anlegen(programme, basis, arbeit, nummer):
    def git(*argumente):
        programme.rufe(
            "git", "-c", "core.hooksPath=/dev/null", "-C", str(basis),
            *argumente,
        )

    # Wie der erste Zweig heißt, hängt sonst von der Git-Config ab.
    git("branch", "-M", ZWEIG.removeprefix("refs/heads/"))
    git(
        "worktree", "add", "--quiet", "-b", f"bewerbung-{nummer}",
        str(arbeit),
    )


def _profil_lesen(pfad):
    """Text des Profils; was der Befehl selbst setzt, ist ein Fehler."""
    if pfad.is_symlink():
        raise StartFehler(link_meldung(pfad))
    text, inhalt = toml_lesen(pfad)
    _, ablauf = toml_lesen(ABLAUF)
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
        if rolle not in inhalt:
            raise StartFehler(f"{pfad}: Rolle {rolle} fehlt")
    return text


def _profil(text, arbeit, basis, nummer):
    def toml(wert):
        # JSON-Text ist auch ein gültiger TOML-Text.
        return json.dumps(str(wert), ensure_ascii=False)

    zeilen = [
        f"workdir = {toml(arbeit)}",
        'access_profile = "write"',
        "",
        text,
        "[finalization]",
        f"target_workdir = {toml(basis)}",
        f"target_ref = {toml(ZWEIG)}",
        f"commit_message = {toml(f'Bewerbung {nummer}')}",
    ]
    return "\n".join([*zeilen, ""])


@contextmanager
def _schritt(name):
    try:
        yield
    except (StartFehler, OSError, ValueError, shutil.Error) as fehler:
        raise StartFehler(f"{name}: {fehler}") from fehler


def _ordner_merken(ordner, angelegt):
    if not ordner.exists():
        ordner.mkdir()
        angelegt.append(ordner)


def _ordner_anlegen(ordner, angelegt):
    """Ordner samt Elternordner anlegen; er darf noch nicht da sein."""
    _ordner_merken(ordner.parent, angelegt)
    ordner.mkdir()
    angelegt.append(ordner)


@contextmanager
def _aufraeumen(angelegt):
    """Bei einem Fehler löschen, was dieser Aufruf in ``angelegt`` ablegt."""
    try:
        yield
    except BaseException as fehler:
        reste = [p for p in reversed(angelegt) if not _geloescht(p)]
        if reste and isinstance(fehler, StartFehler):
            liste = ", ".join(map(str, reste))
            raise StartFehler(
                f"{fehler}\nNicht gelöscht: {liste}"
            ) from fehler
        raise


def _geloescht(pfad):
    try:
        if not pfad.is_dir():
            pfad.unlink()
        elif re.fullmatch(r"[0-9]{4}", pfad.name):
            shutil.rmtree(pfad)
        elif not any(pfad.iterdir()):
            # Ein anderer Aufruf kann den Elternordner schon nutzen.
            pfad.rmdir()
    except OSError:
        return False
    return True
