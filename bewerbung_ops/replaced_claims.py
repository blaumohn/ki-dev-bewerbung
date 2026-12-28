"""Abgelöste Angaben: Vergleich mit dem alten Wert und Kontextblöcke; ohne KI.

Ein Eintrag in ``replaced_claims`` nennt die Frage (``number``), die
Fundstelle (``place``), den alten Wert (``before``, beliebiger JSON-Wert) und
den neuen (``after``, Text oder ``None``: entfällt ohne Ersatz). Verglichen
wird nur der alte Wert, nie der Einwand (``stands_in``). Ist die Liste leer,
zeigen die Blöcke dasselbe wie ``belege`` und ``fassung`` oder nichts. Wie
``blocks`` importiert dieses Modul kein ki_dev.
"""

import json
import re

from .block_teile import evidence_lines, indented, resume_lines, value_text
from .quotes import normalized

MARK = "[abgelöst]"
AGREED_LABEL = "Zugestimmte Angabe"
REPLACED_LABEL = "Abgelöst, nicht verwenden:"
RELEASE_STATE = "freigabe"


def stands_in(value, entry):
    """Steht der alte Wert des Eintrags irgendwo in ``value``?

    Ein Text zählt als ganze Textstelle in einem Text, alles andere als
    gleicher Wert. Ein leerer alter Wert steht nirgends.
    """
    if _old_spans(value, entry) or _is_old_value(value, entry):
        return True
    return any(stands_in(inner, entry) for inner in _inner_values(value))


def _inner_values(value):
    if isinstance(value, dict):
        return list(value.values())
    return value if isinstance(value, list) else []


def _is_old_value(value, entry):
    """Gleicher Wert und Typ; Texte vergleicht ``_old_spans``."""
    before = entry["before"]
    if isinstance(before, str) or before in (None, [], {}):
        return False
    # Als JSON sind anders als in Python 1 und true verschieden.
    return _as_json(value) == _as_json(before)


def _as_json(value):
    return json.dumps(value, sort_keys=True)


def _old_spans(value, entry):
    """Stellen des alten Textes in ``normalized(value)``.

    Innerhalb eines Vorkommens des neuen Werts zählt der alte nicht.
    """
    if not isinstance(value, str) or not isinstance(entry["before"], str):
        return []
    text = normalized(value)
    current = _spans(entry["after"] or "", text)
    return [
        (start, end) for start, end in _spans(entry["before"], text)
        if not any(first <= start and end <= last for first, last in current)
    ]


def _spans(wanted, text):
    """Anfang und Ende je Vorkommen an Wortgrenzen, auch überlappend.

    Eine Zahl mit Komma oder Punkt ist ein Wort: „30“ steht weder in
    „30.000“ noch in „2.30“.
    """
    needle = normalized(wanted)
    if not needle:
        return []
    pattern = rf"(?<!\w)(?<!\d[.,])(?={re.escape(needle)}(?!\w)(?![.,]\d))"
    return [
        (match.start(), match.start() + len(needle))
        for match in re.finditer(pattern, text)
    ]


def replaced_claims(turn):
    """Je Eintrag alter und jetzt gültiger Wert; ohne Einträge nichts.

    Der Mensch sieht an der Freigabe dazu, ob der alte Wert noch in der
    gebauten Fassung steht.
    """
    entries = turn.data["replaced_claims"]
    if not entries:
        return []
    if turn.state == RELEASE_STATE:
        return _release_lines(entries, turn.data["fassung"])
    lines = ["", "## Abgelöste Angaben, nicht verwenden", "", ROLE_RULES]
    for number, entry in enumerate(entries, 1):
        lines += _entry_lines(number, entry)
    return lines


ROLE_RULES = """\
Der Mensch hat diese Angaben abgelöst. Es gilt nur der neue Wert. Der alte ist
kein Beleg und gilt nicht als bestätigt, auch wenn er noch in
eingabe/aussagen/belegt.yaml, in einer gelisteten Datei, in Belegen oder im
Lebenslauf steht. Übernimm ihn nicht, auch nicht umformuliert."""

RELEASE_RULES = """\
Du hast diese Angaben abgelöst. Deine Lebenslauf-Dateien ändert der Ablauf
nicht."""


def _entry_lines(number, entry):
    lines = [
        "", f"{number}. Fundstelle: {normalized(entry['place'])}",
        "", "Alter Wert, abgelöst:", "",
        *indented(value_text(entry["before"])), "",
    ]
    if entry["after"] is None:
        return [*lines, "Jetzt gültig: nichts, die Angabe entfällt ohne Ersatz."]
    return [*lines, "Jetzt gültig:", "", *indented(entry["after"])]


def _release_lines(entries, resume):
    lines = ["", "## Abgelöste Angaben", "", RELEASE_RULES]
    for number, entry in enumerate(entries, 1):
        lines += [*_entry_lines(number, entry), "", _resume_note(entry, resume)]
    return [*lines, ""]


STILL_THERE = "ACHTUNG: Der alte Wert steht noch im gebauten Lebenslauf."
GONE = "Der alte Wert steht nicht mehr im gebauten Lebenslauf."
GONE_AS_WHOLE = (
    "Der alte Wert steht nicht mehr als Ganzes im gebauten Lebenslauf; "
    "einzelne Teile davon sucht das Programm nicht."
)


def _resume_note(entry, resume):
    if stands_in(resume, entry):
        return STILL_THERE
    return GONE_AS_WHOLE if _inner_values(entry["before"]) else GONE


def current_evidence(turn):
    """Die Belege ohne jeden, der sich auf einen alten Wert stützt."""
    entries = turn.data["replaced_claims"]
    return evidence_lines([
        claim for claim in turn.data["vorschlag"]["aussagen"]
        if not any(_rests_on(claim, entry) for entry in entries)
    ])


def _rests_on(claim, entry):
    """Beleg an oder unter der Fundstelle, oder der alte Wert steht darin."""
    source, place = claim["beleg"], entry["place"]
    return (
        source == place or source.startswith(f"{place}.")
        or stands_in([claim["text"], claim["wert"]], entry)
    )


def current_resume(turn):
    """Die gebaute Fassung, jeder alte Wert durch ``MARK`` ersetzt."""
    resume = turn.data["fassung"]
    for entry in turn.data["replaced_claims"]:
        resume = _marked(resume, entry)
    return resume_lines(resume)


def _marked(value, entry):
    if _is_old_value(value, entry):
        return MARK
    if isinstance(value, dict):
        return {key: _marked(inner, entry) for key, inner in value.items()}
    if isinstance(value, list):
        return [_marked(inner, entry) for inner in value]
    spans = _old_spans(value, entry)
    return _with_marks(normalized(value), spans) if spans else value


def _with_marks(text, spans):
    parts, done = [], 0
    for start, end in spans:
        if start >= done:
            parts += [text[done:start], MARK]
            done = end
    return "".join([*parts, text[done:]])


REPLACED_BLOCKS = {
    "replaced_claims": replaced_claims,
    "current_evidence": current_evidence,
    "current_resume": current_resume,
}


def agreed_lines(number, entries, note=""):
    """Zu einer Frage neuer und alter Wert; ohne Eintrag zu ihr nichts.

    Entfällt die Angabe, fehlt der neue Wert. ``note`` ergänzt seinen Namen.
    """
    own = [entry for entry in entries if entry["number"] == number]
    # Ein dict behält die Reihenfolge und nennt gleiche Werte einmal.
    agreed = dict.fromkeys(e["after"] for e in own if e["after"] is not None)
    replaced = dict.fromkeys(value_text(entry["before"]) for entry in own)
    lines = []
    for text in agreed:
        lines += ["", f"{AGREED_LABEL}{note}:", "", *indented(text)]
    for text in replaced:
        lines += ["", REPLACED_LABEL, "", *indented(text)]
    return lines
