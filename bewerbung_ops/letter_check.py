"""Fragenliste zu Brief und Lebenslauf: Leser und Auswertung; ohne KI.

Die Liste ``letter_questions.yaml`` stellt höchstens vier Fragen aus dem
Blickwinkel Logik und gesunder Menschenverstand zu Anschreiben und gebauter
Fassung des Lebenslaufs zusammen. Eine Rolle beantwortet sie mit ``yes``
oder ``no``; ``evaluate_letter_check`` macht aus den Alarmen Befunde. Ein
Alarm führt höchstens einmal zur Korrektur, danach stehen die Alarme in
``letter_alarms`` (und als Texte in ``letter_notes``); die Freigabe zeigt sie
als offene Funde.
"""

from pathlib import Path

import yaml

from .confirmed_text import (
    confirmed_texts,
    hits_confirmed,
    protected_item,
    with_protected,
)
from .findings import LETTER_CHECKER, archive, sent
from .quotes import fassung_texts, normalized
from .reader_limits import QUESTION_LIMIT_SCHEMA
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
    "allOf": [QUESTION_LIMIT_SCHEMA],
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
    ``no``) und ``finding``; die ``id`` kommt nur einmal vor, und es sind
    höchstens ``MAX_READER_QUESTIONS``. Ein Fehler ist ein ``ValueError``
    mit Dateiname und Feldpfad, nie mit einem Wert.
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
    keine alten Eindrücke und Meldungen. Ebenso beginnen die Runden und
    Einwände des HR-Lesers, die Liste der an eine Korrektur gegebenen
    Befunde (``sent_to_correction``), die früheren Funde
    (``earlier_findings``) und die Funde zu bestätigtem Text
    (``protected_findings``) neu; ``after_letter_hint`` ist falsch, bis
    ``remember_letter_hint`` es setzt."""
    return {
        "letter_check_rounds": 0, "letter_notes": [], "letter_alarms": [],
        "blind_notes": [], "blind_findings": [], "blind_rejections": 0,
        "reader_rounds_used": 0, "reader_findings": [],
        "blind_objections": [], "decided_objections": [],
        "kept_objections": [], "sent_to_correction": [],
        "earlier_findings": [], "protected_findings": [],
        "after_letter_hint": False,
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
    (Leerraum vereinheitlicht) wörtlich in einem Platz des Briefs oder in
    einem Text der gebauten Fassung steht; ein Zitat über zwei Plätze
    hinweg zählt als ``no``. Bei ``alarm_on`` ``no`` hebt ein ``yes`` den
    Alarm nur mit einem Zitat aus einem Platz auf: Die Frage gilt dem
    Brief. Der Befund zeigt das Zitat mit vereinheitlichtem Leerraum und
    nennt, ob es im Brief oder im Lebenslauf steht.

    Die Form der Antworten (``id``, ``answer``, ``quote``) prüft das
    ``answer_schema`` der Rolle, nicht diese Op. Eine fehlende Antwort
    zählt als ``no``, bei doppelter ``id`` gilt die erste, unbekannte
    ``id`` werden übergangen.

    Beim ersten Alarm (``letter_check_rounds`` 0) werden die Befunde zum
    Brief über ``route`` geleitet und ``letter_check_rounds`` wird 1.
    Danach (und ohne Alarm) ist das Ereignis ``ok``; die Alarme stehen
    dann in ``letter_notes`` (Texte) und ``letter_alarms`` (Text und
    wörtliches Zitat), ``brief_befunde`` bleibt leer. Die an die Korrektur
    gegebenen Befunde kommen an ``sent_to_correction``. Die Alarme der
    vorigen Runde, die diese ersetzt, legt ``earlier_findings`` ab.

    Ein Alarm, dessen Zitat einen bestätigten Text aus ``pre_answers``
    trifft, geht nie in die Korrektur: Er kommt mit dem Vermerk „vom
    Bewerber bestätigt“ an ``protected_findings``. Nach einem Hinweis
    (``after_letter_hint``) geht kein Alarm in die Korrektur.
    """
    data = context.inputs
    alarms, protected = _split_confirmed(
        alarm_notes(
            read_letter_questions(), data["letter_answers"], data["plaetze"],
            data["fassung"],
        ),
        confirmed_texts(data["pre_answers"]),
    )
    findings = [alarm["text"] for alarm in alarms]
    rounds = data["letter_check_rounds"]
    earlier = archive(
        data["earlier_findings"], data["letter_alarms"], [], []
    )
    protected_findings = with_protected(
        data["protected_findings"], protected
    )
    if findings and rounds == 0 and not data["after_letter_hint"]:
        routing = route(
            [{"ziel": "brief", "befund": f} for f in findings],
            data["bogen"], data["runde"], data["korrekturrunden"],
        )
        sent_findings = sent(
            data["sent_to_correction"], LETTER_CHECKER,
            routing["brief_befunde"],
        )
        return {
            **routing, "letter_check_rounds": 1, "letter_notes": [],
            "letter_alarms": [], "sent_to_correction": sent_findings,
            "earlier_findings": earlier,
            "protected_findings": protected_findings,
        }
    routing = route([], data["bogen"], data["runde"], data["korrekturrunden"])
    return {
        **routing, "letter_check_rounds": rounds, "letter_notes": findings,
        "letter_alarms": alarms,
        "sent_to_correction": data["sent_to_correction"],
        "earlier_findings": earlier,
        "protected_findings": protected_findings,
    }


def _split_confirmed(alarms, texts):
    """``(übrige, geschützte)``: Alarme mit Zitat aus bestätigtem Text abtrennen."""
    rest, protected = [], []
    for alarm in alarms:
        if hits_confirmed(alarm["quote"], texts):
            protected.append(
                protected_item(LETTER_CHECKER, alarm["text"], alarm["quote"])
            )
        else:
            rest.append(alarm)
    return rest, protected


def alarm_findings(questions, answers, plaetze, fassung):
    """Je Alarm ein Befund: ``finding`` der Frage, bei ``yes`` mit Zitat."""
    return [
        alarm["text"]
        for alarm in alarm_notes(questions, answers, plaetze, fassung)
    ]


def alarm_notes(questions, answers, plaetze, fassung):
    """Je Alarm ``text`` (der Befund) und ``quote`` (das Zitat der Antwort).

    Das Zitat steht wörtlich da, wie die Rolle es genannt hat; ohne Zitat
    ist es leer.
    """
    place_texts = [normalized(text) for text in plaetze.values()]
    resume_texts = fassung_texts(fassung)
    given = {}
    for answer in answers:
        given.setdefault(answer["id"], answer)
    findings = []
    for question in questions:
        answer = given.get(question["id"])
        source = _quote_source(answer, place_texts, resume_texts)
        effective = _effective_answer(question, source)
        if effective == question["alarm_on"]:
            findings.append({
                "text": _finding(question, answer, source),
                "quote": _alarm_quote(question, answer),
            })
    return findings


def _alarm_quote(question, answer):
    """Das wörtliche Zitat eines ``yes``-Alarms, sonst leer."""
    return answer["quote"] if question["alarm_on"] == "yes" else ""


def _quote_source(answer, place_texts, resume_texts):
    """Wo das Zitat eines ``yes`` steht: ``brief``, ``lebenslauf`` oder ``None``.

    Ein Zitat in einem Platz und zugleich in der Fassung gilt als Brief:
    Die Korrektur ersetzt nur Text in den Plätzen.
    """
    if answer is None or answer["answer"] != "yes":
        return None
    quote = normalized(answer["quote"])
    if not quote:
        return None
    if any(quote in text for text in place_texts):
        return "brief"
    if any(quote in text for text in resume_texts):
        return "lebenslauf"
    return None


def _effective_answer(question, source):
    """``yes`` nur mit Fundstelle; bei ``alarm_on`` ``no`` nur im Brief."""
    if source == "brief":
        return "yes"
    if source == "lebenslauf" and question["alarm_on"] == "yes":
        return "yes"
    return "no"


def _finding(question, answer, source):
    """Befund einer Frage; bei einem ``yes``-Alarm mit Zitat und Quelle."""
    if question["alarm_on"] == "no":
        return question["finding"]
    quote = normalized(answer["quote"])
    if source == "brief":
        return f"{question['finding']} Fundstelle im Brief: „{quote}“"
    return (
        f"{question['finding']} Fundstelle im Lebenslauf: „{quote}“ "
        "(ändere den Brief, nicht den Lebenslauf)"
    )
