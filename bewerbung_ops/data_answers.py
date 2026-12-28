"""Antwort des Menschen auf die Vorschläge zu einer Angabe; ohne KI.

Zu jedem Vorschlag aus ``data_proposals`` wählt der Mensch einen Kandidaten,
eigenen Text, Weglassen oder Behalten. Ein zugestimmter Wert gilt sofort als
bestätigt und liegt in ``confirmed_file``; der alte steht danach in
``replaced_claims``. Behalten ist keine Zustimmung und ändert nichts.
"""

from pathlib import Path

from .confirmation import check_numbers, extend_claims
from .confirmed_entries import DETAIL_FIELDS, append_confirmed_entries
from .pre_questions import needs_tuning, store_drafts
from .quotes import normalized
from .wordings import coverage_problem


def store_data_answers(context):
    """Die Wahl je Vorschlag annehmen, ablegen und die alte Angabe ablösen.

    Fehlt eine Nummer oder ist eine (auch die des Kandidaten) unbekannt,
    doppelt oder nicht ganzzahlig, ist das Ereignis ``unclear``, und nichts
    wird geschrieben. Bleibt eine Antwort abzustimmen, geht es an die
    Fassungen (``done``). Sonst legt ``store_drafts`` die Antworten ab, und
    die Auswahl läuft vor dem Brief erneut (``reselect``).
    """
    data = context.inputs
    unchanged = {
        name: data[name] for name in (
            "pre_drafts", "confirmed_claims", "confirmed_details",
            "replaced_claims", "pre_answers", "hint_after_answers",
        )
    }
    problem = _answer_problem(
        data["answers"], data["data_proposals"], data["pre_drafts"],
    )
    if problem:
        return {
            **unchanged, "event": "unclear", "pre_answer_findings": [problem],
        }
    changes = _changes(data["data_proposals"], data["answers"])
    entries = [c["entry"] for c in changes if c["entry"] is not None]
    drafts = _changed_drafts(data["pre_drafts"], changes)
    claims = _current_claims(data["confirmed_claims"], changes, entries)
    result = {
        **unchanged, "pre_answer_findings": [], "pre_drafts": drafts,
        "confirmed_claims": claims,
        "confirmed_details": _current_details(
            data["confirmed_details"], entries,
        ),
        "replaced_claims": [
            *data["replaced_claims"], *(c["replaced"] for c in changes),
        ],
    }
    append_confirmed_entries(Path(data["confirmed_file"]), entries)
    if any(needs_tuning(draft) for draft in drafts):
        return {**result, "event": "done"}
    stored = store_drafts({**data, "confirmed_claims": claims}, drafts)
    return {**result, **stored, "event": "reselect"}


def _answer_problem(answers, proposals, drafts):
    """Meldung zu ungültigen Frage- oder Kandidatennummern, sonst ``None``."""
    by_number = {proposal["number"]: proposal for proposal in proposals}
    problem = coverage_problem(
        [answer["number"] for answer in answers], len(drafts), set(by_number),
        "keinen Vorschlag zur Angabe",
    )
    if problem:
        return problem
    problems = (
        check_numbers(
            [answer["candidate"]],
            len(by_number[answer["number"]]["candidates"]),
            f"Kandidaten zu Frage {answer['number']}",
        )
        for answer in answers if "candidate" in answer
    )
    return next(filter(None, problems), None)


def _changes(proposals, answers):
    """Je zugestimmter Änderung ihr Eintrag für ``confirmed/`` und die Ablösung.

    Behaltenes fehlt. Entfällt die Angabe ganz, ist ``entry`` ``None``.
    """
    given = {answer["number"]: answer for answer in answers}
    changes = []
    for proposal in proposals:
        answer = given[proposal["number"]]
        if "keep" in answer:
            continue
        entry = _agreed_entry(proposal, answer)
        changes.append({"entry": entry, "replaced": {
            "number": proposal["number"], "place": proposal["place"],
            "before": proposal["before"],
            "after": None if entry is None else entry["text"],
        }})
    return changes


def _agreed_entry(proposal, answer):
    """Der zugestimmte Wert; nur ein Kandidat hat eine Quelle."""
    if "candidate" in answer:
        chosen = proposal["candidates"][answer["candidate"] - 1]
        return {"text": chosen["text"], **chosen["evidence"]}
    text = answer["text"] if "text" in answer else proposal["rest"]
    return {"text": text} if text else None


def _changed_drafts(drafts, changes):
    """Je abgelöster Angabe der Entwurf mit dem neuen Wert.

    Der Einwand bleibt daran für die Einwandprüfung; entfällt die Angabe
    ohne Ersatz, entfällt er mit der Antwort.
    """
    changed = list(drafts)
    for change in changes:
        position = change["replaced"]["number"] - 1
        draft = {**changed[position], "answer": change["replaced"]["after"]}
        if draft["answer"] is None:
            del draft["concern"], draft["suggestion"]
        changed[position] = draft
    return changed


def _current_claims(claims, changes, entries):
    """Die bestätigten Angaben ohne die alten Werte, dahinter die neuen."""
    old = {
        normalized(change["replaced"]["before"]) for change in changes
        if isinstance(change["replaced"]["before"], str)
    }
    kept = [claim for claim in claims if normalized(claim) not in old]
    return extend_claims(kept, [entry["text"] for entry in entries])


def _current_details(details, entries):
    """Die Zusatzfelder mit denen der neuen Werte.

    Ohne ``status`` gehört ein Text zum Lauf statt zum Bestand der Ablage;
    so steht der zugestimmte Wert in jeder Übergabe im Wortlaut. Die Angaben
    eines schon bekannten Texts gelten weiter, wenn der neue Eintrag keine
    Quelle nennt; gemischt werden zwei Belege nie.
    """
    current = dict(details)
    for entry in entries:
        earlier = current.pop(entry["text"], {})
        known = entry if "quelle" in entry else earlier
        fields = {f: known[f] for f in DETAIL_FIELDS if f in known}
        if fields:
            current[entry["text"]] = fields
    return current
