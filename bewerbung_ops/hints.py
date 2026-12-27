"""Den Hinweis des Menschen an der Freigabe ablegen; ohne KI."""

from .letter_check import letter_check_reset
from .store import hinweise_lesen, hinweise_merken


def merken(context):
    """Neuen Hinweis an ``ausgabe/hinweise.yaml`` anhängen.

    Liefert alle Hinweise der Datei, ältester zuerst. Er ist jünger als die
    Antworten auf die Vorabfragen (``hint_after_answers``).
    """
    gesammelt = hinweise_merken(context.workdir, context.inputs["hinweis"])
    return {
        "hinweise": gesammelt, "hint_findings": [],
        "hint_after_answers": True,
    }


KEIN_BRIEF_HINWEIS = (
    "brief_aendern: Es gibt kein Anschreiben, der Hinweis wurde nicht "
    "abgelegt. Mit aendern geht der Hinweis an die Auswahl."
)


def remember_letter_hint(context):
    """Hinweis nur zum Brief ablegen, ohne die Auswahl zu wiederholen.

    Mit Bogen legt es den Hinweis wie ``merken`` ab, gibt alle Hinweise
    weiter und setzt den Zähler der Korrekturrunden auf 0: Er beginnt
    sonst nur mit einer Auswahl neu, ebenso der Zähler der Fragenliste
    zum Brief (Ereignis ``gemerkt``). Bis zur nächsten Auswahl streicht
    eine Korrektur nach Einwänden und Alarmen dann keinen Satz ersatzlos
    (``after_letter_hint``), und wie nach ``merken`` ist ``hint_after_answers``
    wahr. Ohne Bogen gibt es keinen Brief zu ändern: Es legt nichts ab, lässt
    ``runde``, ``hint_after_answers`` und ``hinweise`` unverändert (die
    Hinweise stehen in der Datei, auch wenn die Laufdaten noch keine haben)
    und meldet in ``hint_findings`` (Ereignis ``no_letter``).
    """
    daten = context.inputs
    if daten["bogen"] is None:
        return {
            "event": "no_letter", "hinweise": hinweise_lesen(context.workdir),
            "runde": daten["runde"], "hint_findings": [KEIN_BRIEF_HINWEIS],
            "hint_after_answers": daten["hint_after_answers"],
            **letter_check_reset(daten["letter_changes"]),
        }
    gesammelt = hinweise_merken(context.workdir, daten["hinweis"])
    return {
        "event": "gemerkt", "hinweise": gesammelt, "runde": 0,
        "hint_findings": [], **letter_check_reset(daten["letter_changes"]),
        "after_letter_hint": True, "hint_after_answers": True,
    }
