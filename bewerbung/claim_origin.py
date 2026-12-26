"""Aus einem Eintrag des Eingangs das Objekt ``quelle``, ohne KI.

Eine Fundstelle ``/references/ORDNERNAME/PFAD[:ZEILEN]`` (so heißt ein Ordner
aus ``[quellen]`` im Container) wird zu ``ordner`` und ``fundstelle``. Jede
andere bleibt Text.
"""

import hashlib
import json
import re
from pathlib import PurePosixPath

from bewerbung_ops.objects import today

from .text_values import find_quote, is_git_repo

_LOCATION = re.compile(r"/references/(?P<folder>[^/]+)/(?P<location>[^/].*)")
_LINES = re.compile(r":[1-9][0-9]*(?:-[1-9][0-9]*)?\Z")
# „a.md Zeilen 3-4“ nennt Zeilen in freier Form, keinen Dateinamen.
_FREE_LINES = re.compile(r"\sZeilen?\s+[0-9]")
_ANSWER_TITLE = "Antwort auf eine Vorabfrage"


def short_hash(text):
    """Kennung aus einem Text; passt zu ``OBJECT_ID``."""
    return hashlib.sha256(text.encode("utf-8")).hexdigest()[:16]


def source_object(entry, project, folders):
    """Die Quelle des Eintrags, noch ohne Fund.

    ``project`` ist der Verweis auf das Projekt oder ``None``, ``folders``
    Name → Ordner aus ``[quellen]``. Die Kennung ist der Hash der Felder;
    ``with_finding`` ändert sie nicht, sonst wäre dieselbe Fundstelle an
    einem anderen Tag eine andere Quelle.
    """
    fields = _fields(entry, folders)
    if project is not None:
        fields["projekt"] = project
    elif "projekt" in entry.details:
        fields["titel"] += f" zu {entry.details['projekt']}"
    for name in ("frage", "zitat"):
        if name in entry.details:
            fields[name] = entry.details[name]
    identity = json.dumps(fields, ensure_ascii=True, sort_keys=True)
    return {"art": "quelle", "id": short_hash(identity), **fields}


def with_finding(source, folders):
    """Die Quelle mit ``gefunden`` (heute), wenn ihr Zitat dort steht.

    Ist die Fundstelle nicht lesbar, ist das ein ``SourceError``. Ohne
    Ordner oder Zitat gibt es nichts zu suchen.
    """
    if "ordner" not in source or "zitat" not in source:
        return source
    path = _LINES.sub("", source["fundstelle"])
    finding = find_quote(folders[source["ordner"]], path, source["zitat"])
    if not finding.found:
        return source
    found = {**source, "gefunden": today()}
    if finding.commit is not None:
        found["commit"] = finding.commit
    return found


def _fields(entry, folders):
    """``typ``, ``titel`` und Fundstelle nach der Form des Eintrags."""
    if "frage" in entry.details:
        title = entry.details.get("titel", _ANSWER_TITLE)
        return {"typ": "aeusserung", "titel": title, "fundstelle": entry.file}
    if "quelle" not in entry.details:
        return {
            "typ": "aeusserung", "titel": "Eigene Angabe",
            "fundstelle": entry.file,
        }
    located = _located(entry.details["quelle"], folders)
    if located is None:
        return {
            "typ": "aeusserung", "titel": "Fundstelle",
            "fundstelle": entry.details["quelle"],
        }
    name, location = located
    return {
        "typ": "projekt" if is_git_repo(folders[name]) else "dokument",
        "titel": f"Fundstelle in {name}", "ordner": name,
        "fundstelle": location,
    }


def _located(text, folders):
    """Name aus ``[quellen]`` und ``PFAD[:ZEILEN]`` darin oder ``None``."""
    match = _LOCATION.fullmatch(text)
    if match is None or _FREE_LINES.search(match["location"]):
        return None
    if ".." in PurePosixPath(match["location"]).parts:
        return None
    names = [n for n, folder in folders.items() if folder.name == match["folder"]]
    if len(names) != 1:
        return None
    return names[0], match["location"]
