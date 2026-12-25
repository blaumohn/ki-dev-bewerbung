"""Bestätigter Text im Brief: Treffer, Schutz, Änderungen; ohne Ein-/Ausgabe.

Bestätigter Text sind die Einträge in ``pre_answers`` mit ``confirmed``:
eine bestätigte Fassung zu eigenem Text oder ein gewählter Vorschlag. Freie
Antworten ohne bestätigte Fassung sind Angaben, kein Wortlaut für den Brief.
Verglichen wird satzweise mit vereinheitlichtem Leerraum (``normalized``).
Eine Korrektur darf einen bestätigten Satz umformulieren, wenn ein Befund der
Runde ihn zitiert; sein neuer Wortlaut gilt dann im Lauf als der bestätigte,
und die Freigabe nennt beide (``letter_changes``). Jede andere Ersetzung eines
bestätigten Satzes wird nicht angewandt und steht als Fund an der Freigabe
(``protected_findings``).
"""

import re
from typing import NamedTuple

from .quotes import normalized

CONFIRMED_KIND = "confirmed"
HINT_KIND = "after_letter_hint"
CONFIRMED_MARK = " (vom Bewerber bestätigt)"
CORRECTION = "korrektur"
# Vermerke am Befund für die Korrektur; korrektur.txt erklärt beide.
REWORD_ONLY = " (bestätigter Satz: nur umformulieren, Aussage behalten)"
NO_DELETION = (
    " (nach einem Hinweis: umformulieren oder kürzen, keinen Satz ersatzlos "
    "streichen)"
)

# Wörter, nach deren Punkt kein Satz endet (ohne Punkt, klein geschrieben).
_ABBREVIATIONS = frozenset({
    "bzw", "ca", "dr", "etc", "evtl", "ggf", "inkl", "max", "min", "nr",
    "prof", "sog", "usw", "vgl", "zb", "zzgl", "eg", "ie", "vs", "mr", "mrs",
    "ms", "st", "jr", "sr", "abs", "abt", "bspw", "hr", "fr", "tel", "co",
})
_ENDS = (".", "!", "?")
_NO_END = re.compile(r"(?:\w|\d{1,2})", re.UNICODE)


def confirmed_texts(pre_answers):
    """Die bestätigten Texte aus ``pre_answers``, Leerraum vereinheitlicht."""
    return [
        normalized(entry["answer"]) for entry in pre_answers
        if entry["confirmed"]
    ]


def sentences(text):
    """Die Sätze eines Texts, Leerraum vereinheitlicht, ohne leere.

    Ein Satz endet an einem Wort mit ``.``, ``!`` oder ``?`` am Ende, auf
    das Leerraum folgt. Ein Punkt nach einem einzelnen Buchstaben
    („z. B.“), nach einer Zahl mit ein oder zwei Ziffern („3. Platz“, aber
    nicht „seit 2019.“), in einem Wort mit Punkt im
    Wort („u.a.“, „i.d.R.“) oder nach einer bekannten Abkürzung („Dr.“,
    „bzw.“) beendet keinen Satz.
    """
    found, current = [], []
    for word in normalized(text).split(" "):
        if not word:
            continue
        current.append(word)
        if _ends_sentence(word):
            found.append(" ".join(current))
            current = []
    if current:
        found.append(" ".join(current))
    return found


def _ends_sentence(word):
    """Beendet ``word`` einen Satz?"""
    if word.endswith(("!", "?")):
        return True
    if not word.endswith("."):
        return False
    stem = word.rstrip(".").lstrip("(„\"'")
    # Ein Punkt im Wort („u.a.“, „i.d.R.“) macht es zur Abkürzung.
    if _NO_END.fullmatch(stem) or "." in stem:
        return False
    return stem.replace(".", "").lower() not in _ABBREVIATIONS


def hits_confirmed(quote, texts):
    """Trifft ``quote`` einen der bestätigten ``texts``?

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


def marked_finding(finding, quote, texts, after_letter_hint):
    """``finding`` mit dem Vermerk, was die Korrektur an seinem Satz darf."""
    if hits_confirmed(quote, texts):
        return f"{finding}{REWORD_ONLY}"
    return f"{finding}{NO_DELETION}" if after_letter_hint else finding


def with_protected(earlier, items):
    """Die neuen Funde hinter die früheren; ein gleicher kommt nicht doppelt."""
    return [*earlier, *(item for item in items if item not in earlier)]


class CorrectionRound(NamedTuple):
    """Was eine Korrekturrunde ändern darf.

    ``findings`` sind ihre Befunde, je ``text`` und ``quotes``. Mit
    ``keep_sentences`` streicht sie keinen Satz ersatzlos, mit
    ``report_all`` nennt die Freigabe jede angewandte Ersetzung.
    """

    findings: list
    keep_sentences: bool
    report_all: bool


class Guarded(NamedTuple):
    """Ergebnis von ``guard_replacements``."""

    allowed: list
    blocked: list
    changes: list
    pre_answers: list


def guard_replacements(plaetze, ersetzungen, pre_answers, correction):
    """Die Ersetzungen der Runde ``correction`` in erlaubte und gesperrte teilen.

    Die Ersetzungen werden der Reihe nach angewandt. Eine, nach der ein
    bestätigter Satz, der vorher in einem Platz stand, in keinem mehr
    steht, gilt nur, wenn ein Befund der Runde ihn zitiert und der Platz
    nicht weniger Sätze hat als vorher; bloßes Weglassen eines Satzes zählt
    auch hinter „usw.“ oder „Nummer 1.“ (``_drops_a_sentence``). Mit
    ``keep_sentences`` gilt die zweite Bedingung für jeden Satz. Eine
    gesperrte wird übersprungen; ``blocked`` nennt sie als Fund.

    ``changes`` nennt jede angewandte Änderung an einem bestätigten Satz
    (mit ``report_all`` jede angewandte) mit altem und neuem Wortlaut und
    Befund. In ``pre_answers`` steht danach der neue Wortlaut an der Stelle
    des alten. Jedes ``alt`` steht genau einmal in den Plätzen; das prüft
    ``corrections.ersetzen`` vorher.
    """
    allowed, blocked, changes, current = [], [], [], dict(plaetze)
    cited = _cited(pre_answers, correction.findings)
    for number, ersetzung in enumerate(ersetzungen, 1):
        candidate = _replaced(current, ersetzung)
        known = [
            s for text in confirmed_texts(pre_answers) for s in sentences(text)
        ]
        old, new = _changed_sentences(current, candidate, known)
        lost = [
            s for s in known
            if _contains(current, s) and not _contains(candidate, s)
        ]
        fewer = (
            _count(candidate) < _count(current) or _drops_a_sentence(old, new)
        )
        reason = _refusal(lost, cited, fewer, correction.keep_sentences)
        if reason:
            blocked.append(_blocked_item(number, ersetzung, reason, lost, old))
            continue
        allowed.append(ersetzung)
        current = candidate
        if lost:
            pre_answers = [
                _with_new_wording(entry, lost, old, new)
                for entry in pre_answers
            ]
            # Den neuen Wortlaut darf dieselbe Runde weiter ändern.
            cited.update(new)
        if old != new and (lost or correction.report_all):
            changes.append(
                _change(ersetzung, old, new, correction.findings, bool(lost))
            )
    return Guarded(allowed, blocked, changes, pre_answers)


def _cited(pre_answers, findings):
    """Die bestätigten Sätze, die ein Befund zitiert."""
    return {
        sentence for text in confirmed_texts(pre_answers)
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


def _changed_sentences(before, after, known):
    """``(alt, neu)``: die Sätze, in denen sich die Plätze unterscheiden."""
    old, new = [], []
    for name, text in before.items():
        if text != after[name]:
            old += _place_sentences(text, known)
            new += _place_sentences(after[name], known)
    while old and new and old[0] == new[0]:
        old, new = old[1:], new[1:]
    while old and new and old[-1] == new[-1]:
        old, new = old[:-1], new[:-1]
    return old, new


def _drops_a_sentence(old, new):
    """Bleibt von ``old`` in ``new`` nur ein Rest, dem ein Satz fehlt?

    Bei gleich vielen Sätzen zählt jeder für sich, sonst der ganze Text.
    """
    if not new:
        return bool(old)
    pairs = zip(old, new) if len(old) == len(new) else [
        (" ".join(old), " ".join(new))
    ]
    return any(_is_rest_without_a_sentence(o, n) for o, n in pairs)


def _is_rest_without_a_sentence(old, new):
    """Steht ``new`` der Reihe nach in ``old`` ohne einen möglichen Satz?

    Ein neues Wort macht ``new`` zur Umformulierung. Ein einzelnes Wort
    („Meier.“ nach „Dr.“) gilt nicht als Satz.
    """
    parts, rest = _possible_sentences(old), _bare_words(new.split())
    return any(
        len(part) > 1 and _in_order(rest, _bare_words(
            word for other in parts if other is not part for word in other
        ))
        for part in parts
    )


def _possible_sentences(text):
    """Die Wörter von ``text``, geteilt, wo ein Satz enden könnte.

    Anders als bei ``sentences`` genügt jedes Satzzeichen am Wortende, auch
    nach Abkürzung und Zahl; nur vor einem klein geschriebenen Wort nicht.
    """
    parts, ended = [], True
    for word in text.split():
        if ended and not (parts and word.lstrip("(„\"'")[:1].islower()):
            parts.append([])
        parts[-1].append(word)
        ended = word.endswith(_ENDS)
    return parts


def _bare_words(words):
    """Die Wörter klein geschrieben und ohne Satzzeichen."""
    bare = (re.sub(r"^\W+|\W+$", "", word).lower() for word in words)
    return [word for word in bare if word]


def _in_order(words, text_words):
    """Stehen ``words`` in dieser Reihenfolge in ``text_words``?"""
    remaining = iter(text_words)
    return all(word in remaining for word in words)


def _place_sentences(text, known):
    """Die Sätze eines Platzes; ein ganzer Satz aus ``known`` steht für sich.

    So endet auch ein bestätigter Satz mit „Grund 1.“ vor dem nächsten.
    """
    text = normalized(text)
    for sentence in known:
        before, found, after = text.partition(sentence)
        whole = sentence.endswith(_ENDS) and (
            not before or before.rstrip().endswith(_ENDS)
        )
        if found and whole:
            return [
                *_place_sentences(before, known), sentence,
                *_place_sentences(after, known),
            ]
    return sentences(text)


def _contains(plaetze, sentence):
    return any(sentence in normalized(text) for text in plaetze.values())


def _refusal(lost, cited, fewer, keep_sentences):
    """Warum eine Ersetzung nicht gilt, sonst ``None``."""
    if lost and not cited.issuperset(lost):
        return "Sie ändert oder entfernt einen bestätigten Satz ohne Befund dazu."
    if lost and fewer:
        return "Sie streicht an einem bestätigten Satz einen Satz ersatzlos."
    if fewer and keep_sentences:
        return "Sie streicht nach deinem Hinweis einen Satz ersatzlos."
    return None


def _blocked_item(number, ersetzung, reason, lost, old):
    """Der Fund zu einer gesperrten Ersetzung für ``protected_findings``."""
    text = (
        f"Ersetzung {number} ist nicht angewandt: {reason} "
        f"alt: {normalized(ersetzung['alt'])} "
        f"neu: {normalized(ersetzung['neu']) or '(leer)'}"
    )
    return {
        "kind": CONFIRMED_KIND if lost else HINT_KIND, "origin": CORRECTION,
        "text": f"{text}{CONFIRMED_MARK}" if lost else text,
        "quotes": lost or old,
    }


def _with_new_wording(entry, lost, old, new):
    """Der Eintrag aus ``pre_answers`` mit dem neuen Wortlaut der Sätze ``lost``.

    Bei gleich vielen Sätzen ersetzt jeder den an seiner Stelle, sonst
    stehen alle neuen an der Stelle des ersten verlorenen.
    """
    parts = sentences(entry["answer"])
    if not entry["confirmed"] or not set(lost).intersection(parts):
        return entry
    renewed, placed = [], False
    for sentence in parts:
        if sentence not in lost:
            renewed.append(sentence)
        elif len(old) == len(new):
            renewed += [n for o, n in zip(old, new) if sentence in o]
        elif not placed:
            renewed += new
            placed = True
    return {**entry, "answer": " ".join(renewed)}


def _change(ersetzung, old, new, findings, confirmed):
    """Eine angewandte Änderung für ``letter_changes``.

    Kommen nur Sätze hinzu oder fallen nur welche weg, steht der Wortlaut
    der Ersetzung da. Zitiert kein Befund die alten Sätze, stehen alle
    Befunde der Runde da: Welcher gemeint war, sagt die Antwort nicht.
    """
    before, after = " ".join(old), " ".join(new)
    if not (old and new):
        before, after = (normalized(ersetzung[k]) for k in ("alt", "neu"))
    citing = [
        f["text"] for f in findings
        if any(cited_sentences(quote, before) for quote in f["quotes"])
    ]
    return {
        "old": before, "new": after, "confirmed": confirmed,
        "findings": citing or [f["text"] for f in findings],
    }


def missing_confirmed(pre_answers, letter):
    """Je bestätigtem Text, der nicht wörtlich im Brief steht, Frage und Text."""
    text = normalized(letter)
    return [
        {"question": entry["question"], "text": entry["answer"]}
        for entry in pre_answers
        if entry["confirmed"] and normalized(entry["answer"]) not in text
    ]
