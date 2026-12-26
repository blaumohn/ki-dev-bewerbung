"""Befehl ``projekte``: die eigenen Projekte lesen, ohne KI.

Projekt ist jeder Ordner aus ``[quellen]``, der ein Git-Repo ist. Je Projekt
entsteht ``DATENORDNER/projekte/NAME.yaml`` (Vertrag:
``bewerbung_ops.project_files``) aus dem Stand HEAD, nicht aus dem
Arbeitsbaum: Nur so stimmen Fundstelle und Commit überein. Der Befehl löscht
nichts. Meldungen nennen Namen, Pfade und Gründe, nie Text der README.
"""

import os
import sys

from bewerbung_ops import project_git
from bewerbung_ops.entry_files import write_entries
from bewerbung_ops.project_files import PROJECT_NAME, PROJECT_SCHEMA
from bewerbung_ops.validierung import pruefen

from .config_schema import NO_SOURCES
from .daten import StartFehler, link_meldung
from .project_scan import packages, parts, passages, readme


def scan(orte):
    """Exitcode 0, wenn jedes Git-Repo aus ``[quellen]`` gelesen ist.

    Scheitert ein Projekt, laufen die übrigen weiter; am Ende Exitcode 1.
    """
    if not orte.quellen:
        raise StartFehler(NO_SOURCES)
    failed = False
    for name, folder in orte.quellen.items():
        try:
            line = _scan_source(orte, name, folder)
        except (StartFehler, project_git.GitError, OSError) as error:
            failed = True
            print(
                f"Fehler: quellen.{name}: {error}{_kept(orte, name)}",
                file=sys.stderr, flush=True,
            )
        else:
            print(f"{name}: {line}", flush=True)
    return 1 if failed else 0


def _scan_source(orte, name, folder):
    """Einen Ordner lesen, sein Projekt ablegen; die Zeile für die Ausgabe."""
    if folder.is_symlink():
        raise StartFehler(link_meldung(folder))
    if not folder.is_dir():
        raise StartFehler(f"Ordner fehlt: {folder}")
    if not os.path.lexists(folder / ".git"):
        return f"nicht gelesen: kein Git-Repo: {folder}"
    if not PROJECT_NAME.fullmatch(name):
        raise StartFehler(
            "der Name wird zum Dateinamen und darf nur Buchstaben, Ziffern, "
            "Binde- und Unterstrich enthalten"
        )
    project = _read_project(name, folder)
    target = _target(orte, name)
    write_entries(target, project)
    return f"{target} (Stand {project['commit'][:7]})"


def _read_project(name, folder):
    """Der Inhalt der Projektdatei aus dem Stand HEAD, geprüft."""
    commit, date = project_git.head(folder)
    files = project_git.list_files(folder, commit)
    path = readme(files)
    if path is None:
        raise StartFehler(f"README fehlt im Stand HEAD: {folder}")
    project = {
        "name": name, "commit": commit, "date": date,
        "passages": passages(
            path, project_git.read_text(folder, commit, path)
        ),
        "parts": parts(files), "packages": packages(files),
    }
    try:
        pruefen(PROJECT_SCHEMA, project, "project")
    except ValueError as error:
        raise StartFehler(str(error)) from error
    return project


def _kept(orte, name):
    """Hinweis auf die Projektdatei eines früheren Aufrufs, falls es sie gibt."""
    if not PROJECT_NAME.fullmatch(name):
        return ""
    target = _target(orte, name)
    return f"; {target} bleibt unverändert" if target.exists() else ""


def _target(orte, name):
    return orte.daten / "projekte" / f"{name}.yaml"
