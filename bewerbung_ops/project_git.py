"""Ein Git-Repo im Stand HEAD lesen; die einzige Stelle mit Git-Aufrufen dafür.

Jeder Aufruf läuft mit ``git -C ORDNER``, einer Zeitgrenze und ohne die
Variablen ``GIT_*`` des Anwenders. Meldungen nennen Unterbefehl und Grund,
nie die Ausgabe von git.
"""

import os
import shutil
from contextlib import contextmanager

from plumbum import local
from plumbum.commands.processes import (
    ProcessExecutionError,
    ProcessTimedOut,
    run_proc,
)

GIT_TIMEOUT_S = 60
# Arten von Einträgen, die keine Datei des Projekts sind.
_SYMLINK_MODE = "120000"


class GitError(Exception):
    """Der Stand HEAD ist nicht lesbar; Meldung für den Anwender."""


def head(folder):
    """Commit (volle Kennung) und Tag (JJJJ-MM-TT) des Standes HEAD."""
    code, output = _git(
        folder, "rev-parse", "--verify", "--quiet", "HEAD^{commit}",
        codes=(0, 1),
    )
    if code == 1:
        raise GitError("hat noch keinen Commit")
    commit = output.decode("ascii").strip()
    _, day = _git(
        folder, "show", "--no-patch", "--no-show-signature", "--format=%cs",
        commit,
    )
    return commit, day.decode("ascii").strip()


def list_files(folder, commit):
    """Pfade aller Dateien des Standes, ohne Symlinks und Submodule."""
    _, output = _git(folder, "ls-tree", "-r", "-z", "--full-tree", commit)
    files = []
    for entry in _text(output, "ein Dateiname").split("\0"):
        if not entry:
            continue
        mode, kind, _ = entry.partition("\t")[0].split(" ")
        if kind == "blob" and mode != _SYMLINK_MODE:
            files.append(entry.partition("\t")[2])
    return files


def read_text(folder, commit, path):
    """Text der Datei ``path`` im Stand ``commit``, ohne BOM am Anfang."""
    _, output = _git(folder, "cat-file", "blob", f"{commit}:{path}")
    return _text(output, path).removeprefix("\ufeff")


def _text(output, name):
    try:
        return output.decode("utf-8")
    except UnicodeDecodeError:
        raise GitError(f"{name} ist kein UTF-8") from None


def _git(folder, *arguments, codes=(0,)):
    """Exitcode und stdout als Bytes; andere Exitcodes sind ein Fehler.

    ``--git-dir`` hält git in diesem Ordner: Bei einem unbrauchbaren
    ``.git`` läse es sonst ein Repo darüber.
    """
    name = f"git {arguments[0]}"
    program = shutil.which("git")
    if program is None:
        raise GitError("git fehlt im PATH")
    command = local[program][
        ["-C", str(folder), "--git-dir=.git", *arguments]
    ]
    try:
        with _without_git_variables(), open(os.devnull, "rb") as empty:
            process = command.popen(stdin=empty)
            # Plumbum ließe Bytes, die kein UTF-8 sind, sonst still weg.
            process.custom_encoding = None
            code, output, _ = run_proc(process, codes, GIT_TIMEOUT_S)
    except ProcessTimedOut as error:
        raise GitError(
            f"{name} überschreitet die Zeitgrenze von {GIT_TIMEOUT_S} s"
        ) from error
    except ProcessExecutionError as error:
        raise GitError(f"{name} endet mit Exitcode {error.retcode}") from error
    except OSError as error:
        raise GitError(
            f"{name} startet nicht: {error.strerror or type(error).__name__}"
        ) from error
    return code, output


@contextmanager
def _without_git_variables():
    """Umgebung ohne ``GIT_*``, etwa Verweise auf ein anderes Repo."""
    env = {n: v for n, v in os.environ.items() if not n.startswith("GIT_")}
    with local.env():
        local.env.clear()
        local.env.update(env)
        yield
