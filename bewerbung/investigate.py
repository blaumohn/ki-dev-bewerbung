"""Befehl ``untersuchen``: eine Frage zu einer Angabe an ``ki-dev -f
investigate``, das Ergebnis unbestätigt unter ``DATENORDNER/angaben/``.

Je Untersuchung entsteht ein Basis-Repo ``untersuchungen/NNNN`` mit einem
Vorgang (Frage, Ziel, Antwortform, ``source_refs``) und das Profil
``untersuchungen/NNNN.toml`` aus der Vorlage des Pakets: nur lesend, die
Ordner aus ``[quellen]`` als ``[container] references``. Der Lauf heißt
``untersuchung-NNNN`` im Laufordner des Datenordners; so kommt er keiner
Bewerbungsnummer in die Quere. ``untersuchen --weiter NNNN`` liest einen
schon gestarteten Lauf, etwa nach ``ki-dev resume``.
"""

import json
import os
import shlex
import tomllib
from pathlib import Path

from bewerbung_ops.entry_files import write_entries
from bewerbung_ops.validierung import pruefen

from .daten import NUMMER, StartFehler, link_meldung
from .investigate_report import ANSWER_FORM, last_report, statements
from .start import (
    ZWEIG,
    Programme,
    _ablauf_starten,
    _aufraeumen,
    _basis_anlegen,
    _ordner_anlegen,
    _schritt,
)

FLOW = "investigate"
PROFILE_TEMPLATE = Path(__file__).with_name("investigate_profile.toml")
REPORT_FILE = "bericht.md"
FINISHED = "finished"
# Grenzen der Felder im Beads-Speicher des Basis-Repos; ki-dev verlangt sie
# für Abläufe, deren Rollen Beads lesen.
FIELD_LIMIT = 8000
LIMITED_FIELDS = ("description", "design", "acceptance_criteria", "notes")
# Inhalt von .ki-dev/config.toml im Basis-Repo: keine Leitlinien.
GUIDELINES_CONFIG = "[guidelines]\nsources = []\n"
GOAL = (
    "Ziel: Aussagen über den eigenen Beitrag des Bewerbers (was er selbst "
    "entworfen, entschieden oder geprüft hat), jede mit Fundstelle und "
    "Umfang, nur aus den Quellen unten. Was die Quellen nicht belegen, ist "
    "keine Aussage."
)
# Was ``untersuchen`` aus der Ausgabe von ``ki-dev status`` liest.
_STATUS = {
    "type": "object", "required": ["status", "state", "reason"],
    "properties": {
        "status": {"type": "string"}, "state": {"type": "string"},
        "reason": {"type": ["string", "null"]},
        # Befehl zum Fortsetzen; ki-dev nennt ihn nur bei einem Halt.
        "next": {"type": "string", "pattern": r"\S"},
    },
}


def investigate(orte, question):
    """Exitcode 0, wenn ``angaben/NNNN.yaml`` angelegt ist.

    Fehlt ein Quellordner, hält der Befehl vor dem Start und legt nichts
    an. Hält der Lauf oder ist der Bericht nicht lesbar, bleibt der
    Bericht unter ``untersuchungen/NNNN/bericht.md`` und es entsteht keine
    Datei unter ``angaben/``.
    """
    if not question.strip():
        raise StartFehler("FRAGE ist leer")
    sources = _checked_sources(orte.quellen)
    programs = Programme.finden()
    template = _read_template()
    number = next_number(orte)
    base = _folder(orte) / number
    profile = base.with_suffix(".toml")
    run_id = f"untersuchung-{number}"
    created = []
    with _aufraeumen(created):
        with _schritt("Basis-Repo anlegen (ki-dev workdir init)"):
            _ordner_anlegen(base, created)
            bead = _basis_anlegen(
                programs, base, f"Untersuchung {number}", orte.max_zeichen,
                prefix="untersuchung",
            )
            _prepare_base(programs, base)
        with _schritt("Vorgang beschreiben (bd update)"):
            _describe(programs, base, bead, question, sources)
        with (
            _schritt("Profil schreiben"),
            profile.open("x", encoding="utf-8") as file,
        ):
            created.append(profile)
            file.write(_profile(template, base, number, sources))
    start = [
        "-f", FLOW, "start", bead, "--profile", str(profile),
        "--run-id", run_id, "--runs-dir", str(orte.laeufe),
    ]
    print(
        f"Untersuchung: {number}", f"Basis-Repo: {base}",
        f"Profil der Untersuchung: {profile}",
        f"Lauf: {orte.laeufe / run_id}",
        f"Start: {shlex.join([programs.pfade['ki-dev'], *start])}",
        sep="\n", flush=True,
    )
    code = _ablauf_starten(programs, start)
    if code != 0 and not (orte.laeufe / run_id).exists():
        with _aufraeumen(created), _schritt("Ablauf starten (ki-dev start)"):
            raise StartFehler(
                f"Exitcode {code}, kein Lauf angelegt; Meldung von ki-dev "
                "siehe oben"
            )
    entries = _result(programs, orte, run_id, base)
    if code != 0:
        raise StartFehler(
            f"Lauf {run_id} ({orte.laeufe / run_id}): ki-dev endet mit "
            f"Exitcode {code}"
        )
    return _store(orte, number, base, entries)


def resume(orte, number):
    """``untersuchen --weiter NNNN``: Ergebnis eines schon gestarteten Laufs.

    Ist der Lauf ``untersuchung-NNNN`` fertig, entsteht ``angaben/NNNN.yaml``
    wie nach einem ungestörten Lauf; hält er, nennt die Meldung Lauf,
    Status, Pfade und den ki-dev-Befehl zum Fortsetzen.
    """
    if not NUMMER.fullmatch(number):
        raise StartFehler(f"NNNN {number!r}: vierstellige Nummer erwartet")
    base = _folder(orte) / number
    if not base.is_dir():
        raise StartFehler(f"Untersuchung {number} fehlt: {base}")
    run_id = f"untersuchung-{number}"
    if not (orte.laeufe / run_id).is_dir():
        raise StartFehler(f"Lauf {run_id} fehlt: {orte.laeufe / run_id}")
    entries = _result(Programme.finden(), orte, run_id, base)
    return _store(orte, number, base, entries)


def _store(orte, number, base, entries):
    """Einträge unbestätigt nach ``angaben/NNNN.yaml``; ohne Eintrag nichts."""
    if not entries:
        print(f"keine belegte Aussage; Bericht: {base / REPORT_FILE}", flush=True)
        return 0
    target = orte.daten / "angaben" / f"{number}.yaml"
    if os.path.lexists(target):
        raise StartFehler(f"{target} gibt es schon; nichts geschrieben")
    write_entries(target, entries)
    print(f"Angaben (unbestätigt, {len(entries)}): {target}", flush=True)
    return 0


def _checked_sources(sources):
    """Name → Ordner; jeder ist da, kein Link, Ordnernamen verschieden.

    Im Container liegt jeder Ordner unter ``/references/<Ordnername>``.
    """
    if not sources:
        raise StartFehler(
            "config.toml nennt keine Quellen; trage sie unter [quellen] "
            "als Name = absoluter Ordner ein"
        )
    folders = {}
    for name, folder in sources.items():
        if folder.is_symlink():
            raise StartFehler(f"quellen.{name}: {link_meldung(folder)}")
        if not folder.is_dir():
            raise StartFehler(f"quellen.{name}: Ordner fehlt: {folder}")
        if folder.name in folders:
            raise StartFehler(
                f"quellen.{name}: Ordnername {folder.name} hat schon "
                f"quellen.{folders[folder.name]}; im Container gilt "
                "/references/<Ordnername>"
            )
        folders[folder.name] = name
    return dict(sources)


def _read_template():
    try:
        return PROFILE_TEMPLATE.read_text("utf-8")
    except OSError as error:
        raise StartFehler(f"{PROFILE_TEMPLATE}: {error.strerror}") from error


def _folder(orte):
    return orte.daten / "untersuchungen"


def next_number(orte):
    """Nächste Nummer nach ``untersuchungen/`` und ``angaben/``.

    Übersprungen wird eine Nummer mit Lauf oder Profil.
    """
    folder, entries = _folder(orte), orte.daten / "angaben"
    taken = set(orte.nummern(folder))
    if entries.is_dir():
        taken |= {p.stem for p in entries.glob("*.yaml")}
    numbers = sorted(n for n in taken if NUMMER.fullmatch(n))
    value = int(numbers[-1]) + 1 if numbers else 1
    while value <= 9999 and any(os.path.lexists(p) for p in (
        orte.laeufe / f"untersuchung-{value:04d}",
        folder / f"{value:04d}.toml",
    )):
        value += 1
    if value > 9999:
        raise StartFehler(f"{folder}: keine Nummer mehr frei")
    return f"{value:04d}"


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


def _describe(programs, base, bead, question, sources):
    """Frage und Ziel, Antwortform als Kriterium, Quellen als source_refs."""
    refs = [f"{name}: /references/{folder.name}"
            for name, folder in sources.items()]
    programs.rufe(
        "bd", "update", bead,
        f"--description=Frage: {question.strip()}\n\n{GOAL}",
        f"--acceptance=1. {ANSWER_FORM}",
        "--metadata=" + json.dumps(
            {"handoff": {"source_refs": refs}}, ensure_ascii=False
        ),
        ordner=base, BEADS_DIR=str(base / ".beads"),
    )


def _profile(template, base, number, sources):
    def toml(value):
        # JSON-Text ist auch ein gültiger TOML-Text.
        return json.dumps(str(value), ensure_ascii=False)

    references = ", ".join(toml(folder) for folder in sources.values())
    lines = [
        f"workdir = {toml(base)}",
        'access_profile = "read"',
        "",
        template,
        "[container]",
        f"references = [{references}]",
        "",
        "[finalization]",
        f"target_workdir = {toml(base)}",
        f"target_ref = {toml(ZWEIG)}",
        f"commit_message = {toml(f'Untersuchung {number}')}",
    ]
    return "\n".join([*lines, ""])


def _result(programs, orte, run_id, base):
    """Einträge des Berichts, leer ohne belegte Aussage.

    Ein Halt oder ein nicht lesbarer Bericht ist ein Fehler, der Lauf und
    Grund nennt; der Bericht bleibt in ``base/bericht.md``. KI-Text
    (Bericht, Urteil der Prüfung) stammt aus privaten Quellen und steht nie
    in der Meldung.
    """
    status = _status(programs, orte, run_id)
    run_dir = orte.laeufe / run_id
    try:
        report = last_report(run_dir)
        problem = None if report is not None else (
            "keine Rückmeldung der Untersuchungsrolle"
        )
    except ValueError as error:
        report, problem = None, str(error)
    kept = ""
    if report is not None:
        (base / REPORT_FILE).write_text(f"{report}\n", "utf-8")
        kept = f"; Bericht: {base / REPORT_FILE}"
    if status["status"] != FINISHED or status["reason"] is not None:
        reason = f", Grund von ki-dev: {status['reason']}" if (
            status["reason"] is not None
        ) else ""
        raise StartFehler(
            f"Lauf {run_id} hält: status {status['status']}, state "
            f"{status['state']}{reason}; Laufordner: {run_dir}{kept}; "
            f"{_resume_hint(status, orte, base)}"
        )
    try:
        if problem is not None:
            raise ValueError(problem)
        return statements(report)
    except ValueError as error:
        raise StartFehler(
            f"Lauf {run_id} ({run_dir}): Bericht nicht lesbar: {error}{kept}"
        ) from error


def _resume_hint(status, orte, base):
    """Befehl aus ``next`` von ``ki-dev status`` mit Profil und Laufordner.

    ``--profile NNNN.toml`` lässt dort erhöhte Grenzen gelten. Nennt
    ki-dev keinen Befehl, sagt der Hinweis das.
    """
    if "next" not in status:
        return "ki-dev status nennt keinen Befehl zum Fortsetzen"
    command = shlex.join([
        *shlex.split(status["next"]),
        "--profile", str(base.with_suffix(".toml")),
        "--runs-dir", str(orte.laeufe),
    ])
    return (
        f"fortsetzen: {command}, danach: python -m bewerbung untersuchen "
        f"--weiter {base.name}"
    )


def _status(programs, orte, run_id):
    """Status, Zustand und Grund aus ``ki-dev status``."""
    text = programs.rufe(
        "ki-dev", "-f", FLOW, "status", run_id, "--runs-dir", str(orte.laeufe),
    )
    try:
        status = json.loads(text)
        pruefen(_STATUS, status, "status")
    except ValueError as error:
        raise StartFehler(
            f"Lauf {run_id}: ki-dev status gibt kein lesbares JSON aus"
        ) from error
    return status
