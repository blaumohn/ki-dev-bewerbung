"""Leser ohne Vorwissen: Fragen, Texte und Auswertung der Antworten; ohne KI.

Die Rolle ``blind_reader`` liest Stelle, fertiges Anschreiben und
Lebenslauf und beantwortet die offenen Fragen aus ``blind_questions.yaml``
mit Text und Zitaten. ``evaluate_blind_read`` prüft die Antwort und macht
die Eindrücke für die Freigabe; sie sind keine Befunde und lösen weder
eine Korrektur noch eine Runde aus.
"""

from pathlib import Path

import yaml

from .quotes import normalized
from .store import ANSCHREIBEN_DATEI, AUSGABE_ORDNER
from .validierung import pruefen

QUESTIONS_FILE = Path(__file__).with_name("blind_questions.yaml")

_TEXT = {
    "type": "string", "minLength": 1,
    "description": "nicht leerer Text erwartet",
}

QUESTIONS_SCHEMA = {
    "type": "array", "description": "Liste erwartet", "minItems": 1,
    "items": {
        "type": "object", "description": "Objekt erwartet",
        "required": ["id", "question"], "additionalProperties": False,
        "properties": {"id": _TEXT, "question": _TEXT},
    },
}


def read_blind_questions(path=QUESTIONS_FILE):
    """Die Fragen aus ``path`` lesen und prüfen.

    Jede Frage hat ``id`` und ``question``; die ``id`` kommt nur einmal
    vor. Ein Fehler ist ein ``ValueError`` mit Dateiname und Feldpfad,
    nie mit einem Wert.
    """
    try:
        data = yaml.safe_load(path.read_text(encoding="utf-8"))
    except OSError as error:
        raise ValueError(f"{path.name} nicht lesbar: {error.strerror}") from error
    except (UnicodeDecodeError, yaml.YAMLError):
        raise ValueError(f"{path.name} ist kein gültiges YAML") from None
    try:
        pruefen(QUESTIONS_SCHEMA, data, "blind_questions")
        _check_unique_ids(data)
    except ValueError as error:
        raise ValueError(f"{path.name}: {error}") from error
    return data


def _check_unique_ids(questions):
    seen = set()
    for number, question in enumerate(questions):
        if question["id"] in seen:
            raise ValueError(f"blind_questions.{number}.id: doppelte id")
        seen.add(question["id"])


def read_letter_text(workdir):
    """Das zusammengesetzte Anschreiben, wie es unter ``ausgabe/`` liegt.

    Fehlt die Datei, ist das ein Fehler: Der Leser wird nur mit
    Anschreiben gerufen.
    """
    datei = Path(workdir) / AUSGABE_ORDNER / ANSCHREIBEN_DATEI
    return datei.read_text(encoding="utf-8")


def resume_text(fassung):
    """Die gebaute Fassung als YAML, wie die Übergabe sie zeigt."""
    return yaml.safe_dump(fassung, allow_unicode=True, sort_keys=False)


def evaluate_blind_read(context):
    """Die Antwort des Lesers prüfen und die Eindrücke für die Freigabe bilden.

    Die Form der Antwort (``id``, ``text``, ``quotes``) prüft das
    ``answer_schema`` der Rolle, nicht diese Op. Jede Frage der Liste muss
    genau einmal beantwortet sein, und jede ``id`` der Antwort muss einer
    Frage gehören. Sonst ist die Antwort abgewiesen: ``blind_findings``
    nennt Feldpfad und Grund, ``blind_notes`` ist leer, und
    ``blind_rejections`` zählt hoch. Beim ersten Mal (Zähler 0) ist das
    Ereignis ``rejected``: Der Lauf fragt den Leser genau einmal neu. Ist
    auch die zweite Antwort abgewiesen, ist das Ereignis ``gave_up``: Der
    Lauf geht ohne Eindrücke zur Freigabe, die die Meldung zeigt.

    Sonst ist das Ereignis ``done`` und ``blind_findings`` leer. Je Frage
    steht in ``blind_notes`` die Frage, der Text und die Zitate, jedes mit
    ``found``: Ein Zitat gilt als gefunden, wenn es nicht leer ist und
    (Leerraum vereinheitlicht) wörtlich im Anschreiben, im Lebenslauf oder
    in der Stelle steht. Ein Zitat ohne Fundstelle hält den Lauf nicht an.
    Das Anschreiben liest die Op aus ``ausgabe/``.
    """
    data = context.inputs
    questions = read_blind_questions()
    problems = answer_problems(questions, data["blind_answers"])
    if problems:
        return _rejected(problems, data["blind_rejections"])
    texts = _source_texts(
        read_letter_text(context.workdir), data["fassung"], data["stelle"]
    )
    return {
        "event": "done", "blind_findings": [],
        "blind_rejections": data["blind_rejections"],
        "blind_notes": _notes(questions, data["blind_answers"], texts),
    }


def _rejected(problems, rejections):
    """Abgewiesen: beim ersten Mal erneut fragen, danach aufgeben."""
    event = "rejected" if rejections == 0 else "gave_up"
    return {
        "event": event, "blind_findings": problems, "blind_notes": [],
        "blind_rejections": rejections + 1,
    }


def answer_problems(questions, answers):
    """Je Verstoß eine Meldung: unbekannte ``id``, fehlende oder doppelte Frage."""
    known = {question["id"] for question in questions}
    problems = [
        f"blind_answers.{number}.id: unbekannte id"
        for number, answer in enumerate(answers)
        if answer["id"] not in known
    ]
    for question in questions:
        count = sum(answer["id"] == question["id"] for answer in answers)
        if count != 1:
            problems.append(
                f"Frage {question['id']}: {count}-mal beantwortet statt "
                "genau einmal."
            )
    return problems


def _source_texts(letter, fassung, stelle):
    """Die gezeigten Texte, Leerraum vereinheitlicht: Brief, Lebenslauf, Stelle."""
    return [
        normalized(text)
        for text in (letter, resume_text(fassung), *_strings(fassung), stelle)
    ]


def _strings(value):
    """Jeder Wert der Fassung als Text, auch Zahlen, einzeln."""
    if isinstance(value, dict):
        for inner in value.values():
            yield from _strings(inner)
    elif isinstance(value, list):
        for inner in value:
            yield from _strings(inner)
    elif value is not None:
        yield str(value)


def _notes(questions, answers, texts):
    by_id = {answer["id"]: answer for answer in answers}
    return [
        {
            "id": question["id"], "question": question["question"],
            "text": by_id[question["id"]]["text"],
            "quotes": [
                {"quote": quote, "found": _found(quote, texts)}
                for quote in by_id[question["id"]]["quotes"]
            ],
        }
        for question in questions
    ]


def _found(quote, texts):
    """Ein leeres Zitat hat keine Fundstelle."""
    needle = normalized(quote)
    return bool(needle) and any(needle in text for text in texts)
