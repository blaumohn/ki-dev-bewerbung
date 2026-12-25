"""Jahreszahlen in den Plätzen des Briefs; ohne Ein- und Ausgabe."""

import re

_YEAR = re.compile(r"(?<!\d)(?:19|20)\d{2}(?!\d)")


def years(texts):
    """Jede vierstellige Zahl 19xx oder 20xx aus ``texts``, je einmal."""
    return {year for text in texts for year in _YEAR.findall(text)}
