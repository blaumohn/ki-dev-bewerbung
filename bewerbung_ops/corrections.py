"""Die Korrekturrunde anwenden: Ersetzungen, E-Mail und ``kept``; ohne KI."""

from .blind_read import is_weight_finding
from .confirmed_text import confirmed_texts, guard_replacements, with_protected
from .routing import korrekturrolle

KEINE_AENDERUNG = (
    "Die Runde ändert nichts: ersetzungen ist leer und email_neu null."
)
KEPT_ONLY_FOR_READER = (
    "kept gilt nur für Einwände des HR-Lesers; diese Befunde behebst du mit "
    "Ersetzungen."
)
WEIGHT_MADE_LONGER = (
    "Die Runde beantwortet nur Einwände zum Gewicht und macht den Brief "
    "länger. Streiche den Satz, ersetze ihn durch einen kürzeren mit einer "
    "belegten Tatsache oder nenne den Einwand in kept."
)


def anwenden(context):
    """Die Ersetzungen der Korrekturrunde anwenden, die E-Mail übernehmen.

    ``kept`` nennt Einwände des HR-Lesers, die der Brief nicht aufnimmt, je
    mit ``number`` (Stelle in ``brief_befunde``, gleich der in
    ``blind_objections``) und ``reason``. Es gilt
    nur, solange die Befunde die des Lesers sind (``reader_findings``);
    sonst ist es ein Befund. Nennt ``kept`` alle Einwände, ist auch eine
    Runde ohne Änderung gültig. Mit ``done`` kommen die Einwände (Text,
    Zitat, Art) samt Grund in ``kept_objections``, und ``reader_findings``
    wird leer.

    Sind alle Befunde ``weight``-Einwände des Lesers, dürfen die
    Ersetzungen die Plätze zusammen nicht verlängern.

    Jedes ``alt`` steht genau einmal wörtlich in genau einem Platz, kein
    ``neu`` enthält doppelte geschweifte Klammern, und kein Platz wird
    leer. Sind ``ersetzungen`` leer und ist ``email_neu`` ``None``,
    ändert die Runde nichts. In beiden Fällen gibt es Befunde, Plätze
    und E-Mail bleiben unverändert, und der Lauf geht ohne neue Runde an
    die Rolle der Runde zurück.

    Ohne Befund ersetzt es nur ``alt`` durch ``neu``; alles andere
    bleibt wortgleich. ``email`` ist danach ``email_neu``, wenn die
    Runde eines liefert, sonst die geltende E-Mail; ``email_neu`` prüft
    erst die Ablage des Briefs.

    Eine gültige Ersetzung, die einen bestätigten Satz aus ``pre_answers``
    ändert oder entfernt, wird nicht angewandt; ihr Fund kommt an
    ``protected_findings`` (``confirmed_text.guard_replacements``). Die
    übrigen Ersetzungen gelten.
    """
    daten = context.inputs
    plaetze, email = daten["plaetze"], daten["email"]
    email_neu, kept = daten["email_neu"], daten["kept"]
    findings = daten["brief_befunde"]
    gefunden = _kept_problems(kept, findings, daten["reader_findings"])
    ersetzt, gesperrt = plaetze, []
    if daten["ersetzungen"] or email_neu is not None:
        probleme, ersetzt, gesperrt = _guarded(plaetze, daten)
        gefunden += probleme
        if (
            _only_weight(findings, daten["reader_findings"])
            and _length(ersetzt) > _length(plaetze)
        ):
            gefunden.append(WEIGHT_MADE_LONGER)
    elif not kept or len(kept) < len(findings):
        gefunden.append(KEINE_AENDERUNG)
    if gefunden:
        ereignis = korrekturrolle(daten["runde"], daten["korrekturrunden"])
        return {
            "event": ereignis, "plaetze": plaetze, "email": email,
            "ersetzung_befunde": gefunden,
            "reader_findings": daten["reader_findings"],
            "kept_objections": daten["kept_objections"],
            "protected_findings": daten["protected_findings"],
        }
    return {
        "event": "done", "plaetze": ersetzt,
        "email": email if email_neu is None else email_neu,
        "ersetzung_befunde": [], "reader_findings": [],
        "kept_objections": [
            *daten["kept_objections"],
            *(
                {**daten["blind_objections"][k["number"] - 1],
                 "reason": k["reason"]}
                for k in kept
            ),
        ],
        "protected_findings": with_protected(
            daten["protected_findings"], gesperrt
        ),
    }


def _guarded(plaetze, daten):
    """Befunde, ersetzte Plätze und Funde der gesperrten Ersetzungen.

    Erst gelten die Regeln von ``ersetzen`` für alle Ersetzungen; nur ohne
    Befund werden die gesperrten übersprungen.
    """
    probleme, ersetzt = ersetzen(plaetze, daten["ersetzungen"])
    if probleme:
        return probleme, plaetze, []
    erlaubt, gesperrt = guard_replacements(
        plaetze, daten["ersetzungen"], confirmed_texts(daten["pre_answers"])
    )
    if not gesperrt:
        return [], ersetzt, []
    probleme, ersetzt = ersetzen(plaetze, erlaubt)
    return probleme, ersetzt, [] if probleme else gesperrt


def _only_weight(findings, reader_findings):
    """Sind die Befunde die des Lesers und alle zum Gewicht?"""
    return (
        bool(reader_findings) and findings == reader_findings
        and all(map(is_weight_finding, findings))
    )


def _length(plaetze):
    return sum(map(len, plaetze.values()))


def _kept_problems(kept, findings, reader_findings):
    """Je Verstoß in ``kept`` eine Meldung."""
    if not kept:
        return []
    if not reader_findings or findings != reader_findings:
        return [KEPT_ONLY_FOR_READER]
    numbers = [entry["number"] for entry in kept]
    return [
        f"kept: Einwand {number} gibt es nicht oder er steht doppelt."
        for position, number in enumerate(numbers)
        if number > len(findings) or number in numbers[:position]
    ]


def ersetzen(plaetze, ersetzungen):
    """Befunde und die ersetzten Plätze; mit Befund ``plaetze``."""
    gefunden = []
    for nummer, ersetzung in enumerate(ersetzungen, 1):
        alt, neu = ersetzung["alt"], ersetzung["neu"]
        anzahl = sum(text.count(alt) for text in plaetze.values())
        if anzahl != 1:
            gefunden.append(
                f"Ersetzung {nummer}: alt steht {anzahl}-mal statt genau "
                f"einmal wörtlich in den Plätzen: {alt}"
            )
        if "{{" in neu or "}}" in neu:
            gefunden.append(
                f"Ersetzung {nummer}: neu enthält doppelte geschweifte "
                "Klammern."
            )
    if gefunden:
        return gefunden, plaetze
    ersetzt = dict(plaetze)
    for nummer, ersetzung in enumerate(ersetzungen, 1):
        alt, neu = ersetzung["alt"], ersetzung["neu"]
        treffer = [p for p, text in ersetzt.items() if alt in text]
        if len(treffer) != 1 or ersetzt[treffer[0]].count(alt) != 1:
            # Eine frühere Ersetzung hat alt geändert oder verdoppelt.
            gefunden.append(
                f"Ersetzung {nummer}: alt überschneidet sich mit einer "
                f"anderen Ersetzung: {alt}"
            )
            continue
        ersetzt[treffer[0]] = ersetzt[treffer[0]].replace(alt, neu, 1)
    gefunden += [
        f"Nach den Ersetzungen wäre Platz {platz} leer."
        for platz, text in ersetzt.items()
        if not text.strip()
    ]
    if gefunden:
        return gefunden, plaetze
    return [], ersetzt
