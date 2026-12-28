"""Vorabfragen an den Menschen vor dem ersten Brief; ohne KI.

Eine frische Sitzung des Auswählers schlägt Fragen mit Antworten aus den
Daten des Menschen vor (``proposal``). ``question_gate`` lässt das je Lauf
einmal zu, ``check_suggestions`` prüft die Fundstellen, ``store_answers``
nimmt die Antworten des Menschen an. Ein Vorschlag mit Einwand geht zuerst an
die Einordnung (``data_concerns``), eigener Text gleich in die Abstimmung
(``wordings``); ``store_drafts`` legt unter ``antworten/`` ab.
"""

from pathlib import Path

from .confirmation import check_numbers, extend_claims
from .entry_files import read_entries, read_entry_dir, write_entries
from .project_files import PROJECT_PREFIX, locate
from .quotes import normalized
from .run_claims import read_open_claims
from .verweise import aufloesen

# Reihenfolge der Fragen am Halt.
KINDS = ("motivation", "evidence", "objection")
CONFIRMED_ORIGIN = "bestätigte Angabe"
EARLIER_ORIGIN = "frühere Antwort"
OPEN_ORIGIN = "offene Aussage"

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
            # Die bestätigte Fassung zu eigenem Text; zu einem Einwand
            # steht sie in ``answer``.
            "wording": _TEXT,
            "title": {
                "type": ["string", "null"], "minLength": 1,
                "description": "Titel oder null erwartet",
            },
        },
    },
}

# Die Antworten im Lauf (``pre_answers``), wie ``store_drafts`` sie festhält.
# Ältere Bewerbungen kennen ``confirmed`` nicht; ``load_previous`` ergänzt es.
PRE_ANSWERS_SCHEMA = {
    "type": "array", "description": "Liste erwartet",
    "items": {
        "type": "object", "description": "Objekt erwartet",
        "required": ["kind", "question", "answer"],
        "additionalProperties": False,
        "properties": {
            "kind": ANSWERS_SCHEMA["items"]["properties"]["kind"],
            "question": _TEXT,
            "answer": {
                "type": ["string", "null"], "minLength": 1,
                "description": "nicht leerer Text oder null erwartet",
            },
            "confirmed": {
                "type": "boolean", "description": "true oder false erwartet",
            },
            # Frühere bestätigte Wortlaute, ältester zuerst, nie der geltende
            # (``reworded_answers``); keine Rolle übernimmt sie.
            "former_wordings": {
                "type": "array", "minItems": 1, "items": _TEXT,
                "description": "nicht leere Liste erwartet",
            },
        },
        # Weggelassenes hat keinen bestätigten Wortlaut.
        "if": {
            "required": ["confirmed"],
            "properties": {"confirmed": {"const": True}},
        },
        "then": {"properties": {"answer": _TEXT}},
    },
}


def read_answers_dir(folder, label):
    """Die Antworten früherer Bewerbungen, nach Dateinamen sortiert."""
    return read_entry_dir(folder, label, ANSWERS_SCHEMA, "antworten")


def question_gate(context):
    """Vorab fragen (``ask_first``) oder direkt zum Brief.

    ``skip_questions``, wenn der Lauf schon vorab gefragt oder die Antworten
    einer früheren Bewerbung übernommen hat (dann steht mindestens die
    Motivation in ``pre_answers``) oder nur eine frühere Bewerbung prüft
    (``entry`` in ``previous``).
    """
    data = context.inputs
    previous = data["previous"]
    check_only = previous is not None and "entry" in previous
    asked = bool(data["pre_answers"])
    return {"event": "skip_questions" if asked or check_only else "ask_first"}


def check_suggestions(context):
    """Die Fundstelle jedes Vorschlags prüfen.

    ``source`` ist ein Verweis in die Lebenslauf-Daten oder auf eine
    Textstelle einer Projektdatei, eine bestätigte Angabe im Wortlaut,
    eine frühere Antwort oder deren Fassung im Wortlaut oder eine offene
    Aussage im Wortlaut. Die offenen stehen im Arbeitsordner, ein Lauf von
    vor der Ablage hat keine. Bei der ersten
    Antwort mit ungültiger ``source`` ist das Ereignis ``rejected``, und die
    Rolle antwortet einmal erneut. Danach entfallen nur die Vorschläge ohne
    gültige ``source``; die Frage bleibt (``done``). ``pre_questions`` nennt
    je Vorschlag die Herkunft (``origin``) und den Wert dort (``value``).
    """
    data = context.inputs
    open_texts = {
        normalized(claim["text"]): claim["text"]
        for claim in read_open_claims(context.workdir)
    }
    questions, problems = [], []
    for kind in KINDS:
        proposed = data["proposal"].get(kind)
        if proposed is None:
            continue
        suggestions = []
        for suggestion in proposed["suggestions"]:
            found = locate_source(suggestion["source"], data, open_texts)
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


def locate_source(source, data, open_texts):
    """``origin`` und ``value`` zur ``source`` oder ``None``.

    ``open_texts`` nennt die offenen Aussagen je normalisiertem Text.
    """
    if source in data["confirmed_claims"]:
        return {"origin": CONFIRMED_ORIGIN, "value": source}
    # Die neueste frühere Bewerbung zuerst.
    for entry in reversed(data["earlier_answers"]):
        if source in (entry["answer"], entry.get("wording")):
            return {"origin": _earlier_origin(entry), "value": source}
    if normalized(source) in open_texts:
        return {"origin": OPEN_ORIGIN, "value": open_texts[normalized(source)]}
    if source.startswith(PROJECT_PREFIX):
        passage = locate(data["projects"], source)
        if passage is None:
            return None
        return {"origin": passage["origin"], "value": passage["text"]}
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
        "Lebenslauf-Daten noch eine Textstelle einer Projektdatei "
        "(projekt:NAME:FUNDSTELLE) noch eine bestätigte Angabe, eine "
        "frühere Antwort oder deren bestätigte Fassung oder eine offene "
        "Aussage im Wortlaut."
    )


def store_answers(context):
    """Die Antworten des Menschen annehmen.

    Je Frage nennt eine Antwort die Nummer eines Vorschlags, dazu auf Wunsch
    einen Einwand (``concern``), oder einen eigenen Text; eine nicht genannte Frage gilt als weggelassen
    (``answer`` ``None``). Eine unbekannte, doppelte oder nicht ganzzahlige
    Nummer ist ``unclear``, und nichts wird geschrieben. Mit einem Einwand ist
    das Ereignis ``with_concern`` (erst die Einordnung), sonst mit eigenem Text
    ``tune``: Die Antworten stehen als ``pre_drafts`` bereit, abgelegt wird
    noch nichts. Sonst legt ``store_drafts`` sie ab (``done``).
    """
    data = context.inputs
    questions, answers = data["pre_questions"], data["answers"]
    pending = {
        "pre_answers": data["pre_answers"],
        "confirmed_claims": data["confirmed_claims"],
        "hint_after_answers": data["hint_after_answers"],
        "pre_drafts": [], "wording_findings": [], "wording_rejections": 0,
        "concern_returns": 0,
        "concern_sort_findings": [], "concern_sort_rejections": 0,
    }
    problem = _number_problem(questions, answers)
    if problem:
        return {
            **pending, "event": "unclear", "pre_answer_findings": [problem],
        }
    drafts = _drafts(questions, answers)
    pending.update(pre_drafts=drafts, pre_answer_findings=[])
    if any("concern" in draft for draft in drafts):
        return {**pending, "event": "with_concern"}
    if any(needs_tuning(draft) for draft in drafts):
        return {**pending, "event": "tune"}
    return {**pending, **store_drafts(data, drafts), "event": "done"}


def _drafts(questions, answers):
    """Je Frage die Antwort; ``own`` heißt eigener Text des Menschen.

    ``concern`` und die Nummer des bemängelten Vorschlags (``suggestion``)
    stehen nur da, wenn der Mensch zum Vorschlag einen Einwand nennt.
    """
    given = {a["number"]: a for a in answers}
    drafts = []
    for number, question in enumerate(questions, 1):
        answer = given.get(number)
        concern = (
            {
                "concern": answer["concern"],
                "suggestion": answer["suggestion"],
            }
            if answer is not None and "concern" in answer else {}
        )
        drafts.append({
            "kind": question["kind"], "question": question["text"],
            "answer": (
                None if answer is None else _answer_text(question, answer)
            ),
            "wording": None,
            "own": answer is not None and "text" in answer,
            **concern,
        })
    return drafts


def needs_tuning(draft):
    """Ob die Antwort in die Abstimmung geht: eigener Text oder Einwand."""
    return draft["own"] or "concern" in draft


def store_drafts(data, drafts):
    """Die Antworten ablegen und je Frage für den Lauf festhalten.

    ``answers_file`` bekommt je beantworteter Frage die Antwort, zu eigenem
    Text auch die bestätigte Fassung (``wording``), zu einem Vorschlag mit
    Einwand nur sie (``_entry``). Für den Lauf zählt die
    Fassung, ohne eine die Antwort: Sie steht in ``pre_answers`` und gilt
    als bestätigte Angabe. ``confirmed`` sagt, ob sie Wortlaut für den Brief
    ist: eine bestätigte Fassung oder ein gewählter Vorschlag. Eine freie
    Antwort ohne Fassung ist nur eine Angabe. Die Antworten sind jünger als
    jeder Hinweis davor (``hint_after_answers`` falsch).
    """
    given = [draft for draft in drafts if draft["answer"] is not None]
    _append_answers(
        Path(data["answers_file"]), [_entry(d) for d in given],
        data["bewerbung"],
    )
    return {
        "pre_answers": [
            {
                "kind": d["kind"], "question": d["question"],
                "answer": _final_text(d), "confirmed": _confirmed(d),
            }
            for d in drafts
        ],
        "confirmed_claims": extend_claims(
            data["confirmed_claims"], [_final_text(d) for d in given]
        ),
        "hint_after_answers": False,
    }


def _entry(draft):
    """Der Eintrag für ``answers_file``.

    Zu einem Einwand steht nur der bestätigte Text da: Der bemängelte
    Vorschlag und der Einwand kämen sonst in der nächsten Bewerbung als
    frühere Antwort zurück.
    """
    if "concern" in draft:
        return {
            "kind": draft["kind"], "question": draft["question"],
            "answer": draft["wording"],
        }
    entry = {key: draft[key] for key in ("kind", "question", "answer")}
    if draft["wording"] is not None:
        entry["wording"] = draft["wording"]
    return entry


def _final_text(draft):
    return draft["answer"] if draft["wording"] is None else draft["wording"]


def _confirmed(draft):
    """Bestätigter Wortlaut: gewählte Fassung oder gewählter Vorschlag."""
    if draft["answer"] is None:
        return False
    return draft["wording"] is not None or not draft["own"]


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
