"""Abstimmung eigener Antworten auf die Vorabfragen; ohne KI.

Eine frische Sitzung des Auswählers beurteilt jeden eigenen Text und legt
eine Fassung vor (``wordings``). ``check_wordings`` prüft, dass sie genau
diese Antworten trifft, ``store_wordings`` nimmt die Entscheidung des
Menschen an und legt ab. Es gibt nur eine Runde.
"""

from .confirmation import check_numbers
from .pre_questions import store_drafts


def check_wordings(context):
    """Jeder eigene Text braucht genau eine Beurteilung.

    Passt die erste Antwort der Rolle nicht, ist das Ereignis ``rejected``,
    und sie antwortet einmal erneut; passt auch die zweite nicht, bricht der
    Lauf mit ``ValueError`` ab. Sonst steht in ``pre_wordings`` je eigenem
    Text eine Beurteilung, nach Nummer sortiert (``done``).
    """
    data = context.inputs
    wordings, rejections = data["wordings"], data["wording_rejections"]
    problem = _coverage_problem(
        [w["number"] for w in wordings], data["pre_drafts"]
    )
    if problem and rejections == 0:
        return {
            "event": "rejected", "pre_wordings": [],
            "wording_findings": [problem], "wording_rejections": 1,
        }
    if problem:
        raise ValueError(f"Abstimmung zweimal unbrauchbar: {problem}")
    return {
        "event": "done",
        "pre_wordings": sorted(wordings, key=lambda w: w["number"]),
        "wording_findings": [], "wording_rejections": rejections,
    }


def store_wordings(context):
    """Die Entscheidung des Menschen je Fassung annehmen und ablegen.

    ``confirm`` übernimmt die vorgelegte Fassung, ``text`` ersetzt sie ohne
    weiteres Urteil, ``omit`` lässt die Frage weg. Fehlt eine Nummer oder ist
    eine unbekannt, doppelt oder nicht ganzzahlig, ist das Ereignis
    ``unclear``, und nichts wird geschrieben.
    """
    data = context.inputs
    answers = data["answers"]
    problem = _coverage_problem(
        [a["number"] for a in answers], data["pre_drafts"]
    )
    if problem:
        return {
            "event": "unclear", "pre_answer_findings": [problem],
            "pre_answers": data["pre_answers"],
            "confirmed_claims": data["confirmed_claims"],
        }
    drafts = _decided(data["pre_drafts"], data["pre_wordings"], answers)
    return {
        "event": "done", "pre_answer_findings": [],
        **store_drafts(data, drafts),
    }


def _coverage_problem(numbers, drafts):
    """Meldung, wenn ``numbers`` nicht genau die eigenen Texte trifft."""
    problem = check_numbers(numbers, len(drafts), "Frage(n)")
    if problem:
        return problem
    own = {n for n, draft in enumerate(drafts, 1) if draft["own"]}
    unknown, missing = set(numbers) - own, own - set(numbers)
    problems = []
    if unknown:
        problems.append(f"Zu {_named(unknown)} gibt es keine Abstimmung.")
    if missing:
        problems.append(f"Zu {_named(missing)} fehlt die Antwort.")
    return " ".join(problems) or None


def _named(numbers):
    return ", ".join(f"Frage {n}" for n in sorted(numbers))


def _decided(drafts, wordings, answers):
    """Die Entwürfe mit Fassung; weggelassene ohne Antwort."""
    proposed = {w["number"]: w["wording"] for w in wordings}
    decided = list(drafts)
    for answer in answers:
        number = answer["number"]
        draft = decided[number - 1]
        if "omit" in answer:
            change = {"answer": None}
        else:
            change = {"wording": answer.get("text", proposed.get(number))}
        decided[number - 1] = {**draft, **change}
    return decided
