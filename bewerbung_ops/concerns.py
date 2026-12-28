"""Einwand des Menschen gegen einen gewählten Vorschlag; ohne KI.

Ein Einwand (``concern`` am Entwurf einer Antwort) ist eine Vorgabe an die
Fassungen, keine Aussage über die Person. Der Auswähler nennt dazu, was der
Einwand bemängelt (``criticized``), und je Fassung, wie sie es behebt
(``remedy``); ``concern_problems`` verlangt beides. Danach liest die Rolle
``letter_checker`` die Fassungen mit Vorschlag und Einwand, und
``check_concerns`` wertet ihre Urteile (``concern_checks``) aus. Wie
``blocks`` importiert dieses Modul kein ki_dev, und es kennt ``wordings``
nicht.
"""

from .block_teile import befundliste, indented
from .quotes import normalized, quoted_in
from .replaced_claims import agreed_lines

CLEAR = "clear"
# Je Urteil mit Treffer, was die Fassung falsch macht.
HIT_TEXTS = {
    "repeats_concern": "Der Einwand oder seine Verneinung steht als Aussage da",
    "keeps_fault": "Das Bemängelte steht noch da oder wird nahegelegt",
}


def concern_problems(wordings, drafts):
    """Meldung je fehlendem ``criticized`` und ``remedy``.

    Ohne Einwand ist jede der beiden Angaben selbst ein Verstoß.
    """
    concerned = {n for n, d in enumerate(drafts, 1) if "concern" in d}
    problems = []
    for wording in wordings:
        question = f"Frage {wording['number']}"
        fields = [(question, "criticized", wording)] + [
            (f"{question}, Fassung {number}", "remedy", version)
            for number, version in enumerate(wording["versions"], 1)
        ]
        expected = wording["number"] in concerned
        problems += [
            _field_message(place, field, expected)
            for place, field, entry in fields
            if (field in entry) != expected
        ]
    return problems


def _field_message(place, field, expected):
    if expected:
        return f"{place}: {field} fehlt; die Antwort hat einen Einwand."
    return f"{place}: {field} gehört nur zu einer Antwort mit Einwand."


def check_concerns(context):
    """Die Urteile der Einwandprüfung auswerten.

    Jede Fassung zu einem Einwand braucht genau ein Urteil, und das Zitat
    eines Treffers steht wörtlich (Leerraum vereinheitlicht) in ihr. Sonst ist
    das Ereignis ``recheck``, und die Rolle antwortet einmal erneut; beim
    zweiten Mal bricht der Lauf mit ``ValueError`` ab.

    Treffer gehen einmal je Abstimmung an den Auswähler zurück (``rejected``,
    gezählt in ``concern_returns``), auch wenn vorher schon eine unbrauchbare
    Ausgabe zurückging: ``wording_rejections`` beginnt danach neu. Später
    bleiben sie in ``concern_hits`` für den Halt stehen (``done``).
    """
    data = context.inputs
    versions = _versions_with_concern(data["pre_wordings"], data["pre_drafts"])
    problems = _check_problems(versions, data["concern_checks"])
    result = {
        "wording_findings": [], "concern_hits": [],
        "concern_check_findings": [], "concern_check_rejections": 0,
        "wording_rejections": data["wording_rejections"],
        "concern_returns": data["concern_returns"],
    }
    if problems and data["concern_check_rejections"]:
        raise ValueError(
            f"Einwandprüfung zweimal unbrauchbar: {' '.join(problems)}"
        )
    if problems:
        return {
            **result, "event": "recheck", "concern_check_findings": problems,
            "concern_check_rejections": 1,
        }
    hits = [c for c in data["concern_checks"] if c["verdict"] != CLEAR]
    if hits and data["concern_returns"] == 0:
        return {
            **result, "event": "rejected",
            "wording_findings": _hit_findings(versions, hits),
            "wording_rejections": 0, "concern_returns": 1,
        }
    return {**result, "event": "done", "concern_hits": hits}


def _versions_with_concern(wordings, drafts):
    """Je Kennung einer Fassung zu einem Einwand ihr Ort und ihr Wortlaut."""
    return {
        version["id"]: {
            "place": f"Frage {wording['number']}, Fassung {number}",
            "wording": version["wording"],
        }
        for wording in wordings
        if "concern" in drafts[wording["number"] - 1]
        for number, version in enumerate(wording["versions"], 1)
    }


def _check_problems(versions, checks):
    """Je Verstoß eine Meldung mit Feldpfad oder Kennung, ohne Zitat."""
    problems = []
    for number, check in enumerate(checks):
        if check["id"] not in versions:
            problems.append(f"concern_checks.{number}.id: unbekannte Kennung.")
        elif check["verdict"] != CLEAR and not quoted_in(
            check["quote"], versions[check["id"]]["wording"]
        ):
            problems.append(
                f"concern_checks.{number}.quote: steht nicht wörtlich in "
                f"{check['id']}."
            )
    for version_id in versions:
        count = sum(check["id"] == version_id for check in checks)
        if count != 1:
            problems.append(
                f"Kennung {version_id}: {count}-mal beurteilt statt genau "
                "einmal."
            )
    return problems


def _hit_findings(versions, hits):
    """Je Treffer eine Meldung mit Frage, Fassung, Zitat und Grund."""
    return [
        f"{versions[hit['id']]['place']}: {HIT_TEXTS[hit['verdict']]}: "
        f"{_quote_and_reason(hit)}"
        for hit in hits
    ]


def _quote_and_reason(hit):
    return f"„{normalized(hit['quote'])}“ ({normalized(hit['reason'])})"


def concerns_to_check(turn):
    """Je Antwort mit Einwand Frage, Vorschlag, Einwand und Fassungen.

    ``criticized``, ``remedy`` und ``intent`` bleiben aus: Die Rolle soll
    selbst urteilen. Hat der Mensch die Angabe des Vorschlags abgelöst,
    stehen statt seiner der neue und der alte Wert da.
    """
    lines = ["", "## Einwände und Fassungen"]
    for wording in turn.data["pre_wordings"]:
        draft = turn.data["pre_drafts"][wording["number"] - 1]
        if "concern" not in draft:
            continue
        lines += [
            "", f"### Frage {wording['number']}",
            "", *indented(draft["question"]),
            *_criticized_lines(
                wording["number"], draft, turn.data["replaced_claims"],
            ),
            "", *indented(draft["concern"]),
        ]
        for version in wording["versions"]:
            lines += [
                "", f"Fassung {version['id']}:",
                "", *indented(version["wording"]),
            ]
    return lines


def _criticized_lines(number, draft, replaced):
    """Wogegen sich der Einwand richtet, darunter sein Name."""
    if agreed := agreed_lines(number, replaced):
        return [
            *agreed, "", "Einwand des Menschen gegen die abgelöste Angabe:",
        ]
    return [
        "", "Gewählter Vorschlag:", "", *indented(draft["answer"]),
        "", "Einwand des Menschen gegen diesen Vorschlag:",
    ]


def concern_check_findings(turn):
    return befundliste(
        "## Befunde zu deiner letzten Antwort",
        turn.data.get("concern_check_findings"),
    )


CONCERN_BLOCKS = {
    "concerns_to_check": concerns_to_check,
    "concern_check_findings": concern_check_findings,
}


def short_concern_lines(wording, draft):
    """Am Halt: der Einwand und wie der Ablauf ihn verstanden hat."""
    if "concern" not in draft:
        return []
    return [
        f"Dein Einwand: {normalized(draft['concern'])}",
        f"So verstanden: {normalized(wording['criticized'])}",
        *(
            f"Fassung {number} behebt es so: {normalized(version['remedy'])}"
            for number, version in enumerate(wording["versions"], 1)
        ),
    ]


def open_hit_lines(version_id, hits):
    """Eine Zeile, wenn die Fassung den Einwand noch nicht behebt."""
    return [
        f"Einwand nicht behoben: {_quote_and_reason(hit)}"
        for hit in hits if hit["id"] == version_id
    ]
