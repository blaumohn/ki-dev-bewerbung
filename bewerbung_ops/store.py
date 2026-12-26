"""Entwurf und Hinweise unter ``ausgabe/`` ablegen; ohne KI.

Ein Entwurf besteht aus dem Vorschlag, dem Anschreiben und der
Lebenslauf-Fassung. Kontaktdaten stehen darin nur als Platzhalter wie
``{{kontakt.telefon}}``.
"""

from pathlib import Path

import yaml

from .reading import text_lesen

AUSGABE_ORDNER = "ausgabe"
VORSCHLAG_DATEI = "vorschlag.yaml"
LEBENSLAUF_DATEI = "lebenslauf.yaml"
ANSCHREIBEN_DATEI = "anschreiben.md"
EMAIL_DATEI = "email.md"
HINWEISE_DATEI = "hinweise.yaml"
RESTLISTE_DATEI = "restliste.yaml"
ABSTIMMUNG_DATEI = "abstimmung.md"


def anschreiben_schreiben(ordner, anschreiben):
    """``ausgabe/anschreiben.md`` schreiben; prüft nicht."""
    ausgabe = Path(ordner) / AUSGABE_ORDNER
    ausgabe.mkdir(parents=True, exist_ok=True)
    (ausgabe / ANSCHREIBEN_DATEI).write_text(anschreiben, encoding="utf-8")


def email_schreiben(ordner, text):
    """``ausgabe/email.md`` schreiben, bei ``None`` löschen; prüft nicht."""
    ausgabe = Path(ordner) / AUSGABE_ORDNER
    datei = ausgabe / EMAIL_DATEI
    if text is None:
        datei.unlink(missing_ok=True)
        return
    ausgabe.mkdir(parents=True, exist_ok=True)
    datei.write_text(text, encoding="utf-8")


def vorschlag_schreiben(ordner, vorschlag):
    """Nur ``ausgabe/vorschlag.yaml`` ersetzen; Brief und E-Mail bleiben."""
    ausgabe = Path(ordner) / AUSGABE_ORDNER
    ausgabe.mkdir(parents=True, exist_ok=True)
    daten = yaml.safe_dump(vorschlag, allow_unicode=True, sort_keys=False)
    (ausgabe / VORSCHLAG_DATEI).write_text(daten, encoding="utf-8")


def brief_texte(ordner):
    """Anschreiben und, falls es eine gibt, E-Mail unter ``ausgabe/``.

    Das Anschreiben muss vorliegen; ``email.md`` fehlt bei einer Bewerbung
    ohne E-Mail.
    """
    ausgabe = Path(ordner) / AUSGABE_ORDNER
    email = ausgabe / EMAIL_DATEI
    return [
        text_lesen(ausgabe / ANSCHREIBEN_DATEI),
        *([text_lesen(email)] if email.exists() else []),
    ]


def schreiben(ordner, vorschlag, anschreiben, lebenslauf):
    """Entwurf unter ``ordner/ausgabe`` ablegen; prüft nicht.

    Ohne Anschreiben (``None``) entfällt ``anschreiben.md``, auch die
    eines früheren Entwurfs. Eine alte ``email.md`` entfällt immer; die
    E-Mail schreibt erst die Ablage des Briefs neu.
    """
    ausgabe = Path(ordner) / AUSGABE_ORDNER
    ausgabe.mkdir(parents=True, exist_ok=True)
    for name, inhalt in (
        (VORSCHLAG_DATEI, vorschlag),
        (LEBENSLAUF_DATEI, lebenslauf),
    ):
        daten = yaml.safe_dump(inhalt, allow_unicode=True, sort_keys=False)
        (ausgabe / name).write_text(daten, encoding="utf-8")
    datei = ausgabe / ANSCHREIBEN_DATEI
    if anschreiben is None:
        datei.unlink(missing_ok=True)
    else:
        datei.write_text(anschreiben, encoding="utf-8")
    email_schreiben(ordner, None)


def restliste_schreiben(ordner, eintraege):
    """``ausgabe/restliste.yaml`` schreiben, ersetzt die frühere; prüft nicht."""
    ausgabe = Path(ordner) / AUSGABE_ORDNER
    ausgabe.mkdir(parents=True, exist_ok=True)
    daten = yaml.safe_dump(eintraege, allow_unicode=True, sort_keys=False)
    (ausgabe / RESTLISTE_DATEI).write_text(daten, encoding="utf-8")


def abstimmung_schreiben(ordner, text):
    """``ausgabe/abstimmung.md`` schreiben, ersetzt die frühere; prüft nicht."""
    ausgabe = Path(ordner) / AUSGABE_ORDNER
    ausgabe.mkdir(parents=True, exist_ok=True)
    (ausgabe / ABSTIMMUNG_DATEI).write_text(text, encoding="utf-8")


def hinweise_loeschen(ordner):
    """Hinweise eines früheren Laufs entfernen, auch eine Restdatei."""
    datei = Path(ordner) / AUSGABE_ORDNER / HINWEISE_DATEI
    datei.unlink(missing_ok=True)
    _hinweise_neu(datei).unlink(missing_ok=True)


def hinweise_lesen(ordner):
    """Alle bisherigen Hinweise, ältester zuerst; ohne Datei keine."""
    datei = Path(ordner) / AUSGABE_ORDNER / HINWEISE_DATEI
    return _hinweise_lesen(datei) if datei.exists() else []


def hinweise_merken(ordner, hinweis):
    """``hinweis`` an ``ausgabe/hinweise.yaml`` anhängen; alle Hinweise.

    Wiederholbar: Ist der letzte Eintrag schon dieser Hinweis, bleibt die
    Datei, wie sie ist. Geschrieben wird atomar über eine temporäre Datei.
    """
    ausgabe = Path(ordner) / AUSGABE_ORDNER
    ausgabe.mkdir(parents=True, exist_ok=True)
    datei = ausgabe / HINWEISE_DATEI
    gesammelt = hinweise_lesen(ordner)
    if gesammelt[-1:] == [hinweis]:
        return gesammelt
    gesammelt.append(hinweis)
    neu = _hinweise_neu(datei)
    try:
        neu.write_text(
            yaml.safe_dump(gesammelt, allow_unicode=True), encoding="utf-8"
        )
        neu.replace(datei)
    finally:
        # Nach einem Fehler bleibt sonst die halbe Datei liegen.
        neu.unlink(missing_ok=True)
    return gesammelt


def _hinweise_lesen(datei):
    """Bisherige Hinweise der Datei als Liste von Texten.

    Eine leere ``hinweise.yaml`` (auch nur Kommentare) heißt: noch keine
    Hinweise. Jeder andere Inhalt, der keine Liste von Texten ist,
    etwa eine Zuordnung, auch eine leere, bleibt ein Fehler.
    """
    gesammelt = yaml.safe_load(text_lesen(datei))
    if gesammelt is None:
        return []
    if not isinstance(gesammelt, list) or not all(
        isinstance(text, str) for text in gesammelt
    ):
        raise ValueError(f"{HINWEISE_DATEI}: keine Liste von Texten")
    return gesammelt


def _hinweise_neu(datei):
    """Temporäre Datei neben ``datei`` für das atomare Schreiben."""
    return datei.with_name(f".{datei.name}.neu")

