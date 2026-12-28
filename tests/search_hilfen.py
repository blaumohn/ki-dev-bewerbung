"""Hilfen zur Suche in den Quellen: Datenordner, config.toml, Ersatz für ki-dev.

Der Ersatz aus ``test_untersuchen`` gilt hier nur für ``-f investigate``; der
Lauf der Bewerbung geht unverändert an das echte ki-dev.
"""

import json
import os
import shutil
import subprocess
import sys

from ablauf_hilfen import ABLAUF
from test_untersuchen import BERICHT, ERSATZ, PASS

# Steht vor ERSATZ: reicht andere Abläufe durch und zählt die Starte.
INVESTIGATE_ONLY = '''\
import os, sys

if sys.argv[1:3] != ["-f", "investigate"]:
    os.execv(os.environ["ERSATZ_KI_DEV"], ["ki-dev", *sys.argv[1:]])
if sys.argv[3:4] == ["start"]:
    with open(os.path.join(os.environ["ERSATZ_ABLAGE"], "starts"), "a") as starts:
        starts.write(sys.argv[4] + "\\n")
'''


class SourceFolder:
    """Datenordner ``root`` mit einer Quelle und dem ersetzten ki-dev.

    ``env`` ist die Umgebung der Aufrufe; sie wird ergänzt.
    """

    def __init__(self, root, env):
        self.root, self.env = root, env
        self.source = root / "quellen"
        self.source.mkdir()
        self.config = root / "config" / "ki-dev-bewerbung" / "config.toml"
        self.config.parent.mkdir(parents=True)
        self.set_sources(self.source)
        self.log = root / "ablage"
        self.log.mkdir()
        script = root / "ersatz-ki-dev" / "ki-dev"
        script.parent.mkdir()
        script.write_text(
            f"#!{sys.executable}\n{INVESTIGATE_ONLY}{ERSATZ}", "utf-8",
        )
        script.chmod(0o755)
        env.update(
            PATH=f"{script.parent}{os.pathsep}{env['PATH']}",
            XDG_CONFIG_HOME=str(root / "config"),
            ERSATZ_KI_DEV=shutil.which("ki-dev"),
            ERSATZ_ABLAGE=str(self.log),
        )
        self.set_answers()

    def set_sources(self, *folders):
        """``[quellen]`` mit ``folders``; ohne Ordner fehlt die Tabelle."""
        lines = [f'q{n} = "{folder}"' for n, folder in enumerate(folders)]
        table = ["[quellen]", *lines] if folders else []
        self.config.write_text(
            "\n".join([f'daten = "{self.root}"', *table, ""]), "utf-8",
        )

    def set_answers(self, *reports, review=(PASS,)):
        """Berichte und Urteile der gestellten Untersuchung."""
        worker = [{"feedback": report} for report in reports or (BERICHT,)]
        for name, answers in (("WORKER", worker), ("REVIEW", review)):
            self.env[f"ERSATZ_{name}"] = json.dumps(
                [json.dumps(answer) for answer in answers]
            )

    @property
    def starts(self):
        """Wie oft eine Untersuchung gestartet wurde."""
        file = self.log / "starts"
        return len(file.read_text("utf-8").splitlines()) if file.exists() else 0


def resume_run(fall, *arguments):
    """``resume``, nach einem Fehler ohne ``--answer``: der fertige Prozess."""
    return subprocess.run(
        ["ki-dev", "-f", str(ABLAUF), "resume", "lauf", *arguments,
         "--runs-dir", str(fall.laeufe)],
        cwd=fall.ordner, env=fall.env, capture_output=True, text=True,
        check=False, timeout=180,
    )
