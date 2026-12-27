"""Bestätigter Text im Brief: Treffer, Schutz, Änderungen; ohne Ein-/Ausgabe.

Bestätigter Text sind die Einträge in ``pre_answers`` mit ``confirmed``:
eine bestätigte Fassung zu eigenem Text oder ein gewählter Vorschlag. Freie
Antworten ohne bestätigte Fassung sind Angaben, kein Wortlaut für den Brief.
Ebenso geschützt ist jeder ganze Satz des Briefs, der wörtlich in einem Hinweis
des Menschen steht (``hint_text``). Verglichen wird satzweise mit
vereinheitlichtem Leerraum (``normalized``). Eine Korrektur darf einen
geschützten Satz umformulieren, wenn ein Befund der Runde ihn zitiert; sein
neuer Wortlaut ist dann ebenso geschützt, und Freigabe und Prüfer sehen beide
(``letter_changes``). Jede andere Ersetzung eines geschützten Satzes wird nicht
angewandt und steht als Fund an der Freigabe (``protected_findings``).
"""

from typing import NamedTuple

from .hint_text import hint_texts
from .letter_years import years
from .quotes import normalized
from .sentence_changes import changed_sentences, drops_a_sentence
from .sentences import sentences

CONFIRMED_KIND = "confirmed"
HINT_SENTENCE_KIND = "hint_sentence"
YEAR_KIND = "missing_year"
HINT_KIND = "after_letter_hint"
CONFIRMED_MARK = " (vom Bewerber bestätigt)"
HINT_MARK = " (aus deinem Hinweis)"
CORRECTION = "korrektur"
# Vermerke am Befund für die Korrektur; korrektur.txt erklärt beide.
REWORD_ONLY = " (bestätigter Satz: nur umformulieren, Aussage behalten)"
NO_DELETION = (
    " (nach einem Hinweis: umformulieren oder kürzen, keinen Satz ersatzlos "
    "streichen)"
)


def confirmed_texts(pre_answers):
    """Die bestätigten Texte aus ``pre_answers``, Leerraum vereinheitlicht."""
    return [
        normalized(entry["answer"]) for entry in pre_answers
        if entry["confirmed"]
    ]


def hints_of_run(data):
    """Die Hinweise des Laufs und die einer früheren Bewerbung übernommenen."""
    return [*data["earlier_hints"], *data["hinweise"]]


def protected_texts(data):
    """Jeder geschützte Text der Laufdaten: bestätigt oder aus einem Hinweis."""
    return [
        *confirmed_texts(data["pre_answers"]),
        *hint_texts(hints_of_run(data), data["plaetze"]),
    ]


def protection_mark(confirmed, from_hint):
    """Der Vermerk für die Freigabe, warum ein Satz geschützt ist."""
    return f"{CONFIRMED_MARK if confirmed else ''}{HINT_MARK if from_hint else ''}"


def hits_confirmed(quote, texts):
    """Trifft ``quote`` einen der geschützten ``texts``?

    Ein Zitat trifft einen Text, wenn es in ihm steht oder einen seiner
    Sätze enthält. Ein leeres Zitat trifft nie.
    """
    return any(cited_sentences(quote, text) for text in texts)


def cited_sentences(quote, text):
    """Die Sätze von ``text``, die ``quote`` zitiert.

    Das sind die Sätze, die ganz im Zitat stehen, und, wenn das Zitat im
    Text steht, jeder Satz, von dem es einen Teil enthält.
    """
    needle = normalized(quote)
    if not needle:
        return []
    parts = sentences(text)
    whole, cited, start = " ".join(parts), [], 0
    for sentence in parts:
        end = start + len(sentence)
        # Ein Treffer, der diesen Satz berührt, liegt in diesem Ausschnitt.
        around = whole[max(0, start - len(needle) + 1):end + len(needle) - 1]
        if sentence in needle or needle in around:
            cited.append(sentence)
        start = end + 1
    return cited


def marked_finding(finding, quotes, texts, after_letter_hint):
    """``finding`` mit dem Vermerk, was die Korrektur an seinen Sätzen darf.

    Es genügt, dass eines der ``quotes`` einen geschützten Text trifft
    (``texts`` aus ``protected_texts``).
    """
    if any(hits_confirmed(quote, texts) for quote in quotes):
        return f"{finding}{REWORD_ONLY}"
    return f"{finding}{NO_DELETION}" if after_letter_hint else finding


def with_protected(earlier, items):
    """Die neuen Funde hinter die früheren; ein gleicher kommt nicht doppelt."""
    return [*earlier, *(item for item in items if item not in earlier)]


class CorrectionRound(NamedTuple):
    """Was eine Korrekturrunde ändern darf.

    ``findings`` sind ihre Befunde, je ``text`` und ``quotes``. Mit
    ``keep_sentences`` streicht sie keinen Satz ersatzlos, mit
    ``keep_years`` lässt sie keine Jahreszahl aus dem Brief weg.
    """

    findings: list
    keep_sentences: bool
    keep_years: bool


class Guarded(NamedTuple):
    """Ergebnis von ``guard_replacements``."""

    allowed: list
    blocked: list
    changes: list
    pre_answers: list
    hint_wordings: list


class Lost(NamedTuple):
    """Geschützte Sätze, die nach einer Ersetzung in keinem Platz mehr stehen."""

    confirmed: list
    from_hint: list


def guard_replacements(plaetze, ersetzungen, pre_answers, hints, correction):
    """Die Ersetzungen der Runde ``correction`` in erlaubte und gesperrte teilen.

    Die Ersetzungen werden der Reihe nach angewandt. Eine, nach der ein
    geschützter Satz (bestätigt oder aus ``hints``), der vorher in einem
    Platz stand, in keinem mehr steht, gilt nur, wenn ein Befund der Runde
    ihn zitiert und der Platz nicht weniger Sätze hat als vorher; bloßes
    Weglassen eines Satzes zählt auch hinter „usw.“ oder „Nummer 1.“
    (``drops_a_sentence``). Mit ``keep_sentences`` gilt die zweite Bedingung
    für jeden Satz. Mit ``keep_years`` gilt eine Ersetzung nicht, nach der
    eine Jahreszahl im Brief fehlt; nennt eine spätere der Runde sie wieder,
    ist sie nur verschoben. Eine gesperrte wird übersprungen; ``blocked``
    nennt sie als Fund.

    ``changes`` nennt jede angewandte Änderung mit altem und neuem Wortlaut
    und Befund; ``sentences`` darin sind die geschützten Sätze für sich, je
    ``old`` und ``new``. In ``pre_answers`` steht danach der neue Wortlaut an
    der Stelle des alten, der zu Sätzen aus ``hints`` in ``hint_wordings``.
    Jedes ``alt`` steht genau einmal in den Plätzen; das prüft
    ``corrections.ersetzen`` vorher.
    """
    moved = [
        years(e["neu"] for e in ersetzungen[number:])
        for number in range(1, len(ersetzungen) + 1)
    ]
    guarded, result = _guard(
        plaetze, ersetzungen, pre_answers, hints, correction, moved
    )
    if correction.keep_years and _missing_years(plaetze, result):
        # Die Ersetzung mit der verschobenen Jahreszahl gilt selbst nicht.
        guarded, _ = _guard(
            plaetze, ersetzungen, pre_answers, hints, correction,
            [set()] * len(ersetzungen),
        )
    return guarded


def _guard(plaetze, ersetzungen, pre_answers, hints, correction, moved):
    """``Guarded`` und die Plätze danach.

    ``moved`` nennt je Ersetzung die Jahreszahlen, die nach ihr fehlen
    dürfen.
    """
    allowed, blocked, changes, wordings = [], [], [], []
    current = dict(plaetze)
    confirmed, from_hint = _protected_sentences(pre_answers, hints, current)
    cited = _cited(
        [*confirmed_texts(pre_answers), *hint_texts(hints, current)],
        correction.findings,
    )
    for number, ersetzung in enumerate(ersetzungen, 1):
        candidate = _replaced(current, ersetzung)
        known = [*confirmed, *from_hint]
        old, new = changed_sentences(current, candidate, known)
        lost = Lost(
            _gone(confirmed, current, candidate),
            _gone(from_hint, current, candidate),
        )
        fewer = (
            _count(candidate) < _count(current) or drops_a_sentence(old, new)
        )
        missing = _missing_years(current, candidate) - moved[number - 1]
        kind, reason = _refusal(
            lost, cited, fewer, missing if correction.keep_years else (),
            correction.keep_sentences,
        )
        if reason:
            blocked.append(
                _blocked_item(number, ersetzung, kind, reason, lost, old)
            )
            continue
        allowed.append(ersetzung)
        current = candidate
        if old != new:
            changes.append(
                _change(ersetzung, old, new, correction.findings, lost)
            )
        pre_answers = [
            _with_new_wording(entry, lost.confirmed, old, new)
            for entry in pre_answers
        ]
        wordings += [
            c["new"] for c in _sentence_changes(lost.from_hint, old, new)
        ]
        confirmed, from_hint = _protected_sentences(
            pre_answers, [*hints, *wordings], current
        )
        if any(lost):
            # Den neuen Wortlaut darf dieselbe Runde weiter ändern.
            cited.update(new, {*confirmed, *from_hint}.difference(known))
    return Guarded(allowed, blocked, changes, pre_answers, wordings), current


def _protected_sentences(pre_answers, hints, plaetze):
    """``(bestätigt, aus Hinweisen)``: die Sätze, jeder nur auf einer Seite."""
    confirmed = [
        s for text in confirmed_texts(pre_answers) for s in sentences(text)
    ]
    return confirmed, [
        s for text in hint_texts(hints, plaetze) for s in sentences(text)
        if s not in confirmed
    ]


def _gone(known, before, after):
    return [
        s for s in dict.fromkeys(known)
        if _contains(before, s) and not _contains(after, s)
    ]


def _missing_years(before, after):
    return years(before.values()) - years(after.values())


def _cited(texts, findings):
    """Die geschützten Sätze aus ``texts``, die ein Befund zitiert."""
    return {
        sentence for text in texts
        for finding in findings for quote in finding["quotes"]
        for sentence in cited_sentences(quote, text)
    }


def _replaced(plaetze, ersetzung):
    alt, neu = ersetzung["alt"], ersetzung["neu"]
    return {
        name: text.replace(alt, neu, 1) if alt in text else text
        for name, text in plaetze.items()
    }


def _count(plaetze):
    return sum(len(sentences(text)) for text in plaetze.values())


def _contains(plaetze, sentence):
    return any(sentence in normalized(text) for text in plaetze.values())


def _refusal(lost, cited, fewer, missing, keep_sentences):
    """Art und Grund, warum eine Ersetzung nicht gilt, sonst zweimal ``None``."""
    for kind, gone, which in (
        (CONFIRMED_KIND, lost.confirmed, "bestätigten Satz"),
        (HINT_SENTENCE_KIND, lost.from_hint, "Satz aus deinem Hinweis"),
    ):
        if not cited.issuperset(gone):
            return kind, (
                f"Sie ändert oder entfernt einen {which} ohne Befund dazu."
            )
        if gone and fewer:
            return kind, f"Sie streicht an einem {which} einen Satz ersatzlos."
    if missing:
        return YEAR_KIND, (
            f"Nach ihr fehlt im Brief die Jahreszahl {', '.join(sorted(missing))}; "
            "ein Einwand ist damit nicht beantwortet."
        )
    if fewer and keep_sentences:
        return HINT_KIND, "Sie streicht nach deinem Hinweis einen Satz ersatzlos."
    return None, None


def _blocked_item(number, ersetzung, kind, reason, lost, old):
    """Der Fund zu einer gesperrten Ersetzung für ``protected_findings``."""
    return {
        "kind": kind, "origin": CORRECTION,
        "text": (
            f"Ersetzung {number} ist nicht angewandt: {reason} "
            f"alt: {normalized(ersetzung['alt'])} "
            f"neu: {normalized(ersetzung['neu']) or '(leer)'}"
            f"{protection_mark(*lost)}"
        ),
        "quotes": [*lost.confirmed, *lost.from_hint] or old,
    }


def _with_new_wording(entry, lost, old, new):
    """Der Eintrag aus ``pre_answers`` mit dem neuen Wortlaut der Sätze ``lost``.

    Bei gleich vielen Sätzen ersetzt jeder den an seiner Stelle, sonst
    stehen alle neuen an der Stelle des ersten verlorenen.
    """
    # Eine weggelassene Antwort ist ``None`` und nie bestätigt.
    if not lost or not entry["confirmed"]:
        return entry
    parts = sentences(entry["answer"])
    if not set(lost).intersection(parts):
        return entry
    renewed, placed = [], False
    for sentence in parts:
        if sentence not in lost:
            renewed.append(sentence)
        elif len(old) == len(new) or not placed:
            renewed += _new_wording(sentence, old, new)
            placed = True
    return {**entry, "answer": " ".join(renewed)}


def _new_wording(sentence, old, new):
    """Die neuen Sätze zu ``sentence``: der an seiner Stelle, sonst alle."""
    if len(old) != len(new):
        return new
    return [n for o, n in zip(old, new) if sentence in o] or new


def _sentence_changes(lost, old, new):
    """Je Satz aus ``lost`` alt und neu; ohne Zuordnung alle zusammen."""
    groups = [[s] for s in lost] if len(old) == len(new) else [lost]
    return [
        {"old": " ".join(g), "new": " ".join(_new_wording(g[0], old, new))}
        for g in groups if g
    ]


def _change(ersetzung, old, new, findings, lost):
    """Eine angewandte Änderung für ``letter_changes``.

    Kommen nur Sätze hinzu, steht der Wortlaut der Ersetzung da. Zitiert kein Befund die alten Sätze, stehen alle
    Befunde der Runde da: Welcher gemeint war, sagt die Antwort nicht.
    """
    before, after = " ".join(old), " ".join(new)
    if not old:
        before, after = (normalized(ersetzung[k]) for k in ("alt", "neu"))
    citing = [
        f["text"] for f in findings
        if any(cited_sentences(quote, before) for quote in f["quotes"])
    ]
    return {
        "old": before, "new": after, "confirmed": bool(lost.confirmed),
        "from_hint": bool(lost.from_hint),
        "sentences": _sentence_changes(
            [*lost.confirmed, *lost.from_hint], old, new
        ),
        "findings": citing or [f["text"] for f in findings],
    }


def missing_confirmed(pre_answers, letter):
    """Je bestätigtem Text, der nicht wörtlich im Brief steht, Frage und Text.

    Ein geänderter Text (``former_wordings``) gilt satzweise: Seine Sätze
    stehen nicht mehr unbedingt hintereinander.
    """
    text = normalized(letter)
    return [
        {"question": entry["question"], "text": entry["answer"]}
        for entry in pre_answers
        if entry["confirmed"] and not all(
            part in text for part in _compared_parts(entry)
        )
    ]


def _compared_parts(entry):
    if "former_wordings" in entry:
        return sentences(entry["answer"])
    return [normalized(entry["answer"])]
