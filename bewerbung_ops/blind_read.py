"""Leser ohne Vorwissen: Fragen, Texte und Auswertung der Antworten; ohne KI.

Die Rolle ``blind_reader`` liest Stelle, fertiges Anschreiben und
Lebenslauf und beantwortet die offenen Fragen aus ``blind_questions.yaml``
mit Text und Zitaten. ``evaluate_blind_read`` prüft die Antwort und macht
die Eindrücke für die Freigabe; sie sind keine Befunde, außer der Antwort
auf ``stumbles``: Zitiert sie den Brief, zählt sie als weiterer offener
Einwand (``_stumbles_objections``). Daneben nennt der Leser Einwände (``objections``), je mit ``kind``: ``doubt`` lässt beim
Einladen zögern, ``weight`` nennt einen entbehrlichen Satz, braucht ein
Zitat und kommt höchstens ``MAX_WEIGHT_OBJECTIONS``-mal je Antwort vor.
Ein offener Einwand (``decided`` null) geht, solange ``reader_rounds`` eine
Runde frei lässt, als Befund zum Brief an den Schreiber, auch nach einem
Hinweis und zu geschütztem Text (``confirmed_text``).
"""

import re
from pathlib import Path

import yaml

from .confirmed_text import marked_finding, protected_texts
from .findings import BLIND_READER, STUMBLES, archive, sent
from .quotes import fassung_texts, normalized
from .reader_limits import QUESTION_LIMIT_SCHEMA
from .routing import route
from .store import ANSCHREIBEN_DATEI, AUSGABE_ORDNER
from .validierung import pruefen

QUESTIONS_FILE = Path(__file__).with_name("blind_questions.yaml")

_TEXT = {
    "type": "string", "minLength": 1,
    "description": "nicht leerer Text erwartet",
}

QUESTIONS_SCHEMA = {
    "type": "array", "description": "Liste erwartet", "minItems": 1,
    "allOf": [QUESTION_LIMIT_SCHEMA],
    "items": {
        "type": "object", "description": "Objekt erwartet",
        "required": ["id", "question"], "additionalProperties": False,
        "properties": {"id": _TEXT, "question": _TEXT},
    },
}


WEIGHT = "weight"
MAX_WEIGHT_OBJECTIONS = 3
# Kennzeichen im Befund zu ``weight``; korrektur.txt erklärt es.
_WEIGHT_MARK = "(Gewicht)"
# Ebenso im Befund aus der Antwort auf ``stumbles``.
_STUMBLES_MARK = "(Stolperstellen)"
_WEIGHT_FINDING = re.compile(rf"Einwand \d+ {re.escape(_WEIGHT_MARK)} ")

_IS_WEIGHT = {"required": ["kind"], "properties": {"kind": {"const": WEIGHT}}}

# Die Form (auch die Werte von ``kind``) prüft das ``answer_schema`` der
# Rolle; diese Regeln laufen über abgewiesene Antwort und neue Frage.
WEIGHT_SCHEMA = {
    "type": "array",
    "allOf": [{
        "contains": _IS_WEIGHT, "minContains": 0,
        "maxContains": MAX_WEIGHT_OBJECTIONS,
        "description": f"höchstens {MAX_WEIGHT_OBJECTIONS} mit kind {WEIGHT}",
    }],
    "items": {
        "if": _IS_WEIGHT,
        "then": {"properties": {"quote": {
            "pattern": r"\S",
            "description": f"bei kind {WEIGHT} ein Zitat erwartet",
        }}},
    },
}


def read_blind_questions(path=QUESTIONS_FILE):
    """Die Fragen aus ``path`` lesen und prüfen.

    Jede Frage hat ``id`` und ``question``; die ``id`` kommt nur einmal
    vor, und es sind höchstens ``MAX_READER_QUESTIONS``. Ein Fehler ist
    ein ``ValueError`` mit Dateiname und Feldpfad, nie mit einem Wert.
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

    Auch eine unbekannte ``id`` in ``decided`` eines Einwands, ein
    ``weight``-Einwand ohne Zitat und mehr als ``MAX_WEIGHT_OBJECTIONS``
    davon weisen die Antwort ab. Offene Einwände stehen in ``blind_objections``,
    Einwände mit ``decided`` in ``decided_objections``. Ist
    ``reader_rounds_used`` kleiner als ``reader_rounds``, gehen sie als
    ``brief_befunde`` (auch ``reader_findings``) in die Korrektur: Das
    Ereignis ist ``ueberarbeiten`` (immer der Schreiber), und beide Zähler
    wachsen; die Befunde kommen an ``sent_to_correction``. Die Antwort auf
    ``stumbles`` geht mit, auch allein, wenn mindestens eines ihrer Zitate
    im Anschreiben steht: als letzter Einwand mit allen Zitaten von dort.
    Dann fehlt sie in ``blind_notes`` und ist kein offener Fund. Eindrücke und
    Einwände mit ``decided`` der vorigen Runde, die diese ersetzt, und die
    offenen Einwände, die an keine Korrektur gehen, legt
    ``earlier_findings`` ab.

    Trifft ein Zitat eines Einwands einen geschützten Text
    (``confirmed_text.protected_texts``) oder folgt die Lesung einem Hinweis
    (``after_letter_hint``), sagt ein Vermerk am Befund, was die Korrektur
    darf (``confirmed_text.marked_finding``).
    """
    data = context.inputs
    questions = read_blind_questions()
    problems = [
        *answer_problems(questions, data["blind_answers"]),
        *_decided_problems(data["objections"], data["decided_points"]),
        *_weight_problems(data["objections"]),
    ]
    if problems:
        return _rejected(problems, data)
    letter = normalized(read_letter_text(context.workdir))
    texts = [
        letter, *fassung_texts(data["fassung"]), normalized(data["stelle"]),
    ]
    notes = _notes(questions, data["blind_answers"], texts)
    routed = _route_objections(data, notes, letter)
    return {
        **routed, "blind_findings": [],
        "blind_rejections": data["blind_rejections"],
        "earlier_findings": _archived(data, _unsent(routed)),
    }


def _rejected(problems, data):
    """Abgewiesen: beim ersten Mal erneut fragen, danach aufgeben."""
    rejections = data["blind_rejections"]
    event = "rejected" if rejections == 0 else "gave_up"
    return {
        "event": event, "blind_findings": problems, "blind_notes": [],
        "blind_rejections": rejections + 1, "blind_objections": [],
        "decided_objections": [], "brief_befunde": [],
        "reader_findings": [], "runde": data["runde"],
        "reader_rounds_used": data["reader_rounds_used"],
        "sent_to_correction": data["sent_to_correction"],
        "earlier_findings": _archived(data),
    }


def _unsent(routed):
    """Offene Einwände, die diese Runde an keine Korrektur gab."""
    return [] if routed["reader_findings"] else routed["blind_objections"]


def _archived(data, unsent=()):
    """Die Funde der vorigen Runde, die diese Antwort überschreibt.

    Dazu die offenen Einwände dieser Runde, die an keine Korrektur gehen:
    Eine spätere Antwort überschreibt ``blind_objections``.
    """
    return archive(
        data["earlier_findings"], [], data["blind_notes"],
        data["decided_objections"], unsent,
    )


def _decided_problems(objections, decided_points):
    """Je unbekannter ``id`` in ``decided`` eine Meldung mit Feldpfad."""
    known = {point["id"] for point in decided_points}
    return [
        f"objections.{number}.decided: unbekannte id"
        for number, objection in enumerate(objections)
        if objection["decided"] is not None
        and objection["decided"] not in known
    ]


def _weight_problems(objections):
    """Die Verstöße gegen ``WEIGHT_SCHEMA`` als höchstens eine Meldung."""
    try:
        pruefen(WEIGHT_SCHEMA, objections, "objections")
    except ValueError as error:
        return [str(error)]
    return []


def _route_objections(data, notes, letter):
    """Ereignis, Befunde, Zähler und Eindrücke zu den offenen Einwänden."""
    offen = [
        _objection(o) for o in data["objections"] if o["decided"] is None
    ]
    entschieden = [
        {**_objection(o), "decided": o["decided"]}
        for o in data["objections"] if o["decided"] is not None
    ]
    used = data["reader_rounds_used"]
    result = {
        "event": "done", "blind_objections": offen,
        "decided_objections": entschieden, "brief_befunde": [],
        "reader_findings": [], "runde": data["runde"],
        "reader_rounds_used": used,
        "sent_to_correction": data["sent_to_correction"],
        "blind_notes": notes,
    }
    stumbles = _stumbles_objections(notes, letter)
    gesendet = [*offen, *stumbles]
    if not gesendet or used >= data["reader_rounds"]:
        return result
    texts = protected_texts(data)
    findings = [
        marked_finding(
            _objection_finding(n, o), o["quotes"], texts,
            data["after_letter_hint"],
        )
        for n, o in enumerate(gesendet, 1)
    ]
    routing = route(
        [{"ziel": "brief", "befund": f} for f in findings],
        data["bogen"], data["runde"], data["korrekturrunden"],
        from_reader=True,
    )
    return {
        **result, "event": routing["event"], "brief_befunde": findings,
        "reader_findings": findings, "runde": routing["runde"],
        "reader_rounds_used": used + 1,
        "sent_to_correction": sent(
            data["sent_to_correction"], BLIND_READER, findings
        ),
        "blind_objections": gesendet,
        "blind_notes": [
            n for n in notes if not (stumbles and n["id"] == STUMBLES)
        ],
    }


def _objection(objection):
    quote = objection["quote"]
    return {
        "text": objection["text"], "quotes": [quote] if quote.strip() else [],
        "kind": objection["kind"],
    }


def _stumbles_objections(notes, letter):
    """Die Antwort auf ``stumbles`` als Einwand, wenn sie den Brief zitiert.

    Ohne Zitat aus ``letter`` leer. Zitate nur aus Lebenslauf oder Stelle
    lässt der Einwand weg: Die Korrektur ändert nur den Brief.
    """
    return [
        {"text": note["text"], "quotes": quotes, "kind": STUMBLES}
        for note in notes if note["id"] == STUMBLES
        if (quotes := [
            q["quote"] for q in note["quotes"] if _found(q["quote"], [letter])
        ])
    ]


def _objection_finding(number, objection):
    """Befund zum Brief mit Nummer für ``kept`` und jedem Zitat."""
    marks = {WEIGHT: f" {_WEIGHT_MARK}", STUMBLES: f" {_STUMBLES_MARK}"}
    mark = marks.get(objection["kind"], "")
    text = normalized(objection["text"])
    quotes = [f" Zitat: „{normalized(q)}“" for q in objection["quotes"]]
    return f"Einwand {number}{mark} eines HR-Lesers: {text}{''.join(quotes)}"


def is_weight_finding(finding):
    """Ist ``finding`` der Befund zu einem ``weight``-Einwand?"""
    return _WEIGHT_FINDING.match(finding) is not None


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
