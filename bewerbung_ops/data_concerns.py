"""Einwand gegen eine Angabe: Einordnung prüfen, Vorschlag vorlegen; ohne KI.

Eine frische Sitzung des Auswählers ordnet jeden Einwand ein
(``concern_sorts``): ``correct`` (Angabe falsch oder unklar), ``replace``
(Beleg trägt nicht oder hat falsches Gewicht) oder ``rephrase`` (Wirkung des
Satzes). Zu den ersten beiden nennt sie Kandidaten aus dem Bestand des Laufs.
``check_concern_sorts`` prüft deren Fundstellen und bildet daraus
``data_proposals``; zu denen ohne Kandidaten sucht ``source_search`` in den
Quellen. Der Block ``data_proposals`` legt sie dem Menschen vor,
``data_answers`` nimmt seine Wahl an. Wie ``blocks`` importiert dieses Modul
kein ki_dev.
"""

import json
import shlex

from .block_teile import befundliste, indented, value_text
from .confirmed_entries import DETAIL_FIELDS, SCOPES
from .lang_map import resolved
from .pre_questions import CONFIRMED_ORIGIN, OPEN_ORIGIN, locate_source
from .quotes import normalized
from .replaced_claims import stands_in
from .run_claims import claim_details, read_open_claims
from .wordings import coverage_problem, missing_text

# Je Art, die an die Daten geht, ihr Text am Halt. ``rephrase`` geht ohne
# Vorschlag an die Fassungen.
DATA_KINDS = {
    "correct": "berichtigen: Die Angabe ist falsch oder unklar.",
    "replace": (
        "andere Angabe: Der Beleg trägt nicht oder hat das falsche Gewicht."
    ),
}
# Nur zu einer Art aus ``DATA_KINDS``, dort immer.
DATA_FIELDS = ("candidates", "rest", "search_question")
# Werte von ``search_note``: gesucht ohne Fund; ohne [quellen] nicht gesucht.
NO_HITS = "no_hits"
NO_SOURCES = "no_sources"


def check_concern_sorts(context):
    """Die Einordnung prüfen und die Vorschläge zur Angabe bilden.

    Jeder Einwand braucht genau einen Eintrag mit den Feldern seiner Art, und
    jeder Kandidat eine Fundstelle mit Wert, die nicht die bemängelte ist.
    Beim ersten Verstoß ist das Ereignis ``rejected``, und die Rolle antwortet
    einmal erneut. Danach entfallen Kandidaten ohne gültige Fundstelle; jeder
    andere Verstoß bricht mit ``ValueError`` ab. ``search``: Mindestens ein
    Vorschlag hat keinen Kandidaten, ``source_search`` sucht dazu in den
    Quellen; ``propose``: alle haben einen; ``done``: Jeder Einwand geht
    gleich an die Fassungen.
    """
    data = context.inputs
    sorts, rejections = data["concern_sorts"], data["concern_sort_rejections"]
    problems = _sort_problems(sorts, data["pre_drafts"])
    if problems and rejections:
        raise ValueError(
            f"Einordnung zweimal unbrauchbar: {' '.join(problems)}"
        )
    proposals, unfounded = _proposals(sorts, data, context.workdir)
    if (problems or unfounded) and not rejections:
        return {
            "event": "rejected", "data_proposals": [],
            "concern_sort_findings": [*problems, *unfounded],
            "concern_sort_rejections": 1,
        }
    return {
        "event": _event(proposals),
        "data_proposals": proposals, "concern_sort_findings": [],
        "concern_sort_rejections": rejections,
    }


def _event(proposals):
    if not proposals:
        return "done"
    complete = all(proposal["candidates"] for proposal in proposals)
    return "propose" if complete else "search"


def _concerned(drafts):
    return {n for n, draft in enumerate(drafts, 1) if "concern" in draft}


def _sort_problems(sorts, drafts):
    """Meldungen zu Nummern und zu Feldern, die nicht zur Art passen."""
    coverage = coverage_problem(
        [sort["number"] for sort in sorts], len(drafts), _concerned(drafts),
        "keinen Einwand",
    )
    problems = [coverage] if coverage else []
    for sort in sorts:
        expected = sort["kind"] in DATA_KINDS
        problems += [
            f"Frage {sort['number']}: {field} "
            f"{'fehlt bei' if expected else 'gehört nicht zu'} {sort['kind']}."
            for field in DATA_FIELDS if (field in sort) != expected
        ]
    return problems


def _proposals(sorts, data, workdir):
    """(Vorschläge nach Nummer, Meldungen zu ungültigen Kandidaten)."""
    open_claims = {
        normalized(claim["text"]): claim for claim in read_open_claims(workdir)
    }
    concerned = _concerned(data["pre_drafts"])
    proposals, problems = [], []
    for sort in sorted(sorts, key=lambda s: s["number"]):
        # Was hier fehlt, nennt ``_sort_problems``.
        if sort["number"] not in concerned or any(
            field not in sort for field in DATA_FIELDS
        ):
            continue
        criticized = _criticized(sort["number"], data)
        candidates = []
        for position, candidate in enumerate(sort["candidates"], 1):
            evidence = _evidence(
                candidate["source"], criticized["source"], data, open_claims,
            )
            if evidence is None:
                problems.append(_source_message(sort, position, candidate))
            else:
                candidates.append(
                    {"text": candidate["text"], "evidence": evidence}
                )
        proposals.append({
            "number": sort["number"], "kind": sort["kind"],
            "fault": sort["fault"], "missing": sort["missing"],
            "place": _place(criticized),
            "before": resolved(criticized["value"], data["sprache"]),
            "candidates": candidates, "rest": sort["rest"].strip(),
            "search_question": sort["search_question"],
            "search_note": None,
        })
    return proposals, problems


def _criticized(number, data):
    """Der gewählte Vorschlag, gegen den sich der Einwand richtet."""
    chosen = data["pre_drafts"][number - 1]["suggestion"]
    return data["pre_questions"][number - 1]["suggestions"][chosen - 1]


def _place(suggestion):
    """Die Fundstelle: der Verweis; zu einem Text im Wortlaut seine Herkunft."""
    value = suggestion["value"]
    is_wording = isinstance(value, str) and (
        normalized(value) == normalized(suggestion["source"])
    )
    return suggestion["origin"] if is_wording else suggestion["source"]


def _evidence(source, criticized, data, open_claims):
    """``quelle`` und ``zitat`` zur ``source``, dazu Bekanntes, oder ``None``.

    Frühere Antworten zählen nicht: Sie verdeckten eine gleichlautende offene
    Aussage mit ihrer Quelle. Ein leerer Wert ist keine Fundstelle.
    """
    if normalized(source) == normalized(criticized):
        return None
    found = locate_source(
        source, {**data, "earlier_answers": []},
        {key: claim["text"] for key, claim in open_claims.items()},
    )
    if found is None:
        return None
    quote = _quote(resolved(found["value"], data["sprache"]))
    if quote is None:
        return None
    details = {}
    if found["origin"] == CONFIRMED_ORIGIN:
        details = data["confirmed_details"].get(source, {})
    elif found["origin"] == OPEN_ORIGIN:
        details = claim_details(open_claims[normalized(source)])
    known = {f: details[f] for f in DETAIL_FIELDS if f in details}
    if "quelle" in known:
        # Ohne bekanntes Zitat bleibt es weg: Der Text der Aussage ist nicht
        # der Wortlaut ihrer Quelle.
        return known
    return {**known, "quelle": found["origin"], "zitat": quote}


def _quote(value):
    """Der Wert als Text, alles außer Text als JSON; leer ist ``None``."""
    if value in (None, [], {}):
        return None
    if isinstance(value, str):
        return value if value.strip() else None
    return json.dumps(value, ensure_ascii=False)


def _source_message(sort, position, candidate):
    return (
        f"Frage {sort['number']}, Kandidat {position}: Die source "
        f"„{candidate['source']}“ ist die bemängelte Fundstelle, hat keinen "
        "Wert oder ist weder ein Verweis in die Lebenslauf-Daten noch eine "
        "Textstelle einer Projektdatei (projekt:NAME:FUNDSTELLE) noch eine "
        "bestätigte Angabe oder offene Aussage im Wortlaut."
    )


def concern_sort_findings(turn):
    return befundliste(
        "## Befunde zu deiner letzten Antwort",
        turn.data.get("concern_sort_findings"),
    )


def data_proposals(turn):
    """Je Vorschlag Einwand, bisherige Angabe, jede Wahl und was fehlt."""
    lines = ["", "## Vorschläge zu den Angaben"]
    for proposal in turn.data["data_proposals"]:
        number = proposal["number"]
        draft = turn.data["pre_drafts"][number - 1]
        lines += [
            "", f"### Frage {number} ({draft['kind']})",
            "", *indented(draft["question"]),
            "", "Gewählter Vorschlag:", "", *indented(draft["answer"]),
            "", "Dein Einwand:", "", *indented(draft["concern"]),
            "", f"Bemängelt: {normalized(proposal['fault'])}",
            f"Art: {DATA_KINDS[proposal['kind']]}",
            f"Stelle: {normalized(proposal['place'])}",
            "", "Vorher:", "", *indented(value_text(proposal["before"])),
            "", *_effect_lines(proposal, turn.data["fassung"]),
            *_choice_lines(proposal),
            "", f"Dem Auswähler fehlt: {normalized(missing_text(proposal))}",
            *_search_lines(proposal),
        ]
    return lines


def _effect_lines(proposal, resume):
    """Wo die Angabe steht und was eine Zustimmung dort ändert."""
    before = proposal["before"]
    place = (
        "Wo sie steht: für den Brief vorgesehen (Antwort auf Frage "
        f"{proposal['number']})"
    )
    if stands_in(resume, {"before": before, "after": None}):
        return [f"{place} und im gebauten Lebenslauf.", CHANGES_BOTH]
    whole = " als Ganzes" if isinstance(before, (dict, list)) else ""
    return [
        f"{place}; im gebauten Lebenslauf steht sie{whole} nicht.",
        CHANGES_LETTER,
    ]


CHANGES_LETTER = (
    "Was sich ändert: Der Brief nutzt nur noch, was unten unter „nachher“ steht."
)
CHANGES_BOTH = (
    f"{CHANGES_LETTER} Die Auswahl ersetzt den alten Wert auch im Lebenslauf "
    "dieser Bewerbung oder nimmt ihn heraus."
)
OMIT_PROPOSED = (
    "Vorschlag: weglassen. Im Bestand dieses Laufs steht keine bessere belegte "
    "Angabe."
)
CANDIDATE_PROPOSED = (
    "Vorschlag: eine andere belegte Angabe. Woher sie kommt, steht unter "
    "„Quelle“; für diese Bewerbung gilt sie erst mit deiner Zustimmung."
)
DROPPED = "nichts; die Angabe und die Antwort auf diese Frage entfallen."


def _choice_lines(proposal):
    """Jede Wahl mit dem Wert danach; zu einem Kandidaten der Beleg."""
    candidates = proposal["candidates"]
    lines = ["", CANDIDATE_PROPOSED if candidates else OMIT_PROPOSED]
    for position, candidate in enumerate(candidates, 1):
        lines += [
            "", f"Kandidat {position} (candidate), nachher:",
            "", *indented(candidate["text"]),
            "", *_evidence_lines(candidate["evidence"]),
        ]
    if proposal["rest"]:
        lines += [
            "", "Weglassen (omit), nachher bleibt:",
            "", *indented(proposal["rest"]),
        ]
    else:
        lines += ["", f"Weglassen (omit), nachher: {DROPPED}"]
    return [
        *lines, "", "Eigener Text (text), nachher: dein Wortlaut, ohne Quelle.",
        "", (
            "Behalten (keep), nachher: wie vorher; dein Einwand geht nur an "
            "die Fassungen."
        ),
    ]


def _evidence_lines(evidence):
    lines = [f"Quelle: {normalized(evidence['quelle'])}"]
    if "projekt" in evidence:
        lines.append(f"Projekt: {normalized(evidence['projekt'])}")
    if "umfang" in evidence:
        scope = evidence["umfang"]
        lines.append(f"Umfang: {scope} ({SCOPES[scope]})")
    if "zitat" in evidence:
        lines += ["Zitat:", "", *indented(evidence["zitat"], 8)]
    return lines


# Je Wert von ``search_note`` sein Text am Halt; danach steht die Frage.
SEARCH_NOTES = {
    NO_HITS: (
        "In deinen Quellen ([quellen] in config.toml) wurde mit dieser Frage "
        "gesucht; eine belegte Angabe fand sich nicht:"
    ),
    NO_SOURCES: (
        "In deinen Quellen wurde nicht gesucht: config.toml nennt keine "
        "[quellen]. Trägst du sie dort ein, kannst du diese Frage selbst "
        "untersuchen lassen:"
    ),
}


def _search_lines(proposal):
    note = proposal["search_note"]
    if note is None:
        return []
    question = normalized(proposal["search_question"])
    if note == NO_SOURCES:
        question = f"python -m bewerbung untersuchen {shlex.quote(question)}"
    return ["", SEARCH_NOTES[note], "", *indented(question)]


DATA_CONCERN_BLOCKS = {
    "concern_sort_findings": concern_sort_findings,
    "data_proposals": data_proposals,
}
