"""Unbelegte Aussagen: Bestätigung an der Freigabe und Ablage; ohne KI.

Der Prüfer meldet unbelegte Aussagen, der Mensch nennt an der Freigabe die
Nummern, die er bestätigt. Bei ``freigeben`` gilt jede nicht genannte
Aussage als gestrichen und geht als Befund an die Rolle, die sie
geschrieben hat; bei ``aendern`` und ``brief_aendern`` bleibt sie offen.
Bestätigte Texte liegen in der Datei, die ``eingabe/ablauf.json`` als
``confirmed_file`` nennt; die Dateien früherer Bewerbungen liest
``read_confirmed_dir``.
"""

import os
from pathlib import Path

import yaml

from .routing import route
from .validierung import pruefen

CONFIRMED_SCHEMA = {
    "type": "array", "description": "Liste erwartet",
    "items": {
        "type": "object", "description": "Objekt erwartet",
        "required": ["text"], "additionalProperties": False,
        "properties": {"text": {
            "type": "string", "minLength": 1,
            "description": "nicht leerer Text erwartet",
        }},
    },
}


def release(context):
    """``freigeben``: Genannte Aussagen bestätigen, die übrigen streichen.

    Die Streichungen leitet ``route`` wie Befunde des Prüfers; bleibt keine
    Aussage offen, ist das Ereignis ``ok``. Fehlt ``confirmed`` bei offenen
    Aussagen oder stimmt eine Nummer nicht, ist es ``unclear``.
    """
    data = context.inputs
    state, problem = _confirm(data, required=True)
    if problem:
        return {
            "event": "unclear", "auswahl_befunde": [], "brief_befunde": [],
            "runde": data["runde"], **state,
        }
    struck = [
        {"ziel": claim["target"], "befund": _strike_finding(claim["quote"])}
        for claim in state["unsupported"]
    ]
    routing = route(
        struck, data["bogen"], data["runde"], data["korrekturrunden"],
    )
    return {**routing, **state, "unsupported": []}


def confirm_named(context):
    """``aendern``/``brief_aendern``: Nur die genannten Aussagen bestätigen.

    Die übrigen bleiben offen. Eine ungültige Nummer ist ``unclear``.
    """
    state, problem = _confirm(context.inputs, required=False)
    return {"event": "unclear" if problem else "done", **state}


_MISSING = (
    "freigeben braucht confirmed, solange unbelegte Aussagen offen sind: die "
    "Nummern der bestätigten Aussagen, [] bestätigt keine."
)


def _confirm(data, *, required):
    """Genannte Aussagen ablegen; (Laufdaten danach, Meldung oder ``None``).

    Mit Meldung wird nichts geschrieben, und jede Aussage bleibt offen.
    ``confirmed`` ist danach ``None``: Es gilt nur für eine Antwort. Ist die
    vorhandene Datei ungültig, bricht es mit ``ValueError`` ab, ohne sie zu
    ändern.
    """
    claims, numbers = data["unsupported"], data["confirmed"]
    problem = None
    if numbers is None:
        problem = _MISSING if required and claims else None
        numbers = []
    problem = problem or check_numbers(
        numbers, len(claims), "unbelegte Aussage(n)",
    )
    if problem:
        numbers = []
    quotes = [claims[n - 1]["quote"] for n in sorted(numbers)]
    if quotes:
        append_confirmed(Path(data["confirmed_file"]), quotes)
    state = {
        "confirmed_claims": extend_claims(data["confirmed_claims"], quotes),
        "unsupported": [
            claim for number, claim in enumerate(claims, 1)
            if number not in numbers
        ],
        "confirmed": None,
        "confirmation_findings": [problem] if problem else [],
        "hint_findings": [],
    }
    return state, problem


_NOT_INTEGER = "Die Nummern müssen ganze Zahlen ohne Dezimalstelle sein."


def check_numbers(numbers, count, subject):
    """Meldung zu ungültigen ``numbers``, sonst ``None``.

    Gültig ist jede Nummer als ``int`` von 1 bis ``count``, höchstens
    einmal; ``bool`` und ``1.0`` zählen nicht. ``subject`` benennt, was
    nummeriert ist (etwa ``Aussage(n)``). Die Meldung nennt nie mehr als
    die Nummern selbst.
    """
    if not all(_is_number(n) for n in numbers):
        return _NOT_INTEGER
    unknown = sorted({n for n in numbers if not 1 <= n <= count})
    if unknown:
        return _unknown_message(unknown, count, subject)
    repeated = sorted({n for n in numbers if numbers.count(n) > 1})
    if repeated:
        return _repeated_message(repeated)
    return None


def extend_claims(known, texts):
    """``known`` um die noch nicht enthaltenen ``texts`` fortschreiben."""
    new = [t for t in dict.fromkeys(texts) if t not in known]
    return [*known, *new]


def _is_number(value):
    """Eine Nummer ist ein ``int``; ``bool`` und ``1.0`` zählen nicht."""
    return isinstance(value, int) and not isinstance(value, bool)


def _unknown_message(unknown, count, subject):
    word = "Nummer" if len(unknown) == 1 else "Nummern"
    return (
        f"Die {word} {', '.join(map(str, unknown))} gibt es nicht. "
        f"Vorhanden: {count} {subject}."
    )


def _repeated_message(repeated):
    word = "Nummer" if len(repeated) == 1 else "Nummern"
    return (
        f"Die {word} {', '.join(map(str, repeated))} steht mehrfach: Jede "
        "Nummer darf nur einmal vorkommen."
    )


def _strike_finding(quote):
    return f"Streiche die Aussage „{quote}“; der Mensch hat sie nicht bestätigt."


def append_confirmed(path, texts):
    """Noch nicht enthaltene ``texts`` an die Datei ``path`` anhängen.

    Liest die vorhandene Datei und prüft sie gegen ``CONFIRMED_SCHEMA``,
    bevor etwas geschrieben wird. Der Ordner wird angelegt; geschrieben
    wird atomar über eine temporäre Datei.
    """
    existing = _read_confirmed(path)
    known = {entry["text"] for entry in existing}
    new = [t for t in dict.fromkeys(texts) if t not in known]
    if not new:
        return
    entries = [*existing, *({"text": t} for t in new)]
    path.parent.mkdir(parents=True, exist_ok=True)
    temp = path.with_name(f".{path.name}.neu")
    try:
        temp.write_text(
            yaml.safe_dump(entries, allow_unicode=True, sort_keys=False),
            encoding="utf-8",
        )
        temp.replace(path)
    finally:
        # Nach einem Fehler bleibt sonst die halbe Datei liegen.
        temp.unlink(missing_ok=True)


def read_confirmed_dir(folder, label):
    """Alle Texte aus ``folder/*.yaml``, nach Dateinamen sortiert.

    Jede Datei wird geprüft; jeder Text kommt nur einmal vor, in
    Lesereihenfolge. Ohne Ordner ist die Liste leer: noch nichts
    bestätigt. Meldungen nennen ``label/DATEI``, nie einen Wert.
    """
    if not os.path.lexists(folder):
        return []
    if not folder.is_dir():
        raise ValueError(f"{label} ist kein Ordner")
    texts = []
    for path in sorted(folder.glob("*.yaml")):
        entries = _read_confirmed(path, f"{label}/{path.name}")
        texts.extend(entry["text"] for entry in entries)
    return list(dict.fromkeys(texts))


def _read_confirmed(path, name=None):
    """Einträge der Datei; ohne Datei leer, ungültig ist ein Fehler.

    Die Meldungen nennen die Datei (``name``, sonst ``path``) und den
    Feldpfad, nie einen Wert; bei YAML- und Zeichenfehlern fehlt darum
    auch die Meldung der Bibliothek.
    """
    name = name or path
    if not path.exists() and not path.is_symlink():
        return []
    try:
        data = yaml.safe_load(path.read_text(encoding="utf-8"))
    except OSError as error:
        raise ValueError(f"{name} nicht lesbar: {error.strerror}") from error
    except (UnicodeDecodeError, yaml.YAMLError):
        raise ValueError(f"{name} ist kein gültiges YAML") from None
    try:
        pruefen(CONFIRMED_SCHEMA, data, "confirmed")
    except ValueError as error:
        raise ValueError(f"{name}: {error}") from error
    return data
