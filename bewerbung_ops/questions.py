"""Fragen des Schreibers an den Menschen: Höchstzahl und Ablage; ohne KI.

Der Schreiber stellt statt einer Annahme eine Frage; ``check_questions``
zählt sie je Lauf gegen ``MAX_QUESTIONS``, ``answer_questions`` legt die
Antworten wie bestätigte Angaben ab. Die Ops kennen keinen Zustandsnamen:
Welcher Zustand fragt und wohin es danach geht, steht nur im Ablauf.
"""

from pathlib import Path

from .confirmation import check_numbers, extend_claims
from .confirmed_entries import append_confirmed

MAX_QUESTIONS = 3


def check_questions(context):
    """Die Fragen gegen die Höchstzahl je Lauf zählen.

    Würden ``questions_asked`` und die neuen Fragen zusammen
    ``MAX_QUESTIONS`` überschreiten, ist das Ereignis ``limit_reached``:
    ``question_findings`` nennt die Zahl der noch freien Fragen, und
    ``questions_asked`` bleibt. Sonst ist es ``ask_human`` mit
    ``questions_asked`` um die Zahl der Fragen erhöht.
    """
    data = context.inputs
    asked, count = data["questions_asked"], len(data["questions"])
    if asked + count > MAX_QUESTIONS:
        free = max(MAX_QUESTIONS - asked, 0)
        return {
            "event": "limit_reached", "questions_asked": asked,
            "question_findings": [_limit_message(count, free)],
        }
    return {
        "event": "ask_human", "questions_asked": asked + count,
        "question_findings": [],
    }


def _limit_message(count, free):
    return (
        f"Du hast {count} Frage(n) gestellt, im Lauf sind aber nur noch "
        f"{free} Frage(n) frei. Stelle höchstens so viele und nimm sonst "
        "nichts über die Person an."
    )


def answer_questions(context):
    """Die Antworten des Menschen ablegen und je Frage festhalten.

    Eine Nummer über der Zahl der Fragen, eine doppelte oder eine, die
    kein ``int`` ist (auch ``1.0`` und ``bool``), ergibt ``unclear`` mit
    einer Meldung in ``answer_findings``; es wird nichts geschrieben.
    Sonst gehen die Antworttexte über ``append_confirmed`` in
    ``confirmed_file`` und fort in ``confirmed_claims``. Eine Frage ohne
    Antwort wird nicht abgelegt; ``answered_questions`` hält sie mit
    ``answer`` ``None``. Ist die vorhandene Datei ungültig, bricht die Op
    mit dem ``ValueError`` von ``append_confirmed`` ab.
    """
    data = context.inputs
    questions, answers = data["questions"], data["answers"]
    problem = check_numbers(
        [a["number"] for a in answers], len(questions), "Frage(n)"
    )
    if problem:
        return _unclear(data, problem)
    texts = {a["number"]: a["text"] for a in answers}
    ordered = [texts[number] for number in sorted(texts)]
    append_confirmed(Path(data["confirmed_file"]), ordered)
    asked = [
        {"question": q["text"], "answer": texts.get(number)}
        for number, q in enumerate(questions, 1)
    ]
    return {
        "event": "done", "answer_findings": [],
        "confirmed_claims": extend_claims(data["confirmed_claims"], ordered),
        "answered_questions": [*data["answered_questions"], *asked],
    }


def _unclear(data, message):
    """Ereignis ``unclear``: nichts ändert sich, ``message`` erklärt warum."""
    return {
        "event": "unclear", "answer_findings": [message],
        "confirmed_claims": data["confirmed_claims"],
        "answered_questions": data["answered_questions"],
    }
