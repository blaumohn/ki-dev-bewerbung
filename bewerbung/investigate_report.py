"""Antwortform und Bericht einer Untersuchung (``untersuchen``); ohne KI.

Die Untersuchungsrolle von ``ki-dev -f investigate`` gibt ihren Bericht
als ``feedback``. Jede gefundene Aussage steht darin als Block aus fünf
Zeilen in fester Reihenfolge (``ANSWER_FORM``); daraus entstehen Einträge
mit den Feldern der bestätigten Angaben (``CONFIRMED_SCHEMA``).

Der Bericht steht in ``LAUF/artifacts/*.json``, einem Format von ki-dev
ohne eigenen Befehl; gelesen werden nur Hülle und ``update.feedback``.
"""

import json
import re

from bewerbung_ops.confirmed_entries import CONFIRMED_SCHEMA, SCOPES
from bewerbung_ops.validierung import pruefen

# Feld der Angabe und Wort am Zeilenanfang, in der Reihenfolge des Blocks.
FIELDS = (
    ("text", "Aussage"), ("projekt", "Projekt"), ("quelle", "Quelle"),
    ("zitat", "Zitat"), ("umfang", "Umfang"),
)

ANSWER_FORM = "\n".join([
    "Antwortform im Bericht (feedback): Jede gefundene Aussage steht als",
    "Block aus genau diesen fünf Zeilen, in dieser Reihenfolge, ohne",
    "Aufzählungszeichen davor; Blöcke trennt eine Leerzeile:",
    "Aussage: die Aussage über den Bewerber, ein Satz",
    "Projekt: das Projekt, zu dem sie gehört",
    "Quelle: Fundstelle, Pfad unter /references/ mit Zeilen",
    "Zitat: kurzer Wortlaut an der Fundstelle",
    f"Umfang: einer von {', '.join(SCOPES)}",
    *(f"  {name}: {text}" for name, text in SCOPES.items()),
    (
        "Andere Zeilen (Vermutungen, offene Fragen) beginnen nicht mit "
        f"{', '.join(f'{word}:' for _, word in FIELDS)}"
    ),
])

_LABEL = re.compile(rf"({'|'.join(word for _, word in FIELDS)}):")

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


def last_report(run_dir):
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


def statements(report):
    """Einträge aus den Blöcken der Antwortform, geprüft.

    Ein Bericht ohne Block ergibt eine leere Liste: Was die Quellen nicht
    belegen, ist keine Aussage. Ein Block, dem eine Zeile fehlt, eine Zeile
    der Form außerhalb eines Blocks und ein Wert gegen ``CONFIRMED_SCHEMA``
    sind ein ``ValueError``; die Meldung nennt Aussage und Feld, keinen
    Wert.
    """
    lines = [line.strip() for line in report.splitlines()]
    entries, index = [], 0
    while index < len(lines):
        word = _label(lines[index])
        if word is None:
            index += 1
            continue
        if word != FIELDS[0][1]:
            raise ValueError(
                f"Zeile {index + 1}: {word} steht nicht im Block einer Aussage"
            )
        entries.append(_block(lines[index:index + len(FIELDS)], len(entries)))
        index += len(FIELDS)
    pruefen(CONFIRMED_SCHEMA, entries, "angaben")
    return entries


def _block(lines, position):
    """Eintrag aus den Zeilen eines Blocks; ``position`` zählt ab 0."""
    entry = {}
    for offset, (field, word) in enumerate(FIELDS):
        line = lines[offset] if offset < len(lines) else ""
        if _label(line) != word:
            raise ValueError(f"Aussage {position + 1}: Zeile {word} fehlt")
        entry[field] = line.partition(":")[2].strip()
    return entry


def _label(line):
    match = _LABEL.match(line)
    return match[1] if match else None
