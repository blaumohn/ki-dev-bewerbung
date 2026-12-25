"""Sätze eines Texts vor und nach einer Ersetzung vergleichen; ohne Ein-/Ausgabe."""

import re

from .quotes import normalized
from .sentences import SENTENCE_ENDS, sentences


def changed_sentences(before, after, known):
    """``(alt, neu)``: die Sätze, in denen sich die Plätze unterscheiden."""
    old, new = [], []
    for name, text in before.items():
        if text != after[name]:
            old += split_at_known(text, known)
            new += split_at_known(after[name], known)
    while old and new and old[0] == new[0]:
        old, new = old[1:], new[1:]
    while old and new and old[-1] == new[-1]:
        old, new = old[:-1], new[:-1]
    return old, new


def drops_a_sentence(old, new):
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
        ended = word.endswith(SENTENCE_ENDS)
    return parts


def _bare_words(words):
    """Die Wörter klein geschrieben und ohne Satzzeichen."""
    bare = (re.sub(r"^\W+|\W+$", "", word).lower() for word in words)
    return [word for word in bare if word]


def _in_order(words, text_words):
    """Stehen ``words`` in dieser Reihenfolge in ``text_words``?"""
    remaining = iter(text_words)
    return all(word in remaining for word in words)


def split_at_known(text, known):
    """Die Sätze eines Platzes; ein ganzer Satz aus ``known`` steht für sich.

    So endet auch ein bestätigter Satz mit „Grund 1.“ vor dem nächsten, aber
    nicht „Ich nutze Go usw.“ vor einem klein geschriebenen Wort.
    """
    text = normalized(text)
    for sentence in known:
        before, found, after = text.partition(sentence)
        whole = sentence.endswith(SENTENCE_ENDS) and (
            not before or before.rstrip().endswith(SENTENCE_ENDS)
        ) and not after.lstrip()[:1].islower()
        if found and whole:
            return [
                *split_at_known(before, known), sentence,
                *split_at_known(after, known),
            ]
    return sentences(text)
