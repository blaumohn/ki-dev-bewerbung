"""Anschreiben-Bögen: Plätze prüfen und das Anschreiben zusammensetzen.

Ein Bogen ist fester Text mit freien Plätzen ``{{frei.NAME}}``. Die KI
wählt einen Bogen und füllt seine Plätze; das Programm setzt zusammen.
Kontakt-Platzhalter wie ``{{kontakt.name}}`` bleiben stehen.
"""

import re

PLATZ = re.compile(r"\{\{frei\.([a-z0-9_]+)\}\}")
_FREI = re.compile(r"\{\{\s*frei\b[^{}]*\}\}")


def plaetze(bogen):
    """Namen der Plätze im Bogen, jeder einmal, in Reihenfolge."""
    return list(dict.fromkeys(PLATZ.findall(bogen)))


def bogen_pruefen(bogen, dateiname):
    """Jeder Platz im Bogen hat einen gültigen Namen; sonst ValueError."""
    for treffer in _FREI.finditer(bogen):
        if not PLATZ.fullmatch(treffer.group()):
            raise ValueError(
                f"{dateiname}: Platz {treffer.group()} ist ungültig; ein "
                "Platz heißt {{frei.NAME}}, NAME aus Kleinbuchstaben, "
                "Ziffern und Unterstrich."
            )


def befunde(boegen, anschreiben):
    """Wahl und Plätze prüfen; eine leere Liste heißt in Ordnung."""
    name, gefuellt = anschreiben["bogen"], anschreiben["plaetze"]
    if name is None:
        if gefuellt:
            fremd = ", ".join(gefuellt)
            return [f"Anschreiben: Ohne Bogen (null) gibt es keine Plätze; fremd: {fremd}."]
        return []
    if name not in boegen:
        bekannt = ", ".join(boegen)
        return [f"Anschreiben: Bogen {name} gibt es nicht; vorhanden: {bekannt}."]
    erwartet = plaetze(boegen[name])
    ergebnis = [
        f"Anschreiben: Platz {platz} im Bogen {name} ist nicht gefüllt."
        for platz in erwartet
        if platz not in gefuellt
    ]
    for platz, text in gefuellt.items():
        if platz not in erwartet:
            ergebnis.append(
                f"Anschreiben: Platz {platz} ist kein Platz des Bogens "
                f"{name}."
            )
        elif not text.strip():
            ergebnis.append(f"Anschreiben: Platz {platz} ist leer.")
        elif "{{" in text or "}}" in text:
            ergebnis.append(
                f"Anschreiben: Platz {platz} enthält doppelte geschweifte "
                "Klammern."
            )
    return ergebnis


def zusammensetzen(boegen, anschreiben):
    """Fertiger Text oder ``None`` ohne Bogen; prüft nicht.

    Ein Durchgang: Eingesetzter Text wird nicht noch einmal gelesen.
    """
    name = anschreiben["bogen"]
    if name is None:
        return None
    gefuellt = anschreiben["plaetze"]
    return PLATZ.sub(
        lambda treffer: gefuellt.get(treffer[1], treffer[0]), boegen[name]
    )
