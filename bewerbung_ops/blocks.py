"""Kontextblöcke des Pakets bewerbung für die Übergaben an die Rollen."""

import shlex
from pathlib import Path

import yaml

from .anschreiben import zusammensetzen
from .blind_blocks import (
    blind_findings,
    blind_letter,
    blind_notes,
    blind_notice,
    blind_questions,
    decided_points,
)
from .block_teile import befundliste as _befundliste
from .claim_blocks import (
    confirmation_findings,
    confirmed_claims,
    struck_claims,
    unsupported_claims,
)
from .email import AUSGESCHLOSSEN
from .findings_blocks import (
    confirmed_changes,
    letter_changes,
    missing_confirmed,
    open_findings,
)
from .letter_check_blocks import letter_questions
from .pre_question_blocks import (
    answers_to_tune,
    earlier_answers,
    pre_answer_findings,
    pre_answers,
    proposed_questions,
    suggestion_findings,
    wording_findings,
    wording_proposals,
)
from .previous import keeps_letter
from .question_blocks import (
    answer_findings,
    answered_questions,
    question_findings,
    questions,
)
from .reading import PAKETWURZEL
from .resume_blocks import job_title, language, resume_changes
from .selection_blocks import selection_files
from .translation import letter_sheets, sheet_language
from .translation_blocks import TRANSLATION_BLOCKS
from .wording_reads import reading_findings, texts_to_read


def _stelle(turn):
    return ["", "## Stelle", "", turn.data["stelle"]]


# Die Leitlinien je Zustand; der Korrektor bekommt die des Schreibers.
GUIDELINE_ROLES = {
    "auswahl": "auswaehler", "pre_questions": "auswaehler",
    "wording": "auswaehler",
    "brief": "schreiber",
    "ueberarbeitung": "schreiber", "nachbesserung": "schreiber",
}


def _leitlinien(turn):
    """Leitlinien der Rolle: die des Pakets, dahinter die des Menschen.

    In ``auswahl`` ist die Sprache ohne ``--sprache`` noch offen: Dann
    stehen die Texte aller Sprachordner da, sonst nur der Text der
    Sprache der Bewerbung. Ohne Text dieser Sprache gilt der der Sprache
    eines übersetzten Bogens; ohne übersetzten Bogen keiner.
    """
    guidelines = turn.data["leitlinien"][GUIDELINE_ROLES[turn.state]]
    if turn.state == "auswahl":
        language_ = (turn.data.get("bewerbung") or {}).get("sprache")
    else:
        language_ = turn.data["sprache"]
        if language_ not in guidelines["sprachen"]:
            language_ = (
                sheet_language(turn.data.get("translation")) or language_
            )
    lines = ["", "## Leitlinien", "", guidelines["paket"].strip()]
    for folder, text in guidelines["sprachen"].items():
        if language_ in (None, folder):
            lines += [
                "", f"### Leitlinien des Menschen ({folder})", "",
                text.strip(),
            ]
    return lines


KEIN_ANSCHREIBEN = "kein Anschreiben (Bogen null)"


def _gebautes_anschreiben(data):
    """Das Anschreiben aus gewähltem Bogen und Plätzen, ohne Bausteine.

    Mit Bogen hat der Zustand ``brief`` die Plätze geliefert (die Antwort
    verlangt sie); fehlen sie, ist das ein Fehler und kein leerer Brief.
    """
    name = data["bogen"]
    if name is None:
        return KEIN_ANSCHREIBEN
    anschreiben = {"bogen": name, "plaetze": data["plaetze"]}
    boegen = letter_sheets(data["vorlage"], data.get("translation"))
    return zusammensetzen(boegen, anschreiben)


def _als_yaml(daten):
    return yaml.safe_dump(daten, allow_unicode=True, sort_keys=False)


def _auswahl_befunde(turn):
    return _befundliste(
        "## Befunde zur letzten Auswahl", turn.data.get("auswahl_befunde")
    )


def _gleicher_bogen(turn):
    """Der letzte Brief gehört zum gewählten Bogen.

    Wählt die Auswahl nach einem Befund der Prüfung einen anderen Bogen,
    schreibt der Schreiber frisch: ohne Befunde zum letzten Brief und
    ohne seine Plätze, auch wenn Hinweise vorliegen. Anders, wenn der
    Lauf seinen Brief behält (``_behaelt_den_brief``).
    """
    return turn.data.get("brief_bogen") == turn.data["bogen"]


def _behaelt_den_brief(turn):
    return keeps_letter(turn.data.get("previous"), turn.data.get("hinweise"))


def _brief_befunde(turn):
    if not (_behaelt_den_brief(turn) or _gleicher_bogen(turn)):
        return []
    return _befundliste(
        "## Befunde zum letzten Brief", turn.data.get("brief_befunde")
    )


def _letzte_auswahl(turn):
    """Die letzte Antwort der Auswahl: nach einem Hinweis, nur prüfend."""
    if not (turn.data.get("hinweise") or _behaelt_den_brief(turn)):
        return []
    kopf = "## Deine letzte Auswahl:"
    return [
        "", f"{kopf} vorschlag", "", _als_yaml(turn.data["vorschlag"]),
        "", f"{kopf} bogen", "", _als_yaml(turn.data["bogen"]),
        "", f"{kopf} lebenslauf", "", _als_yaml(turn.data["lebenslauf"]),
    ]


def _bogen(turn):
    """Nur der gewählte Bogen, übersetzt, wenn der Lauf ihn übersetzt hat."""
    name = turn.data["bogen"]
    boegen = letter_sheets(turn.data["vorlage"], turn.data.get("translation"))
    return ["", f"## Bogen {name}", "", boegen[name]]


def _belege(turn):
    return [
        "", "## Belege", "",
        _als_yaml(turn.data["vorschlag"]["aussagen"]),
    ]


def _fassung(turn):
    """Die gebaute Fassung, wie sie unter ``ausgabe/`` liegt."""
    return [
        "", "## Lebenslauf (gebaute Fassung)", "",
        _als_yaml(turn.data["fassung"]),
    ]


def _letzter_sichtbar(turn):
    """Der letzte Brief ist sichtbar, nach einem Befund oder Hinweis.

    Behält der Lauf seinen Brief (``keeps_letter``), sieht ihn der
    Schreiber immer, auch zu einem anderen Bogen, samt Befunden. Sonst: Nach einem Befund
    zum Brief nur zum gleichen Bogen, auch wenn Hinweise vorliegen: Wählt
    die Auswahl im Mischfall einen anderen Bogen, schreibt der Schreiber
    frisch. Nach einem Hinweis ohne solchen Befund auch zu einem anderen
    Bogen.
    """
    if _behaelt_den_brief(turn):
        return True
    if turn.data.get("brief_befunde"):
        return _gleicher_bogen(turn)
    return bool(turn.data.get("hinweise"))


def _letzter_brief(turn):
    """Die Plätze des letzten Briefs, wenn er sichtbar ist."""
    plaetze = turn.data.get("plaetze")
    if not plaetze or not _letzter_sichtbar(turn):
        return []
    return ["", "## Dein letzter Brief: plaetze", "", _als_yaml(plaetze)]


ZUSTAND_BRIEF = "brief"


def _email(turn):
    """Die geltende E-Mail des Briefs als YAML.

    In einer Korrekturrunde immer; im Zustand ``brief`` nur, wenn der
    letzte Brief sichtbar ist, wie dort seine Plätze.
    """
    email = turn.data.get("email")
    if email is None:
        return []
    if turn.state == ZUSTAND_BRIEF and not _letzter_sichtbar(turn):
        return []
    return ["", "## E-Mail des Briefs: email", "", _als_yaml(email)]


def _plaetze(turn):
    """Die gefüllten Plätze des Briefs, wie sie gerade gelten."""
    return [
        "", "## Plätze des Briefs", "", _als_yaml(turn.data["plaetze"]),
    ]


def _ersetzung_befunde(turn):
    return _befundliste(
        "## Befunde zu deinen letzten Ersetzungen",
        turn.data.get("ersetzung_befunde"),
    )


def _ergebnis(turn):
    """Belege, freie Texte, E-Mail und Anschreiben für den Prüfer.

    Den Abschnitt E-Mail gibt es nur mit Bogen: Ohne Bogen kann aus
    einem früheren Durchgang noch eine E-Mail in den Laufdaten stehen.
    Er steht vor dem Anschreiben, das so den Schluss bildet.
    """
    zeilen = [
        "", "## Belege", "",
        _als_yaml(turn.data["vorschlag"]["aussagen"]),
        "", "## Freie Texte", "", _als_yaml(turn.data["lebenslauf"]["frei"]),
    ]
    email = turn.data.get("email")
    if turn.data["bogen"] is not None and email is not None:
        zeilen += ["", "## E-Mail", "", _als_yaml(email)]
    zeilen += ["", "## Anschreiben", "", _gebautes_anschreiben(turn.data)]
    return zeilen


HINWEISREGELN = """\
Überarbeite deine letzte Antwort nach den Hinweisen unten. Alle
gelten weiter; widersprechen sie sich, gilt der neueste, er steht
zuletzt. Ein Hinweis belegt nichts: Jede Tatsache über die Person muss
weiter belegt sein. Verlangt ein Hinweis
Kontaktdaten, lass die Platzhalter trotzdem stehen."""


def _hinweis(turn):
    """Jeder Hinweis eingerückt: Keine seiner Zeilen wird Überschrift."""
    gefunden = turn.data.get("hinweise")
    if not gefunden:
        return []
    zeilen = ["", "## Hinweis des Menschen", "", HINWEISREGELN]
    for nummer, hinweis in enumerate(gefunden, 1):
        zeilen += ["", f"Hinweis {nummer}:", ""]
        zeilen += [f"    {zeile}" for zeile in hinweis.splitlines()]
    return zeilen


def _hint_findings(turn):
    """Meldung zur letzten Antwort, ein Block vor den Zeilen der Freigabe."""
    gefunden = _befundliste(
        "## Meldung zur letzten Antwort", turn.data.get("hint_findings")
    )
    return [*gefunden, ""] if gefunden else []


def _freigabe_anschreiben(turn):
    """Zeile zum Anschreiben in der Freigabe-Meldung."""
    name = turn.data["bogen"]
    if name is None:
        zeile = (
            "Diesmal gibt es kein Anschreiben: Die Auswahl hat keinen "
            "Bogen gewählt (null)."
        )
        return [zeile, KEINE_EMAIL_OHNE_ANSCHREIBEN]
    return [
        f"Das Anschreiben ist aus dem Bogen {name} gebaut.",
        _freigabe_email(turn.data.get("email")),
    ]


KEINE_EMAIL_OHNE_ANSCHREIBEN = "Keine E-Mail: Es gibt kein Anschreiben."
KEINE_EMAIL_AUSGESCHLOSSEN = "Keine E-Mail: Die Stelle schließt sie aus."
EMAIL_ABGELEGT = "Die E-Mail liegt in ausgabe/email.md."


def _freigabe_email(email):
    """Zeile zur E-Mail, wenn es einen Bogen gibt."""
    if email is not None and email["kanal"] == AUSGESCHLOSSEN:
        return KEINE_EMAIL_AUSGESCHLOSSEN
    return EMAIL_ABGELEGT


def _freigabe_markdown(_turn):
    """Befehl, der den Lebenslauf dieser Bewerbung als Markdown zeigt.

    ki-dev rendert die Übergabe im Arbeitsordner aus dem Profil (wie es
    auch die Ablauffunktionen dort aufruft); der Befehl wechselt in die
    Paketwurzel und läuft so ohne Installation.
    """
    lebenslauf = Path.cwd() / "ausgabe" / "lebenslauf.yaml"
    befehl = (
        f"(cd {shlex.quote(str(PAKETWURZEL))} && python -m bewerbung "
        f"markdown {shlex.quote(str(lebenslauf))})"
    )
    return [
        "",
        (
            "Den Lebenslauf als Markdown zeigt (Sprache mit --sprache, "
            "etwa --sprache en; ohne gilt default):"
        ),
        "",
        befehl,
    ]


BLOCKS = {
    "stelle": _stelle,
    "leitlinien": _leitlinien,
    "selection_files": selection_files,
    "auswahl_befunde": _auswahl_befunde,
    "letzte_auswahl": _letzte_auswahl,
    "bogen": _bogen,
    "belege": _belege,
    "fassung": _fassung,
    "brief_befunde": _brief_befunde,
    "letzter_brief": _letzter_brief,
    "plaetze": _plaetze,
    "email": _email,
    "ersetzung_befunde": _ersetzung_befunde,
    "ergebnis": _ergebnis,
    "hinweis": _hinweis,
    "unsupported_claims": unsupported_claims,
    "struck_claims": struck_claims,
    "confirmation_findings": confirmation_findings,
    "confirmed_claims": confirmed_claims,
    "questions": questions,
    "answer_findings": answer_findings,
    "answered_questions": answered_questions,
    "question_findings": question_findings,
    "hint_findings": _hint_findings,
    "letter_questions": letter_questions,
    "blind_letter": blind_letter,
    "blind_questions": blind_questions,
    "blind_findings": blind_findings,
    "blind_notes": blind_notes,
    "blind_notice": blind_notice,
    "decided_points": decided_points,
    "open_findings": open_findings,
    "missing_confirmed": missing_confirmed,
    "letter_changes": letter_changes,
    "confirmed_changes": confirmed_changes,
    "freigabe_anschreiben": _freigabe_anschreiben,
    "freigabe_markdown": _freigabe_markdown,
    "job_title": job_title,
    "language": language,
    "resume_changes": resume_changes,
    "earlier_answers": earlier_answers,
    "suggestion_findings": suggestion_findings,
    "proposed_questions": proposed_questions,
    "pre_answer_findings": pre_answer_findings,
    "pre_answers": pre_answers,
    "answers_to_tune": answers_to_tune,
    "wording_findings": wording_findings,
    "wording_proposals": wording_proposals,
    "texts_to_read": texts_to_read,
    "reading_findings": reading_findings,
    **TRANSLATION_BLOCKS,
}


def __getattr__(name):
    """``PLUG`` erst bei Bedarf: Die Ablauffunktionen laufen ohne ki_dev."""
    if name != "PLUG":
        raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
    from ki_dev.ops.context.blocks import FIELDS
    from ki_dev.runner.turns import Plug

    global PLUG
    PLUG = Plug(FIELDS, BLOCKS)
    return PLUG
