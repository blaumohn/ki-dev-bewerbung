"""Sprache der Bewerbung und Datumsformen aus ``[sprachen.XX]``.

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
# und das Feld ``sprache`` nutzen sie. Das Muster steht auch in einem
# Antwortschema, das die Claude-CLI nach ECMA-262 prüft: kein ``\Z``. Dort
# heißt ``$`` ohne m-Flag das Textende; Pythons ``re.search`` lässt es auch
# vor einem letzten Zeilenumbruch gelten, den ``maxLength`` ausschließt.
SPRACHE_SCHEMA = {
    "type": "string", "pattern": rf"^{SPRACHE.pattern}$", "maxLength": 2,
    "description": "Sprache heißt wie ihr Sprachordner, zwei Kleinbuchstaben",
}
DATUMSFELDER = ("tag", "monat", "jahr")
_FELD = re.compile(r"\{(" + "|".join(DATUMSFELDER) + r")\}")


def laufsprache(bewerbung, gewaehlt, sprachen):
    """Die Sprache der Bewerbung; sie braucht eine Datumsform.

    ``sprache`` aus ``eingabe/bewerbung.json`` (``--sprache``) geht vor,
    sonst gilt ``gewaehlt``, die Antwort des Auswählers: die Sprache, in
    der die Stelle die Bewerbung erwartet.
    """
    sprache = (bewerbung or {}).get("sprache") or gewaehlt
    if sprache not in sprachen:
        raise ValueError(
            f"Sprache {sprache}: keine Datumsform; trage "
            f"[sprachen.{sprache}] in config.toml ein"
        )
    return sprache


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
