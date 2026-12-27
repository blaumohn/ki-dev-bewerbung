"""Befehl ``projekte``: die eigenen Projekte lesen, ohne KI.

Projekt ist jeder Ordner aus ``[quellen]``, der ein Git-Repo ist. Je Projekt
entsteht das Objekt ``projekt:NAME`` (``bewerbung_ops.objects``) aus dem Stand
HEAD, nicht aus dem Arbeitsbaum: Nur so stimmen Fundstelle und Commit überein.
Der Befehl löscht nichts. Meldungen nennen Namen, Pfade und Gründe, nie Text der README.
"""

import os
import sys

from bewerbung_ops import project_git
from bewerbung_ops.objects import OBJECT_ID, read_objects, write_objects

from .config_schema import NO_SOURCES
from .daten import StartFehler, link_meldung
from .project_scan import packages, parts, passages, readme


def scan(orte):
    """Exitcode 0, wenn jedes Git-Repo aus ``[quellen]`` gelesen ist.

    Scheitert ein Projekt, laufen die übrigen weiter; am Ende Exitcode 1.
    """
    if not orte.quellen:
        raise StartFehler(NO_SOURCES)
    try:
        (stored,) = read_objects(orte.daten, "projekt")
    except ValueError as error:
        raise StartFehler(str(error)) from error
    failed = False
    for name, folder in orte.quellen.items():
        try:
            line = _scan_source(orte, name, folder)
        except (StartFehler, project_git.GitError, OSError) as error:
            failed = True
            kept = f"; projekt:{name} bleibt unverändert" if name in stored else ""
            print(
                f"Fehler: quellen.{name}: {error}{kept}", file=sys.stderr, flush=True,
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
    if not OBJECT_ID.fullmatch(name):
        raise StartFehler(
            "der Name wird zum Dateinamen und darf nur Buchstaben, Ziffern, "
            "Binde- und Unterstrich enthalten"
        )
    project = _read_project(name, folder)
    try:
        write_objects(orte.daten, [project])
    except ValueError as error:
        raise StartFehler(str(error)) from error
    return f"projekt:{name} (Stand {project['commit'][:7]})"


def _read_project(name, folder):
    """Das Objekt aus dem Stand HEAD."""
    commit, date = project_git.head(folder)
    files = project_git.list_files(folder, commit)
    path = readme(files)
    if path is None:
        raise StartFehler(f"README fehlt im Stand HEAD: {folder}")
    return {
        "art": "projekt", "id": name, "commit": commit, "date": date,
        "passages": passages(
            path, project_git.read_text(folder, commit, path)
        ),
        "parts": parts(files), "packages": packages(files),
    }
