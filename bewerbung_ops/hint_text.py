"""Sätze des Briefs, die wörtlich in einem Hinweis stehen; ohne Ein-/Ausgabe.

Der Mensch gibt in ``aendern``, ``brief_aendern`` oder ``--hinweis`` oft einen
Satz im Wortlaut vor. Steht er als ganzer Satz im Brief, ist er geschützt wie
ein bestätigter. Es zählt nur, was im Brief steht: Ein Satz allein im Hinweis
oder ein Satzteil schützt nichts. Das Satzzeichen am Ende zählt mit, außer der
Satz steht im Hinweis für sich in Anführungszeichen.
"""

import re

from .quotes import normalized, quoted_passages
from .sentence_changes import split_at_known
from .sentences import SENTENCE_ENDS, sentences

_PARAGRAPH_BREAK = re.compile(r"\n\s*\n")


def hint_texts(hints, plaetze):
    """Je Folge ganzer Sätze eines Absatzes, die in ``hints`` stehen, ein Text.

    Verglichen wird mit vereinheitlichtem Leerraum.
    """
    hints = [normalized(hint) for hint in hints]
    quoted = _quoted_alone(hints)
    known = [
        *_sentences_of(hints),
        *(text + end for text in quoted for end in SENTENCE_ENDS),
    ]
    return [
        run for text in plaetze.values()
        for paragraph in _PARAGRAPH_BREAK.split(text)
        for run in _runs(split_at_known(paragraph, known), hints, quoted)
    ]


def _quoted_alone(hints):
    """Jeder Text in Anführungszeichen, ohne Satzzeichen am Ende."""
    bare = (
        _without_end(passage) for hint in hints
        for passage in quoted_passages(hint)
    )
    return [text for text in bare if text]


def _without_end(text):
    """``text`` ohne Satzzeichen und Leerraum am Ende."""
    return text.strip().rstrip("".join(SENTENCE_ENDS)).rstrip()


def _sentences_of(hints):
    """Die ganzen Sätze der Hinweise, auch für sich in Anführungszeichen."""
    return [
        sentence for hint in hints for text in (hint, *quoted_passages(hint))
        for sentence in sentences(text) if sentence.endswith(SENTENCE_ENDS)
    ]


def _runs(parts, hints, quoted):
    """Aufeinanderfolgende Sätze aus ``hints`` als ein Text.

    So trifft ein Zitat über zwei von ihnen beide.
    """
    found, following = [], False
    for sentence in parts:
        given = _is_given(sentence, hints, quoted)
        if given and following:
            found[-1] += f" {sentence}"
        elif given:
            found.append(sentence)
        following = given
    return found


def _is_given(sentence, hints, quoted):
    """Steht ``sentence`` als ganzer Satz wörtlich in einem Hinweis?"""
    if not sentence.endswith(SENTENCE_ENDS):
        return False
    if _without_end(sentence) in quoted:
        return True
    whole_words = re.compile(rf"(?<!\w){re.escape(sentence)}(?!\w)")
    return any(whole_words.search(hint) for hint in hints)
