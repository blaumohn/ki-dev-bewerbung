"""Ob ein Text zu einer abgelehnten Aussage gehört oder ihren Wortlaut trägt.

Verglichen wird an Wortgrenzen, ohne Groß-/Kleinschreibung und Leerraum.
Enthalten zählt erst ab ``MIN_WORDS`` Wörtern. Ein kürzerer Wortlaut gilt nur
gegenüber einer Aussage oder Antwort mit gleichem ganzen Text
(``claims_of``): Ein abgelehntes „Ja“ sperrt weder „Java-Entwickler“ noch ein
„ja“ in einem Feld der Fassung.
"""

import re
from dataclasses import dataclass, replace

from bewerbung_ops.objects import REJECTED
from bewerbung_ops.quotes import normalized

from .claim_origin import short_hash

MIN_WORDS = 3


@dataclass(frozen=True)
class Wording:
    """Ein Wortlaut der abgelehnten Aussage ``claim_id``."""

    claim_id: str
    text: str

    def stands_in(self, keys):
        """Einer der Vergleichstexte enthält diesen Wortlaut; kurze nie."""
        own = _key(self.text)
        return _word_count(own) >= MIN_WORDS and any(
            _contains(own, key) for key in keys
        )


@dataclass(frozen=True)
class Rejected:
    """Die abgelehnten Aussagen der Ablage.

    ``ids`` sind ihre Kennungen, ``current`` die heutigen Wortlaute der
    übrigen Aussagen, als Vergleichstext.
    """

    ids: frozenset
    current: frozenset
    wordings: tuple = ()

    @classmethod
    def of(cls, claims):
        """``claims``: Kennung → Aussage, die ganze Ablage."""
        rejected = {i: c for i, c in claims.items() if c["status"] == REJECTED}
        former = [
            Wording(claim_id, text)
            for claim_id, claim in rejected.items()
            for text in claim.get("frueher", [])
        ]
        today = cls(
            frozenset(rejected),
            frozenset(
                _key(c["text"]) for c in claims.values() if c["status"] != REJECTED
            ),
            tuple(Wording(i, c["text"]) for i, c in rejected.items()),
        )
        return today.with_former(former)

    def with_former(self, wordings):
        """Dazu frühere oder umformulierte Wortlaute abgelehnter Aussagen.

        Ein solcher kann heute der Wortlaut einer anderen Aussage sein; dann
        gilt deren Status.
        """
        return replace(self, wordings=(*self.wordings, *(
            w for w in wordings if _key(w.text) not in self.current
        )))

    def claims_of(self, text):
        """Kennungen der abgelehnten Aussagen, zu denen ``text`` gehört.

        ``text`` ist der ganze Text einer Aussage oder Antwort. Er gehört
        dazu nach Wortlaut, auch enthaltenem, oder nach Kennung. Ist die
        Liste nicht leer, darf er in keinen Lauf.
        """
        same = [w.claim_id for w in self.wordings if _key(w.text) == _key(text)]
        found = list(dict.fromkeys([*same, *self.found_in([text])]))
        by_hash = short_hash(normalized(text))
        if not found and by_hash in self.ids and _key(text) not in self.current:
            return [by_hash]
        return found

    def found_in(self, texts):
        """Kennungen der abgelehnten Aussagen, deren Wortlaut darin steht."""
        return list(dict.fromkeys(w.claim_id for w in self.wordings_in(texts)))

    def wordings_in(self, texts):
        """Die Wortlaute ab ``MIN_WORDS`` Wörtern, die in ``texts`` stehen."""
        keys = [_key(text) for text in texts]
        return [w for w in self.wordings if w.stands_in(keys)]


def _key(text):
    """Der Vergleichstext: Leerraum vereinheitlicht, alles klein."""
    return normalized(text).casefold()


def _word_count(key):
    """Wörter zwischen Leerzeichen; ein Strich allein ist keines."""
    return sum(re.search(r"\w", part) is not None for part in key.split())


def _contains(key, text):
    """Steht ``key`` in ``text``, ohne an seinen Rändern ein Wort zu teilen?"""
    start = r"\b" if re.match(r"\w", key) else ""
    end = r"\b" if re.search(r"\w\Z", key) else ""
    return re.search(f"{start}{re.escape(key)}{end}", text) is not None
