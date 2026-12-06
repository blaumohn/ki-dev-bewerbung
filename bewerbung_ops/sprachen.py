"""Sprachen der Bögen aus ``[sprachen.XX]`` in config.toml.

Das Paket kennt keine Sprache: Welche es gibt, wie ihre Monate heißen
und wie ihr Datum aussieht, legt der Anwender fest. Ein Eintrag hat
``monate`` (zwölf Texte, der erste Monat des Jahres zuerst) und
``datum``, ein Muster nur mit den Feldern ``{tag}``, ``{monat}`` und
``{jahr}``.
"""

import re

from .pruefung import SPRACHE

FELDER = ("monate", "datum")
_FELD = re.compile(r"\{(tag|monat|jahr)\}")


def sprachen_pruefen(sprachen):
    """Jeder Eintrag ist gültig; sonst ValueError mit Sprache und Feld."""
    if not isinstance(sprachen, dict):
        raise ValueError("sprachen: keine Tabelle")  # noqa: TRY004
    for sprache, eintrag in sprachen.items():
        if not SPRACHE.fullmatch(sprache):
            raise ValueError(
                f"sprachen.{sprache}: Eine Sprache heißt wie ihr "
                "Sprachordner, zwei Kleinbuchstaben."
            )
        _eintrag_pruefen(f"sprachen.{sprache}", eintrag)


def _eintrag_pruefen(name, eintrag):
    if not isinstance(eintrag, dict):
        raise ValueError(f"{name}: keine Tabelle")  # noqa: TRY004
    for feld in eintrag:
        if feld not in FELDER:
            raise ValueError(
                f"{name}.{feld}: unbekanntes Feld; erlaubt sind monate "
                "und datum."
            )
    for feld in FELDER:
        if feld not in eintrag:
            raise ValueError(f"{name}.{feld} fehlt.")
    monate = eintrag["monate"]
    if not (
        isinstance(monate, list) and len(monate) == 12
        and all(isinstance(m, str) and m.strip() for m in monate)
    ):
        raise ValueError(
            f"{name}.monate: genau zwölf nicht leere Texte, der erste "
            "Monat des Jahres zuerst."
        )
    if any("{" in m or "}" in m for m in monate):
        raise ValueError(
            f"{name}.monate: Ein Monat enthält keine geschweiften Klammern."
        )
    datum = eintrag["datum"]
    if not isinstance(datum, str) or not datum.strip():
        raise ValueError(f"{name}.datum: kein Text")
    rest = _FELD.sub("", datum)
    if "{" in rest or "}" in rest:
        raise ValueError(
            f"{name}.datum: Erlaubt sind nur die Felder {{tag}}, {{monat}} "
            "und {jahr}; andere geschweifte Klammern nicht."
        )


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
