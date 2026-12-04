"""Eine Bewerbung anlegen und den Ablauf dafür starten."""

import json
import os
import re
import shlex
import shutil
import subprocess
import sys
import tempfile
from contextlib import contextmanager
from dataclasses import dataclass
from pathlib import Path

from .daten import (
    WURZEL,
    StartFehler,
    eingaben_kopieren,
    eingaben_pruefen,
    link_meldung,
    toml_lesen,
)

ABLAUF = WURZEL / "bewerbung.toml"
PROGRAMME = ("ki-dev", "bd", "git")
VOM_BEFEHL_GESETZT = ("workdir", "access_profile", "finalization")
FREIE_TABELLEN = ("container", "limits")
ZWEIG = "refs/heads/main"
FREIGEBEN = json.dumps({"event": "freigeben"})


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
        """Ausgabe des Programms; ein Fehler nennt seine Meldung."""
        ergebnis = subprocess.run(
            [self.pfade[name], *argumente], cwd=ordner,
            env={**self.env, **env}, capture_output=True, text=True,
            errors="replace", check=False, stdin=subprocess.DEVNULL,
        )
        if ergebnis.returncode != 0:
            meldung = (ergebnis.stderr or ergebnis.stdout).strip()
            raise StartFehler(meldung or f"Exitcode {ergebnis.returncode}")
        return ergebnis.stdout


def _umgebung(git):
    """Umgebung ohne Verweise auf ein anderes Repo oder anderes Beads.

    Namen und E-Mail für Git (GIT_AUTHOR_…) bleiben.
    """
    ausgabe = subprocess.run(
        [git, "rev-parse", "--local-env-vars"],
        capture_output=True, text=True, check=False,
    ).stdout
    return {
        name: wert for name, wert in os.environ.items()
        if name not in ausgabe.split()
        and not name.startswith(("BEADS_", "BD_"))
    }


def starten(orte, stelle, titel, max_zeichen):
    """Exitcode des Ablaufs."""
    programme = Programme.finden()
    profiltext = _profil_lesen(orte.profil)
    quellen = eingaben_pruefen(Path(os.path.abspath(stelle)), orte.daten)
    if titel is not None and not titel.strip():
        raise StartFehler("--titel ist leer")
    nummer = orte.naechste_nummer()
    if titel is None:
        titel = f"Bewerbung {nummer}"
    basis = orte.basis / nummer
    arbeit = orte.bewerbungen / nummer
    profil = orte.profile / f"{nummer}.toml"
    with _aufraeumen() as angelegt:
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
        with _schritt("Profil schreiben"):
            _ordner_merken(profil.parent, angelegt)
            with profil.open("x", encoding="utf-8") as datei:
                angelegt.append(profil)
                datei.write(
                    _profil(profiltext, arbeit, basis, nummer)
                )
    ablauf = [programme.pfade["ki-dev"], "-f", str(ABLAUF)]
    laeufe = ["--runs-dir", str(orte.laeufe)]
    start = [
        *ablauf, "start", bead, "--profile", str(profil),
        "--run-id", nummer, *laeufe,
    ]
    weiter = [*ablauf, "resume", nummer, "--answer", FREIGEBEN, *laeufe]
    print(
        f"Bewerbung: {nummer} {titel}",
        f"Arbeitsordner: {arbeit}",
        f"Profil dieser Bewerbung: {profil}",
        f"Läufe: {orte.laeufe}",
        f"Start: {shlex.join(start)}",
        f"Fortsetzen: {shlex.join(weiter)}",
        sep="\n", flush=True,
    )
    code = subprocess.run(start, env=programme.env, check=False).returncode
    # Ein Signal meldet subprocess als negative Zahl.
    return code if code >= 0 else 128 - code


def _basis_anlegen(programme, basis, titel, max_zeichen):
    ausgabe = programme.rufe(
        "ki-dev", "workdir", "init", str(basis),
        f"--bead-title={titel}", "--prefix", "bewerbung",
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
    with tempfile.TemporaryDirectory() as ordner:
        probe = Path(ordner) / "profil.toml"
        probe.write_text(
            _profil(text, Path(ordner), Path(ordner), "0000"), "utf-8"
        )
        container_process, load_profile = _ki_dev()
        try:
            container_process(load_profile(probe).container)
        except ValueError as fehler:
            raise StartFehler(f"{pfad}: {fehler}") from fehler
    return text


def _ki_dev():
    """Teile von ki_dev, die das Profil prüfen; erst hier geladen."""
    try:
        from ki_dev.runner.container import container_process
        from ki_dev.runner.profile import load_profile
    except ImportError as fehler:
        raise StartFehler(
            f"ki_dev fehlt für {sys.executable} ({fehler}); starte den "
            "Befehl mit dem Python, in dem ki-dev installiert ist"
        ) from fehler
    return container_process, load_profile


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
def _aufraeumen():
    """Bei einem Fehler löschen, was dieser Aufruf angelegt hat."""
    angelegt = []
    try:
        yield angelegt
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
