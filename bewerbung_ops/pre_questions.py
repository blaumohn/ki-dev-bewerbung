"""Vorabfragen an den Menschen vor dem ersten Brief; ohne KI.

Eine frische Sitzung des Auswählers schlägt Fragen mit Antworten aus den
Daten des Menschen vor (``proposal``). ``question_gate`` lässt das je Lauf
einmal zu, ``check_suggestions`` prüft die Fundstellen, ``store_answers``
legt die Antworten des Menschen unter ``antworten/`` ab.
"""

from pathlib import Path

from .confirmation import check_numbers, extend_claims
from .entry_files import read_entries, read_entry_dir, write_entries
from .verweise import aufloesen

# Reihenfolge der Fragen am Halt.
KINDS = ("motivation", "evidence", "objection")
CONFIRMED_ORIGIN = "bestätigte Angabe"
EARLIER_ORIGIN = "frühere Antwort"

_TEXT = {
    "type": "string", "minLength": 1,
    "description": "nicht leerer Text erwartet",
}
ANSWERS_SCHEMA = {
    "type": "array", "description": "Liste erwartet",
    "items": {
        "type": "object", "description": "Objekt erwartet",
        "required": ["kind", "question", "answer", "title"],
        "additionalProperties": False,
        "properties": {
            "kind": {
                "enum": list(KINDS),
                "description": f"eines von {', '.join(KINDS)} erwartet",
            },
            "question": _TEXT,
            "answer": _TEXT,
            "title": {
                "type": ["string", "null"], "minLength": 1,
                "description": "Titel oder null erwartet",
            },
        },
    },
}


def read_answers_dir(folder, label):
    """Die Antworten früherer Bewerbungen, nach Dateinamen sortiert."""
    return read_entry_dir(folder, label, ANSWERS_SCHEMA, "antworten")


def question_gate(context):
    """Vorab fragen (``ask_first``) oder direkt zum Brief.

    ``skip_questions``, wenn der Lauf schon vorab gefragt hat (dann steht
    mindestens die Motivation in ``pre_answers``) oder nur eine frühere
    Bewerbung prüft (``entry`` in ``previous``).
    """
    data = context.inputs
    previous = data["previous"]
    check_only = previous is not None and "entry" in previous
    asked = bool(data["pre_answers"])
    return {"event": "skip_questions" if asked or check_only else "ask_first"}


def check_suggestions(context):
    """Die Fundstelle jedes Vorschlags prüfen.

    ``source`` ist ein Verweis in die Lebenslauf-Daten, eine bestätigte
    Angabe im Wortlaut oder eine frühere Antwort im Wortlaut. Bei der ersten
    Antwort mit ungültiger ``source`` ist das Ereignis ``rejected``, und die
    Rolle antwortet einmal erneut. Danach entfallen nur die Vorschläge ohne
    gültige ``source``; die Frage bleibt (``done``). ``pre_questions`` nennt
    je Vorschlag die Herkunft (``origin``) und den Wert dort (``value``).
    """
    data = context.inputs
    questions, problems = [], []
    for kind in KINDS:
        proposed = data["proposal"].get(kind)
        if proposed is None:
            continue
        suggestions = []
        for suggestion in proposed["suggestions"]:
            found = _locate(suggestion["source"], data)
            if found is None:
                problems.append(_source_message(kind, suggestion))
            else:
                suggestions.append({**suggestion, **found})
        questions.append({
            "kind": kind, "text": proposed["text"],
            "suggestions": suggestions,
        })
    rejections = data["suggestion_rejections"]
    if problems and rejections == 0:
        return {
            "event": "rejected", "pre_questions": [],
            "suggestion_findings": problems, "suggestion_rejections": 1,
        }
    return {
        "event": "done", "pre_questions": questions,
        "suggestion_findings": [], "suggestion_rejections": rejections,
    }


def _locate(source, data):
    """``origin`` und ``value`` zur ``source`` oder ``None``."""
    if source in data["confirmed_claims"]:
        return {"origin": CONFIRMED_ORIGIN, "value": source}
    # Die neueste frühere Bewerbung zuerst.
    for entry in reversed(data["earlier_answers"]):
        if entry["answer"] == source:
            return {"origin": _earlier_origin(entry), "value": source}
    found = aufloesen(data["lebenslauf_daten"], source)
    # Ein leerer Weg wäre die ganze Datei und keine Fundstelle.
    if found is None or not found[1]:
        return None
    return {"origin": source, "value": found[2]}


def _earlier_origin(entry):
    if entry["title"] is None:
        return EARLIER_ORIGIN
    return f"{EARLIER_ORIGIN} ({entry['title']})"


def _source_message(kind, suggestion):
    return (
        f"Frage {kind}: Die source „{suggestion['source']}“ zum Vorschlag "
        f"„{suggestion['text']}“ ist weder ein Verweis in die "
        "Lebenslauf-Daten noch eine bestätigte Angabe oder frühere Antwort "
        "im Wortlaut."
    )


def store_answers(context):
    """Die Antworten des Menschen ablegen und je Frage festhalten.

    Je Frage nennt eine Antwort die Nummer eines Vorschlags oder einen
    eigenen Text; eine nicht genannte Frage gilt als weggelassen
    (``answer`` ``None``). Eine unbekannte, doppelte oder nicht ganzzahlige
    Nummer ist ``unclear``, und nichts wird geschrieben. Sonst gehen die
    Antworten mit Art, Frage und Titel der Bewerbung in ``answers_file`` und
    gelten im Lauf als bestätigte Angaben.
    """
    data = context.inputs
    questions, answers = data["pre_questions"], data["answers"]
    problem = _number_problem(questions, answers)
    if problem:
        return {
            "event": "unclear", "pre_answer_findings": [problem],
            "pre_answers": data["pre_answers"],
            "confirmed_claims": data["confirmed_claims"],
        }
    texts = {
        a["number"]: _answer_text(questions[a["number"] - 1], a)
        for a in answers
    }
    asked = [
        {
            "kind": q["kind"], "question": q["text"],
            "answer": texts.get(number),
        }
        for number, q in enumerate(questions, 1)
    ]
    given = [entry for entry in asked if entry["answer"] is not None]
    _append_answers(Path(data["answers_file"]), given, data["bewerbung"])
    return {
        "event": "done", "pre_answer_findings": [], "pre_answers": asked,
        "confirmed_claims": extend_claims(
            data["confirmed_claims"], [entry["answer"] for entry in given]
        ),
    }


def _number_problem(questions, answers):
    """Meldung zu ungültigen Frage- oder Vorschlagsnummern, sonst ``None``."""
    problem = check_numbers(
        [a["number"] for a in answers], len(questions), "Frage(n)"
    )
    if problem:
        return problem
    for answer in answers:
        if "suggestion" not in answer:
            continue
        count = len(questions[answer["number"] - 1]["suggestions"])
        problem = check_numbers(
            [answer["suggestion"]], count,
            f"Vorschläge zu Frage {answer['number']}",
        )
        if problem:
            return problem
    return None


def _answer_text(question, answer):
    if "text" in answer:
        return answer["text"]
    return question["suggestions"][answer["suggestion"] - 1]["text"]


def _append_answers(path, given, bewerbung):
    if not given:
        return
    title = None if bewerbung is None else bewerbung["titel"]
    existing = read_entries(path, ANSWERS_SCHEMA, "antworten")
    new = [{**entry, "title": title} for entry in given]
    write_entries(path, [*existing, *(e for e in new if e not in existing)])
