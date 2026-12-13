"""Fragenliste zum Brief: Leser und Auswertung der Antworten; ohne KI.

Die Liste ``letter_questions.yaml`` stellt Einzelfragen zum Brief. Eine
Rolle beantwortet sie mit ``yes`` oder ``no``; ``evaluate_letter_check``
macht aus den Alarmen Befunde. Ein Alarm führt höchstens einmal zur
Korrektur, danach stehen die Alarme nur als Hinweise in ``letter_notes``.
"""

from pathlib import Path

import yaml

from .quotes import normalized
from .routing import route
from .validierung import pruefen

QUESTIONS_FILE = Path(__file__).with_name("letter_questions.yaml")

_ANSWER = {
    "type": "string", "enum": ["yes", "no"],
    "description": "yes oder no erwartet",
}
_TEXT = {
    "type": "string", "minLength": 1,
    "description": "nicht leerer Text erwartet",
}

QUESTIONS_SCHEMA = {
    "type": "array", "description": "Liste erwartet", "minItems": 1,
    "items": {
        "type": "object", "description": "Objekt erwartet",
        "required": ["id", "question", "alarm_on", "finding"],
        "additionalProperties": False,
        "properties": {
            "id": _TEXT, "question": _TEXT, "alarm_on": _ANSWER,
            "finding": _TEXT,
        },
    },
}


def read_letter_questions(path=QUESTIONS_FILE):
    """Die Fragenliste aus ``path`` lesen und prüfen.

    Jede Frage hat ``id``, ``question``, ``alarm_on`` (``yes`` oder
    ``no``) und ``finding``; die ``id`` kommt nur einmal vor. Ein Fehler
    ist ein ``ValueError`` mit Dateiname und Feldpfad, nie mit einem Wert.
    """
    try:
        data = yaml.safe_load(path.read_text(encoding="utf-8"))
    except OSError as error:
        raise ValueError(f"{path.name} nicht lesbar: {error.strerror}") from error
    except (UnicodeDecodeError, yaml.YAMLError):
        raise ValueError(f"{path.name} ist kein gültiges YAML") from None
    try:
        pruefen(QUESTIONS_SCHEMA, data, "letter_questions")
        _check_unique_ids(data)
    except ValueError as error:
        raise ValueError(f"{path.name}: {error}") from error
    return data


def _check_unique_ids(questions):
    """Jede ``id`` nur einmal; die Meldung nennt den Feldpfad der zweiten."""
    seen = set()
    for number, question in enumerate(questions):
        if question["id"] in seen:
            raise ValueError(
                f"letter_questions.{number}.id: doppelte id"
            )
        seen.add(question["id"])


def letter_check_reset():
    """Zähler und Hinweise der Fragenliste und die Eindrücke des Lesers ohne
    Vorwissen für eine neue Auswahl oder einen neuen Hinweis: wieder eine
    Korrektur und eine Neufrage des Lesers möglich, keine alten Hinweise,
    keine alten Eindrücke und Meldungen."""
    return {
        "letter_check_rounds": 0, "letter_notes": [], "blind_notes": [],
        "blind_findings": [], "blind_rejections": 0,
    }


def letter_gate(context):
    """Die Fragenliste gibt es nur mit Anschreiben.

    Mit Bogen ist das Ereignis ``with_letter``, ohne (``bogen`` ``None``)
    ``no_letter``: Der Lauf geht dann direkt zur Freigabe.
    """
    if context.inputs["bogen"] is None:
        return {"event": "no_letter"}
    return {"event": "with_letter"}


def evaluate_letter_check(context):
    """Die Antworten zur Fragenliste auswerten und die Alarme leiten.

    Eine Frage gilt als Alarm, wenn ihre wirksame Antwort ``alarm_on``
    ist. Ein ``yes`` ist nur wirksam, wenn das Zitat nicht leer ist und
    (Leerraum vereinheitlicht) wörtlich in einem Platz steht; ein Zitat
    über zwei Plätze hinweg zählt als ``no``. Der Befund zeigt das Zitat
    mit vereinheitlichtem Leerraum.

    Die Form der Antworten (``id``, ``answer``, ``quote``) prüft das
    ``answer_schema`` der Rolle, nicht diese Op. Eine fehlende Antwort
    zählt als ``no``, bei doppelter ``id`` gilt die erste, unbekannte
    ``id`` werden übergangen.

    Beim ersten Alarm (``letter_check_rounds`` 0) werden die Befunde zum
    Brief über ``route`` geleitet und ``letter_check_rounds`` wird 1.
    Danach (und ohne Alarm) ist das Ereignis ``ok``; die Alarme stehen
    dann in ``letter_notes``, ``brief_befunde`` bleibt leer.
    """
    data = context.inputs
    findings = alarm_findings(
        read_letter_questions(), data["letter_answers"], data["plaetze"]
    )
    rounds = data["letter_check_rounds"]
    if findings and rounds == 0:
        routing = route(
            [{"ziel": "brief", "befund": f} for f in findings],
            data["bogen"], data["runde"], data["korrekturrunden"],
        )
        return {**routing, "letter_check_rounds": 1, "letter_notes": []}
    routing = route([], data["bogen"], data["runde"], data["korrekturrunden"])
    return {**routing, "letter_check_rounds": rounds, "letter_notes": findings}


def alarm_findings(questions, answers, plaetze):
    """Je Alarm ein Befund: ``finding`` der Frage, bei ``yes`` mit Zitat."""
    texts = [normalized(text) for text in plaetze.values()]
    given = {}
    for answer in answers:
        given.setdefault(answer["id"], answer)
    findings = []
    for question in questions:
        answer = given.get(question["id"])
        effective = _effective_answer(answer, texts)
        if effective == question["alarm_on"]:
            findings.append(_finding(question, answer, effective))
    return findings


def _effective_answer(answer, texts):
    """``yes`` nur mit nicht leerem Zitat, das wörtlich im Brief steht."""
    if answer is None or answer["answer"] != "yes":
        return "no"
    quote = normalized(answer["quote"])
    if quote and any(quote in text for text in texts):
        return "yes"
    return "no"


def _finding(question, answer, effective):
    if effective == "no":
        return question["finding"]
    return f"{question['finding']} Fundstelle: „{normalized(answer['quote'])}“"
