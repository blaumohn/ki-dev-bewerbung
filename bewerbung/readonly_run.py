"""Ein nur lesender ki-dev-Lauf zu einer Frage: anlegen, starten, einlesen.

Gemeinsamer Weg von ``untersuchen`` (``investigate``) und ``rat``
(``advice``): Je Aufruf entsteht ein Basis-Repo ``ORDNER/NNNN`` mit einem
Vorgang (Frage, Kriterien, ``source_refs``) und daneben das Profil
``ORDNER/NNNN.toml``: nur lesend, die Quellen als ``[container]
references``. Der Lauf heißt ``PRÄFIX-NNNN`` im Laufordner des
Datenordners. Was die Befehle fragen und aus dem Bericht machen, steht in
ihren eigenen Modulen.

Der Bericht steht in ``LAUF/artifacts/*.json``, einem Format von ki-dev
ohne eigenen Befehl; gelesen werden nur Hülle und ``update.feedback``.
"""

import json
import os
import shlex
import tomllib
from dataclasses import dataclass
from pathlib import Path

from bewerbung_ops.validierung import pruefen

from .daten import NUMMER, StartFehler
from .start import (
    ZWEIG,
    _ablauf_starten,
    _aufraeumen,
    _basis_anlegen,
    _ordner_anlegen,
    _schritt,
)

REPORT_FILE = "bericht.md"
FINISHED = "finished"
# Grenzen der Felder im Beads-Speicher des Basis-Repos; ki-dev verlangt sie
# für Abläufe, deren Rollen Beads lesen.
FIELD_LIMIT = 8000
LIMITED_FIELDS = ("description", "design", "acceptance_criteria", "notes")
# Inhalt von .ki-dev/config.toml im Basis-Repo: keine Leitlinien.
GUIDELINES_CONFIG = "[guidelines]\nsources = []\n"
# Was aus der Ausgabe von ``ki-dev status`` gelesen wird.
_STATUS = {
    "type": "object", "required": ["status", "state", "reason"],
    "properties": {
        "status": {"type": "string"}, "state": {"type": "string"},
        "reason": {"type": ["string", "null"]},
        # Befehl zum Fortsetzen; ki-dev nennt ihn nur bei einem Halt.
        "next": {"type": "string", "pattern": r"\S"},
    },
}
_ARTIFACT = {
    "type": "object",
    "anyOf": [{"required": ["result"]}, {"required": ["failed"]}],
    "properties": {
        "result": {
            "type": "object",
            "properties": {
                "update": {
                    "type": "object",
                    "properties": {"feedback": {"type": ["string", "null"]}},
                },
            },
        },
    },
}


@dataclass(frozen=True)
class ReadonlyRun:
    """Orte und Namen eines Laufs; ``base`` endet auf seine Nummer."""

    flow: str
    base: Path
    runs_dir: Path
    # Präfix von Vorgang und Lauf, etwa ``untersuchung``.
    prefix: str
    # Titel von Vorgang und Commit, etwa ``Untersuchung 0001``.
    title: str

    @property
    def profile(self):
        return self.base.with_suffix(".toml")

    @property
    def run_id(self):
        return f"{self.prefix}-{self.base.name}"

    @property
    def directory(self):
        return self.runs_dir / self.run_id


@dataclass(frozen=True)
class Outcome:
    """Status von ki-dev und Bericht; ohne Bericht sagt ``problem``, warum."""

    status: dict
    report: str | None
    problem: str | None
    # Zusatz einer Meldung mit dem Pfad des Berichts, ohne Bericht leer.
    kept: str


def next_number(orte, folder, prefix, results):
    """Nächste Nummer nach ``folder`` und den Dateinamen ``results``.

    Übersprungen wird eine Nummer mit Lauf oder Profil.
    """
    taken = {*orte.nummern(folder), *(path.stem for path in results)}
    numbers = sorted(n for n in taken if NUMMER.fullmatch(n))
    value = int(numbers[-1]) + 1 if numbers else 1
    while value <= 9999 and any(os.path.lexists(p) for p in (
        orte.laeufe / f"{prefix}-{value:04d}",
        folder / f"{value:04d}.toml",
    )):
        value += 1
    if value > 9999:
        raise StartFehler(f"{folder}: keine Nummer mehr frei")
    return f"{value:04d}"


def create_base(programs, run, max_chars, created):
    """ID des Vorgangs im neuen Basis-Repo ``run.base``."""
    with _schritt("Basis-Repo anlegen (ki-dev workdir init)"):
        _ordner_anlegen(run.base, created)
        bead = _basis_anlegen(
            programs, run.base, run.title, max_chars, prefix=run.prefix,
        )
        _prepare_base(programs, run.base)
    return bead


def _prepare_base(programs, base):
    """Hauptzweig, Feldgrenzen und Leitlinien, die ki-dev beim Start prüft.

    Ab dem ki-dev-Stand 254dc98 setzt ``workdir init`` das alles selbst.
    Ist nur noch dieser Stand im Einsatz, kann die Funktion samt
    ``_ensure_guidelines_config`` und den Konstanten dafür entfallen.
    """
    programs.rufe(
        "git", "-c", "core.hooksPath=/dev/null", "-C", str(base),
        "branch", "-M", ZWEIG.removeprefix("refs/heads/"),
    )
    beads = {"ordner": base, "BEADS_DIR": str(base / ".beads")}
    for field in LIMITED_FIELDS:
        programs.rufe(
            "bd", "config", "set", f"lint.max-chars.{field}",
            str(FIELD_LIMIT), **beads,
        )
    programs.rufe("bd", "config", "set", "validation.max-chars", "error",
                  **beads)
    _ensure_guidelines_config(base / ".ki-dev" / "config.toml")


def _ensure_guidelines_config(config):
    """``config`` anlegen; eine vorhandene muss dasselbe sagen und bleibt."""
    config.parent.mkdir(exist_ok=True)
    if not os.path.lexists(config):
        config.write_text(GUIDELINES_CONFIG, "utf-8")
        return
    try:
        found = tomllib.loads(config.read_text("utf-8"))
    except ValueError as error:
        raise StartFehler(f"{config}: kein gültiges TOML") from error
    if found != tomllib.loads(GUIDELINES_CONFIG):
        raise StartFehler(
            f"{config}: anderer Inhalt als erwartet (nur [guidelines] mit "
            "sources = []); nichts überschrieben"
        )


def describe(programs, run, bead, description, acceptance, source_refs):
    """Frage, Kriterien und Quellen in den Vorgang schreiben."""
    with _schritt("Vorgang beschreiben (bd update)"):
        programs.rufe(
            "bd", "update", bead,
            f"--description={description}", f"--acceptance={acceptance}",
            "--metadata=" + json.dumps(
                {"handoff": {"source_refs": source_refs}}, ensure_ascii=False
            ),
            ordner=run.base, BEADS_DIR=str(run.base / ".beads"),
        )


def write_profile(run, template, references, created):
    """``run.profile`` aus der Vorlage; ``references`` sind Ordner."""
    with (
        _schritt("Profil schreiben"),
        run.profile.open("x", encoding="utf-8") as file,
    ):
        created.append(run.profile)
        file.write(_profile(run, template, references))


def _profile(run, template, references):
    def toml(value):
        # JSON-Text ist auch ein gültiger TOML-Text.
        return json.dumps(str(value), ensure_ascii=False)

    folders = ", ".join(toml(folder) for folder in references)
    lines = [
        f"workdir = {toml(run.base)}",
        'access_profile = "read"',
        "",
        template,
        "[container]",
        f"references = [{folders}]",
        "",
        "[finalization]",
        f"target_workdir = {toml(run.base)}",
        f"target_ref = {toml(ZWEIG)}",
        f"commit_message = {toml(run.title)}",
    ]
    return "\n".join([*lines, ""])


def launch(programs, run, bead, created, labels):
    """Pfade zeigen und ki-dev starten; Exitcode von ki-dev.

    ``labels`` benennt Nummer und Profil in der Ausgabe. Lehnt ki-dev den
    Start ab, bevor ein Lauf entsteht, wird ``created`` wieder gelöscht.
    """
    start = [
        "-f", run.flow, "start", bead, "--profile", str(run.profile),
        "--run-id", run.run_id, "--runs-dir", str(run.runs_dir),
    ]
    number_label, profile_label = labels
    print(
        f"{number_label}: {run.base.name}", f"Basis-Repo: {run.base}",
        f"{profile_label}: {run.profile}",
        f"Lauf: {run.directory}",
        f"Start: {shlex.join([programs.pfade['ki-dev'], *start])}",
        sep="\n", flush=True,
    )
    code = _ablauf_starten(programs, start)
    if code != 0 and not run.directory.exists():
        with _aufraeumen(created), _schritt("Ablauf starten (ki-dev start)"):
            raise StartFehler(
                f"Exitcode {code}, kein Lauf angelegt; Meldung von ki-dev "
                "siehe oben"
            )
    return code


def check_exit(run, code):
    """Ein Exitcode ungleich 0 trotz fertigem Lauf ist ein Fehler."""
    if code != 0:
        raise StartFehler(
            f"Lauf {run.run_id} ({run.directory}): ki-dev endet mit "
            f"Exitcode {code}"
        )


def check_started(run, name):
    """Basis-Repo und Lauf sind da; ``name`` benennt sie in der Meldung."""
    if not run.base.is_dir():
        raise StartFehler(f"{name} {run.base.name} fehlt: {run.base}")
    if not run.directory.is_dir():
        raise StartFehler(f"Lauf {run.run_id} fehlt: {run.directory}")


def check_number(number):
    if not NUMMER.fullmatch(number):
        raise StartFehler(f"NNNN {number!r}: vierstellige Nummer erwartet")


def read_outcome(programs, run):
    """Status und Bericht des Laufs, der Bericht auch in ``REPORT_FILE``."""
    status = _status(programs, run)
    try:
        report = _last_report(run.directory)
        problem = None if report is not None else (
            "keine Rückmeldung der Untersuchungsrolle"
        )
    except ValueError as error:
        report, problem = None, str(error)
    kept = ""
    if report is not None:
        (run.base / REPORT_FILE).write_text(f"{report}\n", "utf-8")
        kept = f"; Bericht: {run.base / REPORT_FILE}"
    return Outcome(status, report, problem, kept)


def _status(programs, run):
    """Status, Zustand und Grund aus ``ki-dev status``."""
    text = programs.rufe(
        "ki-dev", "-f", run.flow, "status", run.run_id,
        "--runs-dir", str(run.runs_dir),
    )
    try:
        status = json.loads(text)
        pruefen(_STATUS, status, "status")
    except ValueError as error:
        raise StartFehler(
            f"Lauf {run.run_id}: ki-dev status gibt kein lesbares JSON aus"
        ) from error
    return status


def _last_report(run_dir):
    """``feedback`` des letzten Ergebnisses, das eines nennt; sonst ``None``.

    Eine spätere Antwort ohne Rückmeldung (``null``) ersetzt die frühere.
    Ein nicht lesbares Ergebnis ist ein ``ValueError`` mit Dateinamen.
    """
    report = None
    for file in sorted((run_dir / "artifacts").glob("*.json")):
        update = _read_artifact(file).get("result", {}).get("update", {})
        if "feedback" in update:
            report = update["feedback"]
    return report


def _read_artifact(file):
    try:
        artifact = json.loads(file.read_text("utf-8"))
        pruefen(_ARTIFACT, artifact)
    except OSError as error:
        raise ValueError(f"{file.name}: {error.strerror}") from error
    except ValueError as error:
        raise ValueError(f"{file.name}: unerwartetes Format") from error
    return artifact


def check_finished(run, outcome, hint):
    """Ein Halt ist ein Fehler, der Lauf, Status, Pfade und ``hint`` nennt.

    KI-Text (Bericht, Urteil der Prüfung) stammt aus privaten Quellen und
    steht nie in der Meldung.
    """
    status = outcome.status
    if status["status"] == FINISHED and status["reason"] is None:
        return
    reason = f", Grund von ki-dev: {status['reason']}" if (
        status["reason"] is not None
    ) else ""
    raise StartFehler(
        f"Lauf {run.run_id} hält: status {status['status']}, state "
        f"{status['state']}{reason}; Laufordner: {run.directory}"
        f"{outcome.kept}; {hint}"
    )


def resume_hint(status, profile, runs_dir, reread):
    """Befehl aus ``next`` von ``ki-dev status`` mit Profil und Laufordner.

    ``--profile NNNN.toml`` lässt dort erhöhte Grenzen gelten; ``reread``
    ist der Befehl, der den fortgesetzten Lauf danach einliest. Nennt
    ki-dev keinen Befehl, sagt der Hinweis das.
    """
    if "next" not in status:
        return "ki-dev status nennt keinen Befehl zum Fortsetzen"
    command = shlex.join([
        *shlex.split(status["next"]),
        "--profile", str(profile), "--runs-dir", str(runs_dir),
    ])
    return f"fortsetzen: {command}, danach: {reread}"
