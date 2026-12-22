"""Unbelegte Aussagen: Bestätigung an der Freigabe und Ablage; ohne KI.

Der Prüfer meldet unbelegte Aussagen. Bei ``freigeben`` beantwortet der
Mensch jede: ``confirmed`` nennt die bestätigten, ``rejected`` die nicht
bestätigten Nummern. Gestrichen wird nur, was in ``rejected`` steht. Steht
ihr Zitat in genau einer Aussage des Vorschlags, wird deren Text zum
belegten Wert; steht es auch im Brief, passt der Korrektor ihn an, sonst
prüft der Prüfer gleich neu (``strike_to_evidence``). Sonst geht sie als
Befund an die Rolle, die sie geschrieben hat. Jeder Streichbefund nennt
die Quelle, wie die Freigabe sie zeigt (``claim_sources.source_text``).
Bei ``aendern`` und ``brief_aendern`` bleibt eine nicht bestätigte
Aussage offen.
Bestätigte Texte liegen in der Datei, die ``eingabe/ablauf.json`` als
``confirmed_file`` nennt; die Dateien früherer Bewerbungen liest
``read_confirmed_dir``.
"""

from pathlib import Path

from .claim_sources import source_of, source_text
from .entry_files import read_entries, read_entry_dir, write_entries
from .findings import REVIEWER, sent
from .quotes import normalized
from .routing import route
from .store import brief_texte, vorschlag_schreiben

CONFIRMED_SCHEMA = {
    "type": "array", "description": "Liste erwartet",
    "items": {
        "type": "object", "description": "Objekt erwartet",
        "required": ["text"], "additionalProperties": False,
        "properties": {"text": {
            "type": "string", "minLength": 1,
            "description": "nicht leerer Text erwartet",
        }},
    },
}


def release(context):
    """``freigeben``: Bestätigte ablegen, nur die nicht bestätigten streichen.

    Bei offenen Aussagen steht jede Nummer in genau einer der Listen
    ``confirmed`` und ``rejected``; fehlt eine Liste oder Nummer, steht eine
    doppelt oder stimmt eine nicht, ist das Ereignis ``unclear``, und
    nichts wird geschrieben oder gestrichen. Hat ``strike_to_evidence`` einen neuen
    Vorschlag, liegt er unter ``ausgabe/vorschlag.yaml``. Gibt es dazu
    Befunde zum Brief, gehen sie an den Korrektor (``nachbessern``, zählt
    eine Runde); sonst prüft der Prüfer gleich neu (``recheck``, keine
    Runde). ``struck_claims`` nennt die gestrichenen Aussagen mit ihren
    Orten für den nächsten Prüfer, auch ohne Korrektor; bei ``unclear``
    bleibt es unverändert. Ohne neuen Vorschlag leitet ``route`` die Streichungen wie
    Befunde des Prüfers; die zur Auswahl beginnen mit der nächsten Auswahl
    neu. Bleibt keine Aussage offen, ist das Ereignis ``ok``. Die Befunde
    zum Brief kommen mit der Rolle ``pruefer`` an ``sent_to_correction``.
    """
    data = context.inputs
    state, rejected, problem = _confirm(data, _release_problem)
    if problem:
        return {
            "event": "unclear", "auswahl_befunde": [], "brief_befunde": [],
            "runde": data["runde"], "vorschlag": data["vorschlag"], **state,
            "sent_to_correction": data["sent_to_correction"],
            "struck_claims": data["struck_claims"],
        }
    vorschlag, routing = _strike(data, rejected, context.workdir)
    if vorschlag is not data["vorschlag"]:
        vorschlag_schreiben(context.workdir, vorschlag)
    gesendet = [] if routing["event"] == "zur_auswahl" else routing[
        "brief_befunde"
    ]
    return {
        **routing, **state, "vorschlag": vorschlag,
        "struck_claims": _struck_with_sources(rejected, data["claim_sources"]),
        "sent_to_correction": sent(
            data["sent_to_correction"], REVIEWER, gesendet
        ),
    }


def _struck_with_sources(claims, sources):
    """Die gestrichenen Aussagen mit den Orten, die die Freigabe zeigte."""
    return [
        {"quote": claim["quote"], "orte": source_of(sources, claim["quote"])}
        for claim in claims
    ]


def _strike(data, claims, workdir):
    """(Vorschlag, Ereignis mit Befunden und Runde) zu den Streichungen."""
    brief = [] if data["bogen"] is None or not claims else brief_texte(workdir)
    sources = data["claim_sources"]
    korrektur = strike_to_evidence(
        claims, data["vorschlag"], data["fassung"], brief, sources,
    )
    if korrektur is None:
        struck = [
            {"ziel": claim["target"], "befund": _strike_finding(claim, sources)}
            for claim in claims
        ]
        return data["vorschlag"], route(
            struck, data["bogen"], data["runde"], data["korrekturrunden"],
        )
    vorschlag, befunde = korrektur
    if not befunde:
        return vorschlag, {
            "event": "recheck", "auswahl_befunde": [], "brief_befunde": [],
            "runde": data["runde"],
        }
    return vorschlag, {
        "event": "nachbessern", "auswahl_befunde": [],
        "brief_befunde": befunde, "runde": data["runde"] + 1,
    }


def strike_to_evidence(claims, vorschlag, fassung, brief, sources):
    """(Neuer Vorschlag, Befunde zum Brief) oder ``None`` für den Rückfall.

    Steht das Zitat einer gestrichenen Aussage in genau einer Aussage des
    Vorschlags und nirgends in der gebauten Fassung (``evidence_index``),
    wird deren ``text`` zu ihrem ``wert``. Steht das Zitat auch in einem
    Text von ``brief`` (Anschreiben und E-Mail, ohne Brief leer), verlangt
    ein Befund, Belegtes im Brief zu behalten; sonst gibt es im Brief
    nichts zu ändern. Eine übrige Aussage zum Brief behält ihren
    Streichbefund. ``None`` heißt: Keine Aussage trifft zu, oder eine
    übrige Aussage gehört zur Auswahl oder hat keinen Brief; dann gilt für
    alle der Weg über ``route``. ``sources`` sind die Orte aus
    ``claim_sources``; jeder Befund nennt sie.
    """
    aussagen = vorschlag["aussagen"]
    neu = [dict(aussage) for aussage in aussagen]
    befunde, getroffen = [], False
    for claim in claims:
        index = evidence_index(claim["quote"], aussagen, fassung)
        if index is None:
            if claim["target"] != "brief" or not brief:
                return None
            befunde.append(_strike_finding(claim, sources))
            continue
        getroffen = True
        neu[index]["text"] = evidence_text(aussagen[index]["wert"])
        if _in_letter(claim["quote"], brief):
            befunde.append(
                _keep_evidence_finding(claim, neu[index]["text"], sources)
            )
    if not getroffen:
        return None
    return {**vorschlag, "aussagen": neu}, befunde


def _in_letter(quote, brief):
    """Ob ``quote`` (Leerraum vereinheitlicht) in einem Brieftext steht."""
    return any(normalized(quote) in normalized(text) for text in brief)


def evidence_index(quote, aussagen, fassung):
    """Nummer (ab 0) der einzigen Aussage mit ``quote`` oder ``None``.

    ``None`` auch, wenn das Zitat in der gebauten Fassung steht oder der
    ``wert`` der Aussage kein Text ist (``evidence_text``).
    """
    if _contains(fassung, quote):
        return None
    treffer = [i for i, aussage in enumerate(aussagen) if quote in aussage["text"]]
    if len(treffer) != 1:
        return None
    [index] = treffer
    return None if evidence_text(aussagen[index]["wert"]) is None else index


def evidence_text(wert):
    """Der ``wert`` eines Belegs als Text der Aussage oder ``None``.

    Ein Text mit Inhalt bleibt, eine Zahl wird ihr Text; ``null``,
    Wahrheitswerte und leere Texte ergeben keine Aussage.
    """
    if isinstance(wert, str):
        return wert if wert.strip() else None
    if isinstance(wert, (int, float)) and not isinstance(wert, bool):
        return str(wert)
    return None


def _contains(daten, quote):
    """Ob ``quote`` in einem Text der verschachtelten ``daten`` steht."""
    if isinstance(daten, str):
        return quote in daten
    if isinstance(daten, dict):
        return any(_contains(wert, quote) for wert in daten.values())
    if isinstance(daten, list):
        return any(_contains(wert, quote) for wert in daten)
    return False


def confirm_named(context):
    """``aendern``/``brief_aendern``: Nur die genannten Aussagen bestätigen.

    Die übrigen bleiben offen. Eine ungültige Nummer oder ein
    ``rejected`` ist ``unclear``: Diese Antworten streichen nichts.
    """
    state, _rejected, problem = _confirm(context.inputs, _change_problem)
    return {"event": "unclear" if problem else "done", **state}


SUBJECT = "unbelegte Aussage(n)"

_MISSING = (
    "freigeben braucht confirmed und rejected, solange unbelegte Aussagen "
    "offen sind: Jede Nummer steht in genau einer der beiden Listen, "
    "confirmed für bestätigt, rejected für nicht bestätigt; [] nennt keine."
)
_REJECTED_ON_CHANGE = (
    "rejected gilt nur bei freigeben: aendern und brief_aendern streichen "
    "nichts, nicht bestätigte Aussagen bleiben dort offen."
)


def _confirm(data, problem_of):
    """Bestätigte ablegen; (Laufdaten danach, nicht bestätigte, Meldung).

    ``problem_of`` prüft die Antwort (``_release_problem`` oder
    ``_change_problem``). Mit Meldung wird nichts geschrieben, keine
    Aussage gilt als nicht bestätigt, und jede bleibt offen.
    ``confirmed`` und ``rejected`` sind danach ``None``: Sie gelten nur
    für eine Antwort. Ist die vorhandene Datei ungültig, bricht es mit
    ``ValueError`` ab, ohne sie zu ändern.
    """
    claims = data["unsupported"]
    numbers, rejected = data["confirmed"], data["rejected"]
    problem = problem_of(numbers, rejected, len(claims))
    if problem:
        numbers, rejected = [], []
    numbers, rejected = numbers or [], rejected or []
    quotes = [claims[n - 1]["quote"] for n in sorted(numbers)]
    if quotes:
        append_confirmed(Path(data["confirmed_file"]), quotes)
    state = {
        "confirmed_claims": extend_claims(data["confirmed_claims"], quotes),
        "unsupported": [
            claim for number, claim in enumerate(claims, 1)
            if number not in numbers and number not in rejected
        ],
        "confirmed": None,
        "rejected": None,
        "confirmation_findings": [problem] if problem else [],
        "hint_findings": [],
    }
    struck = [
        claim for number, claim in enumerate(claims, 1) if number in rejected
    ]
    return state, struck, problem


def _release_problem(confirmed, rejected, count):
    """Meldung, wenn ``freigeben`` nicht jede offene Aussage beantwortet.

    Ohne offene Aussage dürfen beide Listen fehlen; jede genannte Nummer
    ist dann unbekannt.
    """
    if count and (confirmed is None or rejected is None):
        return _MISSING
    confirmed, rejected = confirmed or [], rejected or []
    problem = check_numbers(confirmed, count, SUBJECT) or check_numbers(
        rejected, count, SUBJECT,
    )
    if problem:
        return problem
    both = sorted(set(confirmed) & set(rejected))
    if both:
        return _both_message(both)
    missing = sorted(set(range(1, count + 1)) - set(confirmed) - set(rejected))
    return _missing_message(missing) if missing else None


def _change_problem(confirmed, rejected, count):
    """Meldung zu ``aendern``/``brief_aendern``: ``rejected`` ist unklar."""
    if rejected is not None:
        return _REJECTED_ON_CHANGE
    return check_numbers(confirmed or [], count, SUBJECT)


_NOT_INTEGER = "Die Nummern müssen ganze Zahlen ohne Dezimalstelle sein."


def check_numbers(numbers, count, subject):
    """Meldung zu ungültigen ``numbers``, sonst ``None``.

    Gültig ist jede Nummer als ``int`` von 1 bis ``count``, höchstens
    einmal; ``bool`` und ``1.0`` zählen nicht. ``subject`` benennt, was
    nummeriert ist (etwa ``Aussage(n)``). Die Meldung nennt nie mehr als
    die Nummern selbst.
    """
    if not all(_is_number(n) for n in numbers):
        return _NOT_INTEGER
    unknown = sorted({n for n in numbers if not 1 <= n <= count})
    if unknown:
        return _unknown_message(unknown, count, subject)
    repeated = sorted({n for n in numbers if numbers.count(n) > 1})
    if repeated:
        return _repeated_message(repeated)
    return None


def extend_claims(known, texts):
    """``known`` um die noch nicht enthaltenen ``texts`` fortschreiben."""
    new = [t for t in dict.fromkeys(texts) if t not in known]
    return [*known, *new]


def _is_number(value):
    """Eine Nummer ist ein ``int``; ``bool`` und ``1.0`` zählen nicht."""
    return isinstance(value, int) and not isinstance(value, bool)


def _unknown_message(unknown, count, subject):
    word = "Nummer" if len(unknown) == 1 else "Nummern"
    return (
        f"Die {word} {', '.join(map(str, unknown))} gibt es nicht. "
        f"Vorhanden: {count} {subject}."
    )


def _repeated_message(repeated):
    word = "Nummer" if len(repeated) == 1 else "Nummern"
    return (
        f"Die {word} {', '.join(map(str, repeated))} steht mehrfach: Jede "
        "Nummer darf nur einmal vorkommen."
    )


def _both_message(both):
    word = "Nummer" if len(both) == 1 else "Nummern"
    return (
        f"Die {word} {', '.join(map(str, both))} steht in confirmed und in "
        "rejected: Jede Nummer steht in genau einer der beiden Listen."
    )


def _missing_message(missing):
    word = "Die Nummer" if len(missing) == 1 else "Die Nummern"
    verb = "fehlt" if len(missing) == 1 else "fehlen"
    return (
        f"{word} {', '.join(map(str, missing))} {verb}: Bei freigeben steht "
        "jede unbelegte Aussage in confirmed oder in rejected. Nicht "
        "genannt heißt nicht nein; gestrichen wird nur, was in rejected steht."
    )


def _strike_finding(claim, sources):
    quote = claim["quote"]
    return (
        f"Streiche die Aussage „{quote}“; der Mensch hat sie nicht bestätigt. "
        f"{source_text(source_of(sources, quote))}"
    )


def _keep_evidence_finding(claim, wert, sources):
    quote = claim["quote"]
    return (
        f"Der Mensch hat die Aussage „{quote}“ nicht bestätigt; in den "
        f"Belegen steht dafür jetzt nur der belegte Wert „{wert}“. Ändere "
        "die Sätze des Briefs, die mehr sagen: Behalte, was dieser Wert "
        "belegt, streiche nur das Unbelegte und lass die Sätze stimmig. "
        f"{source_text(source_of(sources, quote))}"
    )


def append_confirmed(path, texts):
    """Noch nicht enthaltene ``texts`` an die Datei ``path`` anhängen.

    Liest die vorhandene Datei und prüft sie gegen ``CONFIRMED_SCHEMA``,
    bevor etwas geschrieben wird (``write_entries``).
    """
    existing = read_entries(path, CONFIRMED_SCHEMA, "confirmed")
    known = {entry["text"] for entry in existing}
    new = [t for t in dict.fromkeys(texts) if t not in known]
    if new:
        write_entries(path, [*existing, *({"text": t} for t in new)])


def read_confirmed_dir(folder, label):
    """Alle Texte aus ``folder/*.yaml``, jeder einmal, in Lesereihenfolge.

    Ohne Ordner ist die Liste leer: noch nichts bestätigt.
    """
    entries = read_entry_dir(folder, label, CONFIRMED_SCHEMA, "confirmed")
    return list(dict.fromkeys(entry["text"] for entry in entries))
