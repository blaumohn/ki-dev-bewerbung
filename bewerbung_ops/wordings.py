"""Abstimmung eigener Antworten auf die Vorabfragen; ohne KI.

Eine frische Sitzung des Auswählers legt zu jedem eigenen Text zwei
Fassungen mit verschiedener Absicht vor (``wordings``). ``check_wordings``
prüft sie und gibt sie ohne Absicht zum Lesen (``wording_reads``),
``wording_record`` schreibt sie mit den Lesungen für den Menschen auf,
``store_wordings`` nimmt die Wahl des Menschen an und legt ab. Es gibt nur
eine Runde.
"""

from .confirmation import check_numbers
from .pre_questions import store_drafts
from .quotes import normalized, quoted_in

VERSIONS = 2
NOTHING_MISSING = "nichts"


def check_wordings(context):
    """Jeder eigene Text braucht genau einen Eintrag mit zwei Fassungen.

    Fassungen und Absichten eines Eintrags sind verschieden, und jedes
    ``job_quote`` steht wörtlich in der Stelle. Passt die erste
    Antwort der Rolle nicht, ist das Ereignis ``rejected``, und sie antwortet
    einmal erneut; passt auch die zweite nicht, bricht der Lauf mit
    ``ValueError`` ab. Sonst (``done``) steht in ``pre_wordings`` je eigenem
    Text ein Eintrag, nach Nummer sortiert, jede Fassung mit Kennung; die
    Lesungen beginnen neu mit ``texts_to_read``.
    """
    data = context.inputs
    wordings, rejections = data["wordings"], data["wording_rejections"]
    problems = _wording_problems(
        wordings, data["pre_drafts"], data["stelle"]
    )
    if problems and rejections:
        raise ValueError(
            f"Abstimmung zweimal unbrauchbar: {' '.join(problems)}"
        )
    accepted = [] if problems else _with_ids(wordings)
    return {
        "event": "rejected" if problems else "done",
        "pre_wordings": accepted,
        "wording_findings": problems,
        "wording_rejections": 1 if problems else rejections,
        "texts_to_read": [
            {"id": version["id"], "text": version["wording"]}
            for wording in accepted for version in wording["versions"]
        ],
        "text_readings": [], "reading_findings": [], "reading_rejections": 0,
    }


def _wording_problems(wordings, drafts, job):
    """Meldungen zu Nummern, gleichen Texten und Zitaten der Anzeige."""
    coverage = _coverage_problem([w["number"] for w in wordings], drafts)
    problems = [coverage] if coverage else []
    for wording in wordings:
        for key, name in (("wording", "Fassungen"), ("intent", "Absichten")):
            texts = {normalized(v[key]) for v in wording["versions"]}
            if len(texts) < VERSIONS:
                problems.append(
                    f"Frage {wording['number']}: Die {name} sind gleich."
                )
        problems += _job_quote_problems(wording, job)
    return problems


def _job_quote_problems(wording, job):
    """Je Fassung, deren Zitat nicht in der Anzeige steht, eine Meldung."""
    return [
        f"Frage {wording['number']}: job_quote der Fassung {number} steht "
        "nicht wörtlich in der Stelle."
        for number, version in enumerate(wording["versions"], 1)
        if not quoted_in(version["job_quote"], job)
    ]


def _with_ids(wordings):
    """Nach Nummer sortiert, jede Fassung mit Kennung (1a, 1b, 2a …)."""
    return [
        {**wording, "versions": [
            {"id": f"{wording['number']}{letter}", **version}
            for letter, version in zip("ab", wording["versions"], strict=True)
        ]}
        for wording in sorted(wordings, key=lambda w: w["number"])
    ]


def missing_text(wording):
    """Was der Antwort fehlt, für den Menschen; sonst ``NOTHING_MISSING``."""
    return wording["missing"].strip() or NOTHING_MISSING


def store_wordings(context):
    """Die Entscheidung des Menschen je Frage annehmen und ablegen.

    ``version`` wählt eine der zwei Fassungen, ``text`` ersetzt sie ohne
    weitere Lesung, ``omit`` lässt die Frage weg. Fehlt eine Nummer oder ist
    eine (auch die der Fassung) unbekannt, doppelt oder nicht ganzzahlig, ist
    das Ereignis ``unclear``, und nichts wird geschrieben.
    """
    data = context.inputs
    answers = data["answers"]
    problem = _coverage_problem(
        [a["number"] for a in answers], data["pre_drafts"]
    ) or _version_problem(answers)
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


def _version_problem(answers):
    """Meldung zur ersten Fassungsnummer, die es nicht gibt."""
    problems = (
        check_numbers(
            [answer["version"]], VERSIONS,
            f"Fassungen zu Frage {answer['number']}",
        )
        for answer in answers if "version" in answer
    )
    return next(filter(None, problems), None)


def _named(numbers):
    return ", ".join(f"Frage {n}" for n in sorted(numbers))


def _decided(drafts, wordings, answers):
    """Die Entwürfe mit Fassung; weggelassene ohne Antwort."""
    versions = {w["number"]: w["versions"] for w in wordings}
    decided = list(drafts)
    for answer in answers:
        number = answer["number"]
        if "omit" in answer:
            change = {"answer": None}
        elif "text" in answer:
            change = {"wording": answer["text"]}
        else:
            chosen = versions[number][answer["version"] - 1]
            change = {"wording": chosen["wording"]}
        decided[number - 1] = {**decided[number - 1], **change}
    return decided
