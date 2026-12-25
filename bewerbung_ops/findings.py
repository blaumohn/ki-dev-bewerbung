"""Die Restliste: jeder Fund einer prüfenden Rolle; ohne Ein- und Ausgabe.

Kein Fund geht verloren. Er endet entweder als Befund in einer Korrektur
(``sent_to_correction``) oder als offener Fund an der Freigabe
(``open_findings``). ``open_entries`` bildet die offenen Funde in fester
Reihenfolge, ohne etwas zusammenzufassen, zu kürzen oder zu entdoppeln.
``restliste`` fügt beide Listen für ``ausgabe/restliste.yaml`` zusammen.

Funde, die eine spätere Runde überschreibt (übrige Alarme, offene Einwände
ohne Korrektur, die Antwort auf ``stumbles``, wenn sie an keine Korrektur
ging, Einwände mit ``decided``), legt
``archive`` bis zum Neubeginn ab. ``earlier_split`` trennt sie an der
Freigabe: Steht ein Zitat noch im Brief, in der gebauten Fassung oder in der
Stelle oder fehlt es, bleibt der Fund offen, sonst steht er nur in der
Restliste (``text_changed``).
"""

from .quotes import normalized
from .validierung import pruefen

STUMBLES = "stumbles"
REVIEWER = "pruefer"
LETTER_CHECKER = "letter_checker"
BLIND_READER = "blind_reader"

OPEN = "open"
SENT_TO_CORRECTION = "sent_to_correction"
TEXT_CHANGED = "text_changed"

# Reihenfolge der Arten, wie ``open_entries`` sie für die letzte Runde bildet.
ALARM, STUMBLES_KIND, DECIDED = "alarm", "stumbles", "decided"
# Einwände tragen ihre Art (``doubt``, ``weight``) und stehen nach den Alarmen.
_KIND_ORDER = (ALARM, "doubt", "weight", STUMBLES_KIND, DECIDED)
EARLIER_MARK = " (aus einer früheren Lesung)"

_TEXT = {
    "type": "string", "minLength": 1, "pattern": r"\S",
    "description": "nicht leerer Text erwartet",
}

REF_SCHEMA = {
    "type": "object", "description": "Objekt erwartet",
    "required": ["origin", "value"], "additionalProperties": False,
    "properties": {"origin": _TEXT, "value": _TEXT},
}

# Form eines offenen Funds; mit ki-dev abgestimmt, die Feldnamen gelten genau so.
FINDING_SCHEMA = {
    "type": "array", "description": "Liste erwartet",
    "items": {
        "type": "object", "description": "Objekt erwartet",
        "required": ["kind", "text", "refs", "suggestions", "free_text"],
        "additionalProperties": False,
        "properties": {
            "kind": {"const": "finding", "description": "finding erwartet"},
            "text": _TEXT,
            "refs": {
                "type": "array", "description": "Liste erwartet",
                "items": REF_SCHEMA,
            },
            "suggestions": {
                "type": "array", "description": "Liste erwartet",
                "maxItems": 0,
            },
            "free_text": {"const": True, "description": "true erwartet"},
        },
    },
}


def open_entries(letter_alarms, objections, kept, notes, decided):
    """Die offenen Funde der letzten Runde mit der Rolle, die sie gemeldet hat.

    Reihenfolge: übrige Alarme der Fragenliste, offene Einwände des
    HR-Lesers (``doubt``, dann ``weight``), Einwände, die die Korrektur
    stehen lässt, die Antwort auf ``stumbles`` mit allen Zitaten (fehlt in
    ``notes``, wenn sie an eine Korrektur ging), zuletzt Einwände mit
    ``decided``. Jeder Eintrag ist ``{"origin", "finding"}``.
    """
    ordered = sorted(objections, key=lambda o: o["kind"] != "doubt")
    entries = [
        _entry(item["origin"], item["text"], item["quotes"])
        for item in _alarm_items(letter_alarms)
    ]
    entries += [
        _entry(BLIND_READER, o["text"], o["quotes"]) for o in ordered
    ]
    entries += [
        _entry(
            BLIND_READER, f"{k['text']} Grund: {k['reason']}", k["quotes"]
        )
        for k in kept
    ]
    entries += [
        _entry(item["origin"], item["text"], item["quotes"])
        for item in [*_stumbles_items(notes), *_decided_items(decided)]
    ]
    return entries


def item_entries(items):
    """Abgelegte Funde (``kind``, ``origin``, ``text``, ``quotes``) als Einträge."""
    return [_entry(i["origin"], i["text"], i["quotes"]) for i in items]


def archive(earlier, letter_alarms, notes, decided, objections=()):
    """Die Funde, die die nächste Runde überschreibt, hinter die früheren.

    ``objections`` sind offene Einwände, die an keine Korrektur gingen;
    gesendete stehen schon in ``sent_to_correction``. Ein Fund, der schon
    abgelegt ist (gleiche Rolle, Text und Zitate), kommt nicht noch einmal
    dazu.
    """
    found = [
        *_alarm_items(letter_alarms), *_objection_items(objections),
        *_stumbles_items(notes), *_decided_items(decided),
    ]
    return [*earlier, *(item for item in found if item not in earlier)]


def earlier_split(earlier, current, texts):
    """Frühere Funde teilen: ``(stehen, geändert)`` als Einträge.

    ``texts`` sind Brief, gebaute Fassung und Stelle, Leerraum vereinheitlicht. Ein
    früherer Fund bleibt offen, wenn er kein Zitat hat oder mindestens ein
    Zitat noch wörtlich dort steht; ein Fund wie ein Fund der letzten
    Runde (``current``) steht nur dort. Die Reihenfolge folgt den Arten.
    Die offenen tragen ``EARLIER_MARK`` im Text.
    """
    taken = {_key(entry) for entry in current}
    standing, changed = [], []
    for item in sorted(earlier, key=lambda i: _KIND_ORDER.index(i["kind"])):
        entry = _entry(item["origin"], item["text"], item["quotes"])
        if _key(entry) in taken:
            continue
        if _is_standing(entry["finding"]["refs"], texts):
            entry["finding"]["text"] += EARLIER_MARK
            standing.append(entry)
        else:
            changed.append(entry)
    return standing, changed


def open_findings(entries):
    """Die offenen Funde allein, geprüft gegen ``FINDING_SCHEMA``."""
    findings = [entry["finding"] for entry in entries]
    pruefen(FINDING_SCHEMA, findings, "open_findings")
    return findings


def _alarm_items(letter_alarms):
    return [
        _item(ALARM, LETTER_CHECKER, a["text"], [a["quote"]])
        for a in letter_alarms
    ]


def _objection_items(objections):
    return [
        _item(o["kind"], BLIND_READER, o["text"], o["quotes"])
        for o in objections
    ]


def _stumbles_items(notes):
    return [
        _item(
            STUMBLES_KIND, BLIND_READER, n["text"],
            [q["quote"] for q in n["quotes"]],
        )
        for n in notes if n["id"] == STUMBLES
    ]


def _decided_items(decided):
    return [
        _item(
            DECIDED, BLIND_READER,
            f"{d['text']} (schon entschieden: {d['decided']})", d["quotes"],
        )
        for d in decided
    ]


def _item(kind, origin, text, quotes):
    """Ein Fund, wie die Laufdaten ihn für spätere Runden ablegen."""
    return {"kind": kind, "origin": origin, "text": text, "quotes": quotes}


def _key(entry):
    finding = entry["finding"]
    return (
        entry["origin"], finding["text"],
        tuple(ref["value"] for ref in finding["refs"]),
    )


def _is_standing(refs, texts):
    """Kein Zitat oder mindestens eines noch wörtlich in ``texts``."""
    return not refs or any(
        normalized(ref["value"]) in text for ref in refs for text in texts
    )


def _entry(origin, text, quotes):
    """Ein Fund der Rolle ``origin``; jedes nicht leere Zitat wörtlich."""
    refs = [
        {"origin": origin, "value": quote}
        for quote in quotes if quote.strip()
    ]
    finding = {
        "kind": "finding", "text": text, "refs": refs, "suggestions": [],
        "free_text": True,
    }
    return {"origin": origin, "finding": finding}


def sent(sent_before, origin, texts):
    """Die Befunde, die an eine Korrektur gehen, hinter die früheren gehängt."""
    return [
        *sent_before, *({"origin": origin, "text": text} for text in texts)
    ]


def restliste(entries, sent_to_correction, changed=()):
    """Inhalt von ``restliste.yaml``: offene, geänderte, dann gesendete.

    ``changed`` sind frühere Funde, deren Zitat im Text nicht mehr steht
    (``text_changed``). Es heißt bewusst nicht „behoben“: Niemand hat das
    geprüft.
    """
    return [
        _listed(OPEN, entry) for entry in entries
    ] + [
        _listed(TEXT_CHANGED, entry) for entry in changed
    ] + [
        {"state": SENT_TO_CORRECTION, "origin": s["origin"], "text": s["text"]}
        for s in sent_to_correction
    ]


def _listed(state, entry):
    return {
        "state": state, "origin": entry["origin"],
        "text": entry["finding"]["text"], "refs": entry["finding"]["refs"],
    }
