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
    blind_objections,
    blind_questions,
    decided_points,
    kept_objections,
)
from .block_teile import befundliste as _befundliste
from .email import AUSGESCHLOSSEN
from .letter_check_blocks import letter_notes, letter_questions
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


def _stelle(turn):
    return ["", "## Stelle", "", turn.data["stelle"]]


# Die Leitlinien je Zustand; der Korrektor bekommt die des Schreibers.
GUIDELINE_ROLES = {
    "auswahl": "auswaehler", "brief": "schreiber",
    "ueberarbeitung": "schreiber", "nachbesserung": "schreiber",
}


def _leitlinien(turn):
    """Leitlinien der Rolle: die des Pakets, dahinter die des Menschen.

    In ``auswahl`` ist die Sprache ohne ``--sprache`` noch offen: Dann
    stehen die Texte aller Sprachordner da, sonst nur der Text der
    Sprache der Bewerbung.
    """
    guidelines = turn.data["leitlinien"][GUIDELINE_ROLES[turn.state]]
    if turn.state == "auswahl":
        language_ = (turn.data.get("bewerbung") or {}).get("sprache")
    else:
        language_ = turn.data["sprache"]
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
    return zusammensetzen(data["vorlage"], anschreiben)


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
    """Nur der gewählte Bogen."""
    name = turn.data["bogen"]
    return ["", f"## Bogen {name}", "", turn.data["vorlage"][name]]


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


CLAIM_PLACES = {
    "brief": "Anschreiben oder E-Mail", "auswahl": "Belege oder Lebenslauf",
}


def _unsupported_claims(turn):
    """Jede unbelegte Aussage nummeriert, ihr Zitat eingerückt.

    Eingerückt wird jede Zeile des Zitats: Keine wird Überschrift.
    """
    zeilen = ["", "## Unbelegte Aussagen"]
    for nummer, aussage in enumerate(turn.data["unsupported"], 1):
        zeilen += ["", f"{nummer}. {CLAIM_PLACES[aussage['target']]}:", ""]
        zeilen += [f"    {zeile}" for zeile in aussage["quote"].splitlines()]
    return zeilen


def _confirmation_findings(turn):
    return _befundliste(
        "## Meldung zur letzten Antwort", turn.data.get("confirmation_findings")
    )


def _confirmed_claims(turn):
    """Angaben, die der Mensch bestätigt hat, jede eingerückt."""
    gefunden = turn.data["confirmed_claims"]
    if not gefunden:
        return []
    zeilen = [
        "", "## Vom Menschen bestätigte Angaben; sie gelten als belegt", "",
    ]
    for text in gefunden:
        eingerueckt = [f"    {zeile}" for zeile in text.splitlines()]
        zeilen += [*eingerueckt, ""]
    return zeilen[:-1]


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
    "unsupported_claims": _unsupported_claims,
    "confirmation_findings": _confirmation_findings,
    "confirmed_claims": _confirmed_claims,
    "questions": questions,
    "answer_findings": answer_findings,
    "answered_questions": answered_questions,
    "question_findings": question_findings,
    "hint_findings": _hint_findings,
    "letter_questions": letter_questions,
    "letter_notes": letter_notes,
    "blind_letter": blind_letter,
    "blind_questions": blind_questions,
    "blind_findings": blind_findings,
    "blind_notes": blind_notes,
    "blind_notice": blind_notice,
    "blind_objections": blind_objections,
    "decided_points": decided_points,
    "kept_objections": kept_objections,
    "freigabe_anschreiben": _freigabe_anschreiben,
    "freigabe_markdown": _freigabe_markdown,
    "job_title": job_title,
    "language": language,
    "resume_changes": resume_changes,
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
