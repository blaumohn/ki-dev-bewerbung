"""Sprachen der Bögen aus ``[sprachen.XX]`` in config.toml.

Welche Sprachen es gibt, wie ihre Monate heißen und wie ihr Datum
aussieht, steht für de und en in ``bewerbung/sprachen.toml``; ein
Eintrag in config.toml ersetzt oder ergänzt sie. Ein Eintrag hat
``monate`` (zwölf Texte, der erste Monat des Jahres zuerst) und
``datum``, ein Muster nur mit den Feldern ``{tag}``, ``{monat}`` und
``{jahr}``.
"""

import re

# Ein Sprachordner unter anschreiben/ heißt wie die Sprache, etwa de.
SPRACHE = re.compile(r"[a-z]{2}")
# Die Regel für ein Sprachkürzel: Sprachordner, Namen in ``[sprachen.XX]``
# und das Feld ``sprache`` nutzen sie.
SPRACHE_SCHEMA = {
    "type": "string", "pattern": rf"^{SPRACHE.pattern}\Z",
    "description": "Sprache heißt wie ihr Sprachordner, zwei Kleinbuchstaben",
}
DATUMSFELDER = ("tag", "monat", "jahr")
_FELD = re.compile(r"\{(" + "|".join(DATUMSFELDER) + r")\}")


def datum(eintrag, tag):
    """``tag`` (ein ``date``) nach Muster und Monaten des Eintrags.

    Der Tag steht ohne führende Null. Ein Durchgang: Eingesetzter Text
    wird nicht noch einmal gelesen.
    """
    werte = {
        "tag": str(tag.day),
        "monat": eintrag["monate"][tag.month - 1],
        "jahr": str(tag.year),
    }
    return _FELD.sub(lambda treffer: werte[treffer[1]], eintrag["datum"])
