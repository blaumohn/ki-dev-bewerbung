"""Start ab einer früheren Bewerbung: ``eingabe/previous.json`` prüfen, ablegen.

Die Datei hat die Form der Antworten von Auswahl und Brief (``vorschlag``,
``bogen``, ``lebenslauf``, ``sprache``, ``plaetze``, ``email``) und dazu den
``hinweis`` des Menschen; ``select`` schickt sie zuerst an den Auswähler.
``pre_answers`` sind die Antworten auf die Vorabfragen im Wortlaut am Ende
des früheren Laufs; ältere Bewerbungen haben keine.
``earlier_hints`` sind die Hinweise des Menschen zur früheren Bewerbung samt
denen, die sie selbst übernommen hat. Sie schützen nur Sätze, die noch im Brief
stehen (``hint_text``): Sie sind weder Anweisung noch Beleg und lösen keinen
neuen Entwurf aus. Darum stehen sie nicht in ``hinweise``.
``rejected_claims`` sind die abgelehnten Wortlaute, die in den übernommenen
Antworten noch stehen; Auswähler und Schreiber sehen sie als nicht zu
übernehmen (``claim_blocks``).
Mit ``entry`` gibt es weder Hinweis noch neuen Entwurf: Der Lauf prüft nur.
``entry.number`` ist die Nummer der früheren Bewerbung. ``entry.letter`` ist
der von Hand geänderte Brief aus ``entry.file``; der Startbefehl hat seine
Plätze schon nach ``plaetze`` übernommen.
Die Teilschemata der Antworten stehen einmal in ``bewerbung.toml`` und werden
von dort gelesen; hier kommen nur ``bogen`` (ohne Anschreiben gibt es nichts
zu überarbeiten), ``hinweis`` und ``entry`` dazu, die Form von
``pre_answers`` aus ``pre_questions``.
"""

import tomllib
from functools import cache
from pathlib import Path

from .confirmation import extend_claims
from .pre_questions import PRE_ANSWERS_SCHEMA
from .quotes import normalized
from .resume_changes import CONFIRMED
from .reworded_answers import with_older
from .store import hinweise_lesen, hinweise_merken
from .validierung import pruefen

ABLAUFDATEI = Path(__file__).resolve().parent.parent / "bewerbung.toml"

_BOGEN = {
    "type": "string", "minLength": 1,
    "description": "Bogen erwartet; ohne Anschreiben (null) gibt es nichts "
                   "zu überarbeiten",
}

# Wie hinweis in der Antwort der Freigabe.
_HINWEIS = {
    "type": "string", "minLength": 1, "maxLength": 2000, "pattern": r"\S",
    "description": "nicht leerer Text bis 2000 Zeichen erwartet",
}


_TEXT = {
    "type": "string", "pattern": r"\S",
    "description": "nicht leerer Text erwartet",
}

EARLIER_HINTS_SCHEMA = {
    "type": "array", "description": "Liste erwartet", "items": _TEXT,
}

_ENTRY = {
    "type": "object",
    "description": "Objekt erwartet, letter und file nur zusammen",
    "required": ["number"], "additionalProperties": False,
    "dependentRequired": {"letter": ["file"], "file": ["letter"]},
    "properties": {"number": _TEXT, "letter": _TEXT, "file": _TEXT},
}

# Ohne entry ist der Hinweis Pflicht; mit entry gibt es weder ihn noch select.
_HINWEIS_ODER_ENTRY = {
    "if": {"required": ["entry"]},
    "then": {
        "not": {"anyOf": [{"required": ["hinweis"]}, {"required": ["select"]}]},
        "description": "entry schließt hinweis und select aus",
    },
    "else": {"required": ["hinweis"]},
}

_ANTWORTFELDER = (
    "vorschlag", "bogen", "lebenslauf", "sprache", "plaetze", "email",
)


def previous_pruefen(daten):
    """``daten`` erfüllen den Vertrag von ``previous.json``.

    Sonst ``ValueError`` mit Feldpfaden, ohne Werte.
    """
    pruefen(_vertrag(), daten)


def load_previous(context):
    """Die frühere Bewerbung als letzte Antwort von Auswahl und Brief ablegen.

    Gibt ``vorschlag``, ``bogen``, ``lebenslauf``, ``sprache``, ``plaetze``
    und ``email`` unverändert weiter; die Ablage prüft sie danach gegen die jetzigen
    Lebenslauf-Daten. Der Hinweis kommt wie bei ``merken`` an
    ``ausgabe/hinweise.yaml``; ``hinweise`` sind alle Hinweise der Datei.
    Das Ereignis ist ``select`` mit ``select`` in der Datei, sonst ``done``.
    Mit ``entry`` ist es ``check_only``; der vorhandene Brief bleibt
    (``keeps_letter``).

    ``pre_answers`` sind die der früheren Bewerbung, ohne welche leer; ein
    Eintrag ohne ``confirmed`` gilt als nicht bestätigter Wortlaut. Wie
    nach den Vorabfragen gelten sie als bestätigte Angaben
    (``confirmed_claims``), dazu der alte Wortlaut, den die Auswahl noch
    belegt (``_cited_old_wordings``); an seiner Antwort steht er vorn in
    ``former_wordings``. ``earlier_hints`` sind die Hinweise zur
    früheren Bewerbung, ohne welche leer. Ein ``hinweis`` ist jünger als die
    übernommenen Antworten (``hint_after_answers``).
    """
    data = context.inputs
    previous = data["previous"]
    pre_answers = [
        {"confirmed": False, **entry}
        for entry in previous.get("pre_answers", [])
    ]
    cited = _cited_old_wordings(
        previous["lebenslauf"], pre_answers, data["earlier_answers"]
    )
    antworten = {
        **{name: previous[name] for name in _ANTWORTFELDER},
        "pre_answers": [
            with_older(entry, [
                text for asked, text in cited if asked == _asked(entry)
            ])
            for entry in pre_answers
        ],
        "earlier_hints": previous.get("earlier_hints", []),
        "confirmed_claims": extend_claims(data["confirmed_claims"], [
            *(e["answer"] for e in pre_answers if e["answer"] is not None),
            *(text for _, text in cited),
        ]),
    }
    if "entry" not in previous:
        return {
            **antworten,
            "hinweise": hinweise_merken(context.workdir, previous["hinweis"]),
            "hint_after_answers": True,
            "event": "select" if previous.get("select") else "done",
        }
    return {
        **antworten,
        "hinweise": hinweise_lesen(context.workdir),
        "hint_after_answers": False,
        "event": "check_only",
    }


def _cited_old_wordings(lebenslauf, pre_answers, earlier_answers):
    """Je abgelegtem Wortlaut, den ``lebenslauf`` belegt, Frage und Text.

    Hat eine Korrektur einen bestätigten Satz geändert, nennt
    ``pre_answers`` den neuen Wortlaut, ein Beleg ``bestaetigt`` der Auswahl
    aber noch den alten. Er gilt nur, wenn er unter ``antworten/`` als
    Antwort auf dieselbe Frage steht.
    """
    asked = set(map(_asked, pre_answers))
    cited = {
        normalized(str(evidence["wert"]))
        for change in lebenslauf.get("aenderungen") or []
        for evidence in change["belege"] if evidence["beleg"] == CONFIRMED
    }
    stored = [
        (_asked(entry), entry.get("wording", entry["answer"]))
        for entry in earlier_answers if _asked(entry) in asked
    ]
    return [(key, text) for key, text in stored if normalized(text) in cited]


def _asked(entry):
    """Art und Frage; daran gehört eine abgelegte Antwort zu einer im Lauf."""
    return entry["kind"], entry["question"]


def keeps_letter(previous, hinweise):
    """Der Lauf prüft nur, und kein Hinweis verlangt einen neuen Brief.

    Dann ersetzt kein Entwurf den vorhandenen Brief unbesehen.
    """
    return previous is not None and "entry" in previous and not hinweise


def check_letter_sheet(daten):
    """Ein nur prüfender Lauf lässt seinen Brief nicht stillschweigend fallen.

    Ohne Bogen gäbe es keinen Brief: ``ValueError`` hält den Lauf beim
    Menschen.
    """
    if daten["bogen"] is None and keeps_letter(
        daten["previous"], daten["hinweise"]
    ):
        raise ValueError(_no_sheet_message(daten["previous"]["entry"]))


def _no_sheet_message(entry):
    """Meldung zum Halt mit dem Weg zurück zur früheren Bewerbung."""
    meldung = (
        "Der Auswähler wählt keinen Bogen; der vorhandene Brief entfiele. "
        "Der Lauf prüft nur und hält deshalb an. Soll der Brief neu "
        f"entstehen oder entfallen: revise {entry['number']} --hinweis \"…\""
    )
    if "file" in entry:
        meldung += f"\nDer Text aus --brief steht in {entry['file']}"
    return meldung


def event_after_selection(daten):
    """Ob der Brief entfällt, bleibt oder der Schreiber ihn schreibt.

    Er bleibt nur zum selben Bogen und ohne offene Befunde zum Brief.
    """
    if daten["bogen"] is None:
        return "ohne_brief"
    bleibt = (
        keeps_letter(daten["previous"], daten["hinweise"])
        and daten["bogen"] == daten["brief_bogen"]
        and not daten["brief_befunde"]
    )
    return "keep_letter" if bleibt else "done"


@cache
def _vertrag():
    """Schema der Datei; die Formen der Antworten stammen aus dem Ablauf."""
    ablauf = tomllib.loads(ABLAUFDATEI.read_text("utf-8"))
    schemata = {
        zustand["id"]: zustand["answer_schema"]["properties"]
        for zustand in ablauf["state"] if zustand["id"] in ("auswahl", "brief")
    }
    eigenschaften = {
        "vorschlag": schemata["auswahl"]["vorschlag"],
        "bogen": _BOGEN,
        "lebenslauf": schemata["auswahl"]["lebenslauf"],
        "plaetze": schemata["brief"]["plaetze"],
        "email": schemata["brief"]["email"],
        "hinweis": _HINWEIS,
        "sprache": schemata["auswahl"]["sprache"],
    }
    freiwillig = {
        "select": {"type": "boolean", "description": "true oder false erwartet"},
        "entry": _ENTRY,
        "pre_answers": PRE_ANSWERS_SCHEMA,
        "earlier_hints": EARLIER_HINTS_SCHEMA,
        "rejected_claims": {
            "type": "array", "description": "Liste erwartet", "items": _TEXT,
        },
    }
    return {
        "type": "object", "description": "Objekt erwartet",
        "required": [name for name in eigenschaften if name != "hinweis"],
        "additionalProperties": False,
        "properties": {**eigenschaften, **freiwillig},
        **_HINWEIS_ODER_ENTRY,
    }
