"""Wortlaut bestätigter Antworten nach einem Hinweis; ohne Ein-/Ausgabe.

Das jüngste Wort des Menschen geht vor: Hat er nach seinen Antworten einen
Hinweis gegeben, gilt der Wortlaut des neuen Entwurfs. Der Schreiber nennt ihn
in ``reworded`` (Nummer der Antwort, Text), das Programm prüft ihn wörtlich am
Brief; nichts wird nach Ähnlichkeit zugeordnet. Jeder ersetzte Wortlaut bleibt
in ``former_wordings`` vermerkt, damit ihn keine Rolle wieder einsetzt.
"""

from .hint_text import PARAGRAPH_BREAK
from .quotes import normalized
from .sentence_changes import split_at_known
from .sentences import SENTENCE_ENDS, sentences


def rewording_problems(pre_answers, reworded, plaetze):
    """Je Fehler in ``reworded`` eine Meldung an den Schreiber."""
    problems, seen = [], set()
    for number, text in ((r["number"], r["text"]) for r in reworded):
        problem = _number_problem(pre_answers, number, number in seen)
        seen.add(number)
        if problem:
            problems.append(f"reworded: {problem}")
            continue
        parts = sentences(text)
        whole = _whole_sentences(plaetze, parts)
        problems += [
            f"reworded: Zu Antwort {number} steht dieser Satz nicht wörtlich "
            f"als ganzer Satz in einem Platz: {part}"
            for part in parts if part not in whole
        ]
    return problems


def settle_answers(pre_answers, reworded, plaetze):
    """Die Antworten, wie sie nach dem Entwurf ``plaetze`` gelten.

    Fehlt ein Satz einer bestätigten Antwort im Brief, ist ihr Wortlaut der
    aus ``reworded``, ohne diesen der Rest, der noch dasteht. Steht kein Satz
    mehr da, bleibt sie nur Angabe (``confirmed`` falsch). Ein Satz steht nur
    als ganzer im Brief, nicht als Teil eines längeren. ``reworded`` hat
    ``rewording_problems`` geprüft. Ein Eintrag ohne ``confirmed`` (ältere
    Bewerbung) ist nicht bestätigt und bleibt, wie er ist.
    """
    texts = {entry["number"]: entry["text"] for entry in reworded}
    return with_former(pre_answers, [
        _settled(entry, texts.get(number), plaetze)
        for number, entry in enumerate(pre_answers, 1)
    ])


def with_former(before, after):
    """``after``, je Eintrag mit dem ersetzten bestätigten Wortlaut.

    ``before`` sind dieselben Antworten vor der Änderung.
    """
    return [
        _with_replaced(old, new)
        for old, new in zip(before, after, strict=True)
    ]


def with_older(entry, texts):
    """``entry`` mit den noch älteren Wortlauten ``texts`` vorn.

    Nur eine bestätigte oder herabgestufte Antwort hat frühere Wortlaute.
    """
    former = entry.get("former_wordings", [])
    if not (_is_confirmed(entry) or former):
        return entry
    known = set(map(normalized, former))
    older = [text for text in texts if normalized(text) not in known]
    return _with_wordings(entry, [*older, *former])


def is_demoted(entry):
    """War die Antwort bestätigt und ist nach einem Hinweis nur noch Angabe?"""
    return bool(entry.get("former_wordings")) and not _is_confirmed(entry)


def former_texts(pre_answers):
    """Jeder frühere Wortlaut aus ``pre_answers``, Leerraum vereinheitlicht."""
    return {
        normalized(text) for entry in pre_answers
        for text in entry.get("former_wordings", [])
    }


def _number_problem(pre_answers, number, repeated):
    if number > len(pre_answers):
        return f"Antwort {number} gibt es nicht; vorhanden: {len(pre_answers)}."
    if repeated:
        return f"Antwort {number} steht doppelt; nenne jede einmal."
    if not _is_confirmed(pre_answers[number - 1]):
        return (
            f"Antwort {number} hat keinen bestätigten Wortlaut; nenne nur "
            "bestätigte Antworten."
        )
    return None


def _is_confirmed(entry):
    # Ältere Bewerbungen kennen das Feld nicht.
    return entry.get("confirmed", False)


def _settled(entry, text, plaetze):
    if not _is_confirmed(entry):
        return entry
    parts = sentences(entry["answer"])
    standing = _standing(parts, plaetze)
    if standing == parts:
        return entry
    if text is not None:
        return {**entry, "answer": text}
    if standing:
        return {**entry, "answer": " ".join(standing)}
    return {**entry, "confirmed": False}


def _standing(parts, plaetze):
    """Die Sätze aus ``parts``, die als ganze im Brief stehen.

    Endet eine Antwort ohne Satzzeichen, darf der Brief eines setzen.
    """
    spellings = {
        part: [part] if part.endswith(SENTENCE_ENDS)
        else [part, *(part + end for end in SENTENCE_ENDS)]
        for part in parts
    }
    whole = _whole_sentences(
        plaetze, [text for texts in spellings.values() for text in texts]
    )
    return [part for part in parts if not whole.isdisjoint(spellings[part])]


def _whole_sentences(plaetze, known):
    """Die ganzen Sätze der Plätze; ``known`` wie in ``split_at_known``.

    Auch jeder Absatz zählt für sich: Eine Anrede ohne Punkt gehört nicht zum
    ersten Satz danach.
    """
    return {
        sentence for text in plaetze.values()
        for part in (text, *PARAGRAPH_BREAK.split(text))
        for sentence in split_at_known(part, known)
    }


def _with_replaced(old, new):
    if not _is_confirmed(old) or (
        _is_confirmed(new)
        and normalized(old["answer"]) == normalized(new["answer"])
    ):
        return new
    return _with_wordings(
        new, [*old.get("former_wordings", []), old["answer"]]
    )


def _with_wordings(entry, wordings):
    """``entry`` mit ``wordings``, ohne Doppel und ohne den geltenden."""
    unique = {}
    for text in wordings:
        unique.setdefault(normalized(text), text)
    if _is_confirmed(entry):
        unique.pop(normalized(entry["answer"]), None)
    rest = {k: v for k, v in entry.items() if k != "former_wordings"}
    return {**rest, "former_wordings": [*unique.values()]} if unique else rest
