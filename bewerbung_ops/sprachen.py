"""Sprachen der Bögen aus ``[sprachen.XX]`` in config.toml.

Das Paket kennt keine Sprache: Welche es gibt, wie ihre Monate heißen
und wie ihr Datum aussieht, legt der Anwender fest. Ein Eintrag hat
``monate`` (zwölf Texte, der erste Monat des Jahres zuerst) und
``datum``, ein Muster nur mit den Feldern ``{tag}``, ``{monat}`` und
``{jahr}``.
"""

import re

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
