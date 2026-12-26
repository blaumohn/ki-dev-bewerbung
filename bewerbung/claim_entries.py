"""Der Eingang der Aussagen: ``confirmed/``, ``angaben/`` und ``antworten/``.

Nur lesen und prüfen. Meldungen nennen Datei und Feldpfad, nie einen Wert.
"""

from dataclasses import dataclass, field

from bewerbung_ops.confirmed_entries import CONFIRMED_SCHEMA
from bewerbung_ops.entry_files import list_entry_files, read_entries
from bewerbung_ops.objects import CONFIRMED, OPEN, REJECTED
from bewerbung_ops.pre_questions import ANSWERS_SCHEMA

from .daten import NUMMER

ANSWER_SUFFIX = "-antwort"
_NUMBERS = {
    "type": "array", "description": "Liste erwartet",
    "items": {
        "type": "integer", "minimum": 1,
        "description": "ganze Zahl ab 1 erwartet",
    },
}
# Die Antwort zu einer Untersuchung, wie ``bestaetigen`` sie schreibt.
JUDGED_SCHEMA = {
    "type": "object", "description": "Objekt erwartet",
    "required": ["confirmed", "rejected"], "additionalProperties": False,
    "properties": {"confirmed": _NUMBERS, "rejected": _NUMBERS},
}


@dataclass(frozen=True)
class Entry:
    """Ein Eintrag des Eingangs; Pfade sind relativ zum Datenordner.

    ``details`` sind die freiwilligen Felder bestätigter Angaben, bei einer
    Antwort auf eine Vorabfrage ``frage`` und ``titel`` (der Bewerbung).
    """

    text: str
    status: str
    file: str
    # Die Datei, aus der ``status`` folgt.
    judged_in: str
    details: dict = field(default_factory=dict)


def read_inputs(data_folder):
    """Alle Einträge; Bestätigtes zuerst, denn seine Felder gehen vor."""
    return [
        *_confirmed(data_folder), *_statements(data_folder),
        *_answers(data_folder),
    ]


def _confirmed(data_folder):
    for path in list_entry_files(data_folder / "confirmed", "confirmed"):
        file = f"confirmed/{path.name}"
        for entry in read_entries(path, CONFIRMED_SCHEMA, "confirmed", file):
            yield _entry(entry, CONFIRMED, file, file)


def _statements(data_folder):
    """Aussagen aus ``angaben/NNNN.yaml``, abgelehnte nach der Antwort dazu."""
    paths = {
        path.stem: path
        for path in list_entry_files(data_folder / "angaben", "angaben")
    }
    for stem in paths:
        number = stem.removesuffix(ANSWER_SUFFIX)
        if NUMMER.fullmatch(number) and number not in paths:
            raise ValueError(f"angaben/{stem}.yaml: angaben/{number}.yaml fehlt")
    for number, path in paths.items():
        if not NUMMER.fullmatch(number):
            continue
        file, answer = (
            f"angaben/{name}.yaml" for name in (number, number + ANSWER_SUFFIX)
        )
        entries = read_entries(path, CONFIRMED_SCHEMA, "angaben", file)
        rejected = _rejected(
            paths.get(number + ANSWER_SUFFIX), answer, len(entries),
        )
        for position, entry in enumerate(entries, 1):
            if position in rejected:
                yield _entry(entry, REJECTED, file, answer)
            else:
                yield _entry(entry, OPEN, file, file)


def _rejected(path, file, count):
    """Die abgelehnten Nummern; ohne Antwort keine."""
    if path is None:
        return set()
    judged = read_entries(path, JUDGED_SCHEMA, "", file)
    for name, numbers in judged.items():
        for position, number in enumerate(numbers):
            if number > count:
                raise ValueError(
                    f"{file}: {name}.{position}: diese Nummer gibt es nicht"
                )
    return set(judged["rejected"])


def _answers(data_folder):
    for path in list_entry_files(data_folder / "antworten", "antworten"):
        file = f"antworten/{path.name}"
        for answer in read_entries(path, ANSWERS_SCHEMA, "antworten", file):
            details = {"frage": answer["question"]}
            if answer["title"] is not None:
                details["titel"] = answer["title"]
            text = answer.get("wording", answer["answer"])
            yield Entry(text, OPEN, file, file, details)


def _entry(entry, status, file, judged_in):
    details = {name: value for name, value in entry.items() if name != "text"}
    return Entry(entry["text"], status, file, judged_in, details)
