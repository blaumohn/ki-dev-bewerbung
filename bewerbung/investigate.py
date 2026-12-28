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

import os
from pathlib import Path

from bewerbung_ops.entry_files import write_entries

from .config_schema import NO_SOURCES
from .daten import StartFehler, link_meldung
from .investigate_report import ANSWER_FORM, statements
from .readonly_run import (
    REPORT_FILE,
    ReadonlyRun,
    _ensure_guidelines_config,  # noqa: F401  (von hier rufen es die Tests)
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
from .start import Programme, _aufraeumen

FLOW = "investigate"
PREFIX = "untersuchung"
PROFILE_TEMPLATE = Path(__file__).with_name("investigate_profile.toml")
GOAL = (
    "Ziel: Aussagen über den eigenen Beitrag des Bewerbers (was er selbst "
    "entworfen, entschieden oder geprüft hat), jede mit Fundstelle und "
    "Umfang, nur aus den Quellen unten. Was die Quellen nicht belegen, ist "
    "keine Aussage."
)


def investigate(orte, question, note_start=None):
    """Exitcode 0, wenn ``angaben/NNNN.yaml`` angelegt ist.

    Fehlt ein Quellordner, hält der Befehl vor dem Start und legt nichts
    an. Hält der Lauf oder ist der Bericht nicht lesbar, bleibt der
    Bericht unter ``untersuchungen/NNNN/bericht.md`` und es entsteht keine
    Datei unter ``angaben/``.

    ``note_start(number, created)`` hält vor dem Start die Nummer fest und
    merkt die Datei dafür in ``created``: Scheitert der Befehl, bevor ein
    Lauf entsteht, wird sie mit gelöscht, danach bleibt sie.
    """
    if not question.strip():
        raise StartFehler("FRAGE ist leer")
    sources = _checked_sources(orte.quellen)
    programs = Programme.finden()
    template = _read_template()
    number = next_number(
        orte, _folder(orte), PREFIX, (orte.daten / "angaben").glob("*.yaml"),
    )
    run = _run(orte, number)
    created = []
    with _aufraeumen(created):
        bead = create_base(programs, run, orte.max_zeichen, created)
        describe(
            programs, run, bead, f"Frage: {question.strip()}\n\n{GOAL}",
            f"1. {ANSWER_FORM}", _source_refs(sources),
        )
        write_profile(run, template, sources.values(), created)
        if note_start is not None:
            note_start(number, created)
    code = launch(
        programs, run, bead, created,
        ("Untersuchung", "Profil der Untersuchung"),
    )
    entries = _result(programs, orte, run)
    check_exit(run, code)
    return _store(orte, run, entries)


def resume(orte, number):
    """``untersuchen --weiter NNNN``: Ergebnis eines schon gestarteten Laufs.

    Ist der Lauf ``untersuchung-NNNN`` fertig, entsteht ``angaben/NNNN.yaml``
    wie nach einem ungestörten Lauf; hält er, nennt die Meldung Lauf,
    Status, Pfade und den ki-dev-Befehl zum Fortsetzen.
    """
    check_number(number)
    run = _run(orte, number)
    check_started(run, "Untersuchung")
    entries = _result(Programme.finden(), orte, run)
    return _store(orte, run, entries)


def _run(orte, number):
    return ReadonlyRun(
        FLOW, _folder(orte) / number, orte.laeufe, PREFIX,
        f"Untersuchung {number}",
    )


def _store(orte, run, entries):
    """Einträge unbestätigt nach ``angaben/NNNN.yaml``; ohne Eintrag nichts."""
    if not entries:
        report = run.base / REPORT_FILE
        print(f"keine belegte Aussage; Bericht: {report}", flush=True)
        return 0
    target = orte.daten / "angaben" / f"{run.base.name}.yaml"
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
        raise StartFehler(NO_SOURCES)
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


def _source_refs(sources):
    return [f"{name}: /references/{folder.name}"
            for name, folder in sources.items()]


def _result(programs, orte, run):
    """Einträge des Berichts, leer ohne belegte Aussage.

    Ein Halt oder ein nicht lesbarer Bericht ist ein Fehler, der Lauf und
    Grund nennt; der Bericht bleibt in ``untersuchungen/NNNN/bericht.md``.
    """
    outcome = read_outcome(programs, run)
    check_finished(run, outcome, _resume_hint(outcome.status, orte, run.base))
    try:
        if outcome.problem is not None:
            raise ValueError(outcome.problem)
        return statements(outcome.report)
    except ValueError as error:
        raise StartFehler(
            f"Lauf {run.run_id} ({run.directory}): Bericht nicht lesbar: "
            f"{error}{outcome.kept}"
        ) from error


def _resume_hint(status, orte, base):
    return resume_hint(
        status, base.with_suffix(".toml"), orte.laeufe,
        f"python -m bewerbung untersuchen --weiter {base.name}",
    )
