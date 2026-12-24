"""Befehl ``bestaetigen``: Aussagen einer Untersuchung nach Nummer
bestätigen; ohne KI.

``angaben/NNNN.yaml`` (aus ``untersuchen``) zählt seine Aussagen ab 1 in
Dateireihenfolge. Jede Nummer steht in genau einer der Listen
``--confirmed`` und ``--rejected``; das prüft dieselbe Funktion wie an der
Freigabe (``bewerbung_ops.confirmation.answer_problem``). Die bestätigten
gehen mit allen Feldern nach ``confirmed/untersuchung-NNNN.yaml``; so
gelten sie in jeder neuen Bewerbung, denn ``start`` kopiert alle
``confirmed/*.yaml``. Der Text ist der Schlüssel einer Aussage
(``confirmed_entries``): Steht er schon in ``confirmed/`` oder davor in
derselben Antwort, wird die Aussage nicht abgelegt, und der Befehl meldet
das je Nummer. Die Antwort steht danach in ``angaben/NNNN-antwort.yaml``
und sperrt einen zweiten Aufruf zur selben Untersuchung. Meldungen nennen
Nummern und Pfade, nie den Text einer Aussage: Er stammt aus privaten
Quellen.
"""

import os

from bewerbung_ops.confirmation import answer_problem
from bewerbung_ops.confirmed_entries import (
    CONFIRMED_SCHEMA,
    append_confirmed_entries,
    read_confirmed_dir,
)
from bewerbung_ops.entry_files import read_entries, write_entries

from .daten import NUMMER, StartFehler

SUBJECT = "Aussage(n)"
MISSING_HINT = "Jede Aussage steht in --confirmed oder in --rejected."


def confirm(orte, number, confirmed, rejected):
    """Exitcode 0, wenn Bestätigung und Antwort abgelegt sind.

    Hält vor jedem Schreiben, wenn es die Antwort schon gibt, die
    Untersuchung oder ``confirmed/`` nicht lesbar ist, die Untersuchung
    fehlt oder eine Nummer fehlt, doppelt steht oder unbekannt ist.
    """
    if not NUMMER.fullmatch(number):
        raise StartFehler(f"NNNN ist keine vierstellige Nummer: {number}")
    folder = orte.daten / "angaben"
    source, answer = folder / f"{number}.yaml", folder / f"{number}-antwort.yaml"
    if os.path.lexists(answer):
        raise StartFehler(
            f"Untersuchung {number} ist schon beantwortet: {answer}; "
            "nichts geschrieben"
        )
    entries = _statements(source)
    problem = answer_problem(
        confirmed, rejected, len(entries), subject=SUBJECT,
        names=("--confirmed", "--rejected"), missing_hint=MISSING_HINT,
    )
    if problem:
        raise StartFehler(f"{problem} Nichts geschrieben.")
    target = orte.confirmed / f"untersuchung-{number}.yaml"
    chosen, repeated = _split(
        entries, confirmed, _confirmed_texts(orte.confirmed),
    )
    _store(target, chosen, answer, confirmed, rejected)
    _report(target, chosen, repeated, answer)
    return 0


def _statements(source):
    """Die Aussagen der Untersuchung; fehlt die Datei, ist das ein Fehler."""
    if not os.path.lexists(source):
        raise StartFehler(f"Untersuchung fehlt: {source}")
    try:
        return read_entries(source, CONFIRMED_SCHEMA, "angaben")
    except ValueError as error:
        raise StartFehler(str(error)) from error


def _confirmed_texts(folder):
    """Die Texte aller ``confirmed/*.yaml``; ungültig ist ein Fehler."""
    try:
        texts, _details = read_confirmed_dir(folder, str(folder))
    except ValueError as error:
        raise StartFehler(f"{error}; nichts geschrieben") from error
    return set(texts)


def _split(entries, numbers, known):
    """(abzulegende Einträge, Nummern mit schon bestätigtem Text).

    Bekannt ist ein Text aus ``known`` oder einer kleineren Nummer
    derselben Antwort.
    """
    chosen, repeated, seen = [], [], set(known)
    for number in sorted(numbers):
        entry = entries[number - 1]
        if entry["text"] in seen:
            repeated.append(number)
        else:
            seen.add(entry["text"])
            chosen.append(entry)
    return chosen, repeated


def _report(target, chosen, repeated, answer):
    for number in repeated:
        print(f"Nummer {number}: gleicher Text schon bestätigt, nicht abgelegt")
    if chosen:
        print(f"Bestätigt und abgelegt ({len(chosen)}): {target}")
    if repeated:
        print(f"Bestätigt, nicht abgelegt ({len(repeated)})")
    if not chosen and not repeated:
        print("Keine Aussage bestätigt.")
    print(f"Antwort: {answer}", flush=True)


def _store(target, chosen, answer, confirmed, rejected):
    """Bestätigte Einträge anhängen, die Antwort zuletzt.

    Bricht es dazwischen ab, sperrt keine Antwort einen neuen Aufruf; ein
    neuer Aufruf meldet schon abgelegte Texte je Nummer.
    """
    if chosen:
        append_confirmed_entries(target, chosen)
    write_entries(answer, {"confirmed": confirmed, "rejected": rejected})
