"""E-Mail zur Bewerbung: Angaben gegen die Stelle prüfen, email.md bauen.

Die Angaben der KI sind eine Zuordnung mit ``kanal`` (``email`` oder
``ausgeschlossen``), ``fundstelle``, ``an``, ``stellentitel``,
``kennzahl``, ``betreff`` und ``text``. Kennzahl, Adresse und Titel
müssen wörtlich in der Stelle stehen; Folgen von Leerraum zählen dabei
als ein Leerzeichen. Nennt die Stelle keinen Titel, gilt der des
Menschen: aus ``--titel`` oder aus einer bestätigten Angabe. Eigene Kontaktdaten stehen im Text nur als
``{{kontakt.FELD}}``.
"""

import re

from .anschreiben import KONTAKT

AUSGESCHLOSSEN = "ausgeschlossen"
_KLAMMERN = re.compile(r"\{\{[^{}]*\}\}")
_ADRESSE = re.compile(r"[^@\s]*@[^@\s]*")
_LEERRAUM = re.compile(r"\s+")
_FOLDER_TITLE = re.compile(r"Bewerbung [0-9]{4}")
_FELDER = ("an", "stellentitel", "kennzahl", "betreff", "text")


def _eben(text):
    """Folgen von Leerraum als ein Leerzeichen."""
    return _LEERRAUM.sub(" ", text)


def _enthalten(wert, text):
    """``wert`` steht wörtlich in ``text``, Leerraum zusammengefasst."""
    return _eben(wert) in _eben(text)


def given_title(bewerbung):
    """Der Titel aus ``--titel`` oder ``None``.

    Ohne ``--titel`` schreibt der Startbefehl „Bewerbung NNNN“; das ist
    ein Name für den Ordner, kein Titel einer Stelle.
    """
    title = (bewerbung or {}).get("titel")
    if title is None or _FOLDER_TITLE.fullmatch(title):
        return None
    return title


def email_befunde(stelle, email, title_sources=()):
    """Angaben zur E-Mail prüfen; eine leere Liste heißt in Ordnung.

    ``title_sources`` sind Texte des Menschen, in denen der Stellentitel
    ebenso stehen darf wie in der Stelle.
    """
    if email["kanal"] == AUSGESCHLOSSEN:
        return _ausgeschlossen_befunde(stelle, email)
    ergebnis = []
    for feld in ("stellentitel", "betreff", "text"):
        if not (email[feld] or "").strip():
            ergebnis.append(f"E-Mail: {feld} ist leer.")
    titel, kennzahl, betreff = (
        email["stellentitel"] or "",
        email["kennzahl"],
        email["betreff"] or "",
    )
    if titel.strip():
        if not any(
            _enthalten(titel, text) for text in (stelle, *title_sources)
        ):
            ergebnis.append(
                f"E-Mail: Stellentitel {titel!r} steht nicht wörtlich in "
                "der Stelle und kommt nicht vom Menschen; nennt die Stelle "
                "keinen Titel, frage den Menschen danach."
            )
        if not _enthalten(titel, betreff):
            ergebnis.append(
                f"E-Mail: Der Betreff enthält den Stellentitel {titel!r} "
                "nicht."
            )
    if kennzahl is not None:
        if not _enthalten(kennzahl, stelle):
            ergebnis.append(
                f"E-Mail: Kennzahl {kennzahl!r} steht nicht wörtlich in der "
                "Stelle."
            )
        if not _enthalten(kennzahl, betreff):
            ergebnis.append(
                f"E-Mail: Der Betreff enthält die Kennzahl {kennzahl!r} "
                "nicht."
            )
    an = email["an"]
    if an is not None:
        if not _enthalten(an, stelle):
            ergebnis.append(
                f"E-Mail: Adresse {an!r} steht nicht wörtlich in der Stelle."
            )
        if not _ADRESSE.fullmatch(an):
            ergebnis.append(
                f"E-Mail: An {an!r} ist keine Adresse (genau ein @, kein "
                "Leerraum)."
            )
    for feld, wert in (("Betreff", betreff), ("An", an or "")):
        if "\n" in wert or "\r" in wert:
            ergebnis.append(f"E-Mail: {feld} ist mehrzeilig.")
        if "{{" in wert or "}}" in wert:
            ergebnis.append(
                f"E-Mail: {feld} enthält doppelte geschweifte Klammern."
            )
    ergebnis.extend(_text_befunde(email["text"] or ""))
    return ergebnis


def _ausgeschlossen_befunde(stelle, email):
    ergebnis = []
    fundstelle = email["fundstelle"] or ""
    if not fundstelle.strip():
        ergebnis.append(
            "E-Mail: Bei kanal ausgeschlossen fehlt die Fundstelle."
        )
    elif not _enthalten(fundstelle, stelle):
        ergebnis.append(
            f"E-Mail: Fundstelle {fundstelle!r} steht nicht wörtlich in der "
            "Stelle."
        )
    for feld in _FELDER:
        if email[feld] is not None:
            ergebnis.append(
                f"E-Mail: Bei kanal ausgeschlossen muss {feld} null sein."
            )
    return ergebnis


def _text_befunde(text):
    """Nur ``{{kontakt.FELD}}`` als Platzhalter, keine einzelne Klammer."""
    ergebnis = [
        f"E-Mail: Platzhalter {treffer.group()} im Text ist ungültig; "
        "es gilt nur {{kontakt.FELD}}."
        for treffer in _KLAMMERN.finditer(text)
        if not KONTAKT.fullmatch(treffer.group())
    ]
    # split statt sub: Die Reste sollen nicht zusammenwachsen.
    if any("{{" in rest or "}}" in rest for rest in _KLAMMERN.split(text)):
        ergebnis.append(
            "E-Mail: Der Text enthält doppelte geschweifte Klammern ohne "
            "Gegenstück."
        )
    return ergebnis


def email_text(email):
    """Inhalt von email.md oder ``None`` bei kanal ausgeschlossen; prüft
    nicht."""
    if email["kanal"] == AUSGESCHLOSSEN:
        return None
    return f"An: {email['an'] or ''}\nBetreff: {email['betreff']}\n\n{email['text']}"
