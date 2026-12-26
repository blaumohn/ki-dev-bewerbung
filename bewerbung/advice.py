"""Befehl ``rat``: Auskunft zu Stelle oder Brief über einen nur lesenden Lauf.

``rat ART ZIEL`` legt unter ``DATENORDNER/rat/`` das Basis-Repo ``NNNN``
mit der Lesemappe und das Profil ``NNNN.toml`` an und startet den Ablauf,
den die Vorlage der Art nennt (``advice_template``), als Lauf ``rat-NNNN``.
Der Bericht steht danach in ``rat/NNNN.md``. ``rat ART --weiter NNNN``
liest einen schon gestarteten Lauf, etwa nach ``ki-dev resume``.

``rat`` ist Auskunft: Eine Bewerbung ändert er nicht und hält er nicht an.
Meldungen nennen Pfade und Status, nie Text aus Unterlagen oder Bericht.
"""

import json
import os
import shlex
from pathlib import Path

from bewerbung_ops.validierung import pruefen

from .advice_template import check_kind, read_template
from .daten import NUMMER, StartFehler
from .reading_folder import FOLDER, documents, source_refs, write_folder
from .readonly_run import (
    ReadonlyRun,
    check_exit,
    check_finished,
    check_number,
    check_started,
    create_base,
    describe,
    launch,
    next_number,
    read_outcome,
    resume_hint,
    write_profile,
)
from .start import Programme, _aufraeumen, _schritt

PREFIX = "rat"
# Im Basis-Repo: Art, Ziel und Ablauf des Rats, für ``--weiter``.
RECORD_FILE = "rat.json"
_TEXT = {"type": "string", "minLength": 1}
_RECORD = {
    "type": "object", "required": ["kind", "target", "flow"],
    "additionalProperties": False,
    "properties": {"kind": _TEXT, "target": _TEXT, "flow": _TEXT},
}


def advise(orte, kind, target):
    """Exitcode 0, wenn der Bericht in ``rat/NNNN.md`` steht.

    ``target`` ist eine Stellendatei oder die Nummer einer Bewerbung; welche
    Unterlagen die Rollen daraus sehen, sagt die Vorlage der Art.
    Alles wird geprüft, bevor etwas entsteht. Hält der Lauf oder fehlt der
    Bericht, entsteht kein Ergebnis.
    """
    template = read_template(kind)
    target, job, application = _resolve_target(orte, target)
    found = documents(orte, template.documents, job, application)
    programs = Programme.finden()
    number = next_number(
        orte, _folder(orte), PREFIX, _folder(orte).glob("*.md"),
    )
    run = _run(orte, number, template.flow)
    record = {"kind": kind, "target": target, "flow": template.flow}
    created = []
    with _aufraeumen(created):
        bead = create_base(programs, run, orte.max_zeichen, created)
        with _schritt("Lesemappe anlegen"):
            write_folder(run.base / FOLDER, found)
            _write_record(run, record)
        describe(
            programs, run, bead, template.question, template.criteria,
            source_refs(found),
        )
        write_profile(run, template.profile, [run.base / FOLDER], created)
    code = launch(programs, run, bead, created, ("Rat", "Profil des Rats"))
    report = _report(programs, run, record)
    check_exit(run, code)
    return _store(run, record, report)


def resume(orte, kind, number):
    """``rat ART --weiter NNNN``: Ergebnis eines schon gestarteten Laufs."""
    check_kind(kind)
    check_number(number)
    base = _folder(orte) / number
    if not base.is_dir():
        raise StartFehler(f"Rat {number} fehlt: {base}")
    record = _read_record(base / RECORD_FILE)
    if record["kind"] != kind:
        raise StartFehler(
            f"Rat {number} ({base}) hat die Art {record['kind']}, nicht {kind}"
        )
    run = _run(orte, number, record["flow"])
    check_started(run, "Rat")
    return _store(run, record, _report(Programme.finden(), run, record))


def _resolve_target(orte, target):
    """Ziel (voller Pfad oder Nummer), Datei der Stelle, Ordner der Bewerbung.

    Eine Stellendatei hat keine Bewerbung: Der Ordner ist ``None``.
    """
    if not NUMMER.fullmatch(target):
        job = Path(os.path.abspath(target))
        return str(job), job, None
    folder = orte.bewerbungen / target
    if not folder.is_dir():
        raise StartFehler(f"Bewerbung {target} fehlt: {folder}")
    return target, folder / "stelle.md", folder


def _folder(orte):
    return orte.daten / "rat"


def _run(orte, number, flow):
    return ReadonlyRun(
        flow, _folder(orte) / number, orte.laeufe, PREFIX, f"Rat {number}",
    )


def _write_record(run, record):
    text = json.dumps(record, ensure_ascii=False, indent=2)
    (run.base / RECORD_FILE).write_text(f"{text}\n", "utf-8")


def _read_record(path):
    try:
        record = json.loads(path.read_text("utf-8"))
        pruefen(_RECORD, record)
    except OSError as error:
        raise StartFehler(f"{path}: {error.strerror}") from error
    except ValueError as error:
        raise StartFehler(f"{path}: unerwartetes Format") from error
    return record


def _report(programs, run, record):
    """Bericht des fertigen Laufs; ein Halt oder fehlender ist ein Fehler."""
    outcome = read_outcome(programs, run)
    command = f"python -m bewerbung rat {record['kind']}"
    hint = resume_hint(
        outcome.status, run.profile, run.runs_dir,
        f"{command} --weiter {run.base.name}",
    )
    check_finished(run, outcome, hint)
    problem = outcome.problem
    if problem is None and not outcome.report.strip():
        problem = "Bericht ist leer"
    if problem is not None:
        raise StartFehler(
            f"Lauf {run.run_id} ({run.directory}): status "
            f"{outcome.status['status']}, state {outcome.status['state']}, "
            f"aber kein Bericht: {problem}; {hint}; neuer Lauf: {command} "
            f"{shlex.quote(record['target'])}"
        )
    return outcome.report


def _store(run, record, report):
    """Bericht mit Art und Ziel im Kopf nach ``rat/NNNN.md``."""
    result = run.base.with_suffix(".md")
    if os.path.lexists(result):
        raise StartFehler(f"{result} gibt es schon; nichts geschrieben")
    target = record["target"]
    shown = f"Bewerbung {target}" if NUMMER.fullmatch(target) else target
    lines = [
        f"# Rat {run.base.name}", "", f"- Art: {record['kind']}",
        f"- Ziel: {shown}", "", report.strip(), "",
    ]
    result.write_text("\n".join(lines), "utf-8")
    print(f"Ergebnis: {result}", flush=True)
    return 0
