"""Urteil der Probe: Was ein Lauf beanstandet oder fragt, gegen ``treffer``.

Eine Korrektur leert Befunde im Datensatz; das Urteil liest darum die
Ergebnisse aller Schritte aus ``laeufe/NUMMER/artifacts/``. Das ist ein
Format von ki-dev ohne eigenen Befehl; das Lesen steht nur hier, mit einer
Prüfung der Hülle und der Felder, die das Urteil braucht.

Gezählt werden nur diese Felder. Plätze, Briefe und Ersetzungen enthalten
den bemängelten Text immer und zählen nie.
"""

import json
import re

from bewerbung_ops.quotes import normalized
from bewerbung_ops.validierung import pruefen

from .daten import StartFehler

HIT = "getroffen"
NO_EFFECT = "gesehen ohne Folge"
MISSED = "verfehlt"
INCOMPLETE = "unvollständig geprüft"

# Mit diesen Ereignissen lösen die Befunde eines Schritts eine Korrektur aus.
_CORRECTION = ("korrektur", "zur_auswahl", "ueberarbeiten", "nachbessern")

_TEXTS = {"type": "array", "items": {"type": "string"}}


def _objects(*required, **properties):
    return {
        "type": "array",
        "items": {
            "type": "object", "required": list(required),
            "properties": {"text": {"type": "string"}, **properties},
        },
    }


_RESULT = {
    "type": "object",
    "properties": {
        "brief_befunde": _TEXTS,
        "auswahl_befunde": _TEXTS,
        "letter_notes": _TEXTS,
        "unsupported": _objects("quote", quote={"type": "string"}),
        "blind_notes": _objects(
            "text", "quotes",
            quotes=_objects("quote", quote={"type": "string"}),
        ),
        "update": {
            "type": "object",
            "properties": {
                "questions": _objects("text"),
                "befunde": _objects("befund", befund={"type": "string"}),
            },
        },
    },
    "if": {
        "required": ["event"],
        "properties": {"event": {"const": "unsupported"}},
    },
    "then": {"required": ["unsupported"]},
}

_ARTIFACT = {
    "type": "object",
    "anyOf": [{"required": ["result"]}, {"required": ["failed"]}],
    "properties": {"result": _RESULT},
}


def verdict(run_dir, entries):
    """``HIT``, ``NO_EFFECT`` oder ``MISSED`` für den Lauf in ``run_dir``."""
    effective, ineffective = _statements(_results(run_dir))
    if _names(effective, entries):
        return HIT
    return NO_EFFECT if _names(ineffective, entries) else MISSED


def _results(run_dir):
    """Die Ergebnisse der gelungenen Schritte in der Reihenfolge des Laufs."""
    files = sorted((run_dir / "artifacts").glob("*.json"))
    if not files:
        raise StartFehler(f"{run_dir}: keine Ergebnisse der Schritte")
    for file in files:
        artifact = _read_artifact(file)
        if "result" in artifact:
            yield artifact["result"]


def _read_artifact(file):
    try:
        artifact = json.loads(file.read_text("utf-8"))
        pruefen(_ARTIFACT, artifact)
    except OSError as error:
        raise StartFehler(f"{file}: {error.strerror}") from error
    except ValueError as error:
        raise StartFehler(f"{file}: unerwartetes Format") from error
    return artifact


def _statements(results):
    """Texte mit Folge (Korrektur, Frage an den Menschen) und ohne Folge."""
    effective, ineffective = [], []
    questions, review_findings = [], []
    for result in results:
        event = result.get("event")
        answer = result.get("update", {})
        # Frage und Befunde eines Agenten wirken erst im nächsten Schritt.
        questions = answer.get("questions", questions)
        review_findings = answer.get("befunde", review_findings)
        if event in _CORRECTION:
            effective += result.get("brief_befunde", [])
            effective += result.get("auswahl_befunde", [])
        elif event == "ask_human":
            effective += [question["text"] for question in questions]
        elif event == "unsupported":
            effective += [claim["quote"] for claim in result["unsupported"]]
            # Die übrigen Befunde leitet decide nach jeder Antwort des
            # Menschen in die Korrektur.
            effective += [finding["befund"] for finding in review_findings]
        ineffective += result.get("letter_notes", [])
        ineffective += _impressions(result.get("blind_notes", []))
    return effective, ineffective


def _impressions(notes):
    """Antwort und Zitate des Lesers ohne Vorwissen, nicht seine Frage."""
    return [
        text for note in notes
        for text in (note["text"], *(q["quote"] for q in note["quotes"]))
    ]


def _names(texts, entries):
    """Nennt ein Text einen Eintrag, Leerraum und Schreibung gleichgültig?

    Ein Eintrag trifft nur an Wortgrenzen: ``KI`` nicht in ``Kiel``.
    """
    patterns = [
        re.compile(rf"(?<!\w){re.escape(_comparable(entry))}(?!\w)")
        for entry in entries
    ]
    return any(
        p.search(_comparable(text)) for text in texts for p in patterns
    )


def _comparable(text):
    return normalized(text).casefold()
