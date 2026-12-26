"""Hilfen der Tests zur Abstimmung: Fassungen, Lesungen, Halt, Entscheidung."""

import json

from ablauf_hilfen import VORLAGEN, _antwort
from blind_hilfen import OHNE_EINDRUCK
from test_pre_questions import EINWAND
from vorab_hilfen import _vorab_antwort

ABSTIMMUNG_TEXT = (VORLAGEN / "wording.txt").read_text("utf-8")
LESER_TEXT = (VORLAGEN / "wording-read.txt").read_text("utf-8")

STICHWORTE = "Stichworte: Cluster, lange betrieben."
FASSUNG = "Ich habe Cluster über lange Zeit betrieben."
ANDERE = "Ich halte Cluster auch nachts am Laufen."
ZWEITE_STICHWORTE = "Lücke: gelernt."
ZWEITE_FASSUNG = "Die Lücke habe ich zum Lernen genutzt."
ZWEITE_ANDERE = "Nach der Lücke bin ich fachlich weiter als davor."
ABSICHT = "Der Leser soll schließen: hat Ausdauer."
ANDERE_ABSICHT = "Der Leser soll schließen: übernimmt Verantwortung."
FEHLT = "Zeitraum des Betriebs"
# Beide stehen wörtlich in beispiele/fall/stelle.md.
ANFORDERUNG = "Mehrjährige Erfahrung mit Python"
AUFGABE = "Automatische Tests und die Auslieferung pflegen"


def _wording(
    number, *fassungen, absichten=(ABSICHT, ANDERE_ABSICHT),
    zitate=(ANFORDERUNG, AUFGABE),
):
    teile = zip(absichten, zitate, fassungen or (FASSUNG, ANDERE), strict=True)
    return {
        "number": number, "missing": FEHLT,
        "versions": [
            {"intent": i, "job_quote": q, "wording": w} for i, q, w in teile
        ],
    }


def _urteil(*wordings):
    return {"event": "done", "wordings": list(wordings)}


EINS = _urteil(_wording(1))
BEIDE = _urteil(_wording(2, ZWEITE_FASSUNG, ZWEITE_ANDERE), _wording(1))


def _gelesen(kennung, zitat, weiter=True, leser="A", unklar=()):
    return {
        "id": kennung, "conclusion": f"Schluss {leser} zu {kennung}.",
        "purpose": f"Zweck {leser} zu {kennung}.", "read_on": weiter,
        "quote": zitat, "unclear": list(unklar),
    }


def _lesung(*gelesen):
    return {"event": "done", "readings": list(gelesen)}


def _lesung_eins(erste=True, zweite=True, leser="A", nummer=1):
    """Lesung beider Fassungen aus ``_wording(nummer)``."""
    return _lesung(
        _gelesen(f"{nummer}a", "über lange Zeit", erste, leser),
        _gelesen(f"{nummer}b", "auch nachts", zweite, leser),
    )


def _lesung_beide(leser="A"):
    """Lesung der vier Fassungen aus ``BEIDE``."""
    return _lesung(
        *_lesung_eins(leser=leser)["readings"],
        _gelesen("2a", "zum Lernen", leser=leser),
        _gelesen("2b", "fachlich weiter", leser=leser),
    )


LESUNGEN = (_lesung_beide("A"), _lesung_beide("B"))


def _starte(fall, *urteile, lesungen=()):
    """Lauf bis zum Halt der Vorabfragen; ``urteile`` und ``lesungen`` für
    die Abstimmung."""
    vorab = [_vorab_antwort(fall.ordner, objection=EINWAND), *urteile]
    status = fall.starte(
        _antwort(), vorab=vorab, blind_reader=(*lesungen, *OHNE_EINDRUCK),
    )
    assert status["state"] == "pre_question"


def _stimme_ab(fall, *lesungen, urteile=(EINS,)):
    """Frage 1 mit eigenem Text beantwortet; der Stand danach."""
    _starte(fall, *urteile, lesungen=lesungen)
    return fall.beantworte_vorab({"number": 1, "text": STICHWORTE})


def _zum_zweiten_halt(fall, *urteile, lesungen=LESUNGEN):
    """Beide Fragen mit eigenem Text beantwortet."""
    _starte(fall, *(urteile or (BEIDE,)), lesungen=lesungen)
    status = fall.beantworte_vorab(
        {"number": 1, "text": STICHWORTE},
        {"number": 2, "text": ZWEITE_STICHWORTE},
    )
    assert (status["status"], status["state"]) == (
        "awaiting_input", "pre_wording",
    )


def _entscheide(fall, *antworten):
    return fall.rufe(
        "resume", "lauf", "--answer",
        json.dumps({"event": "answered", "answers": list(antworten)}),
    )


def _context(**inputs):
    return type("Context", (), {"inputs": inputs, "data": inputs})()
