"""Übersetzung nach Bedarf und ihre Kontrolle; ohne KI.

Bedarf hat eine Bewerbung, deren Sprache ein Text fehlt: eine Sprachkarte
der Fassung ohne Text der Sprache und ohne ``default``, ein Bogen aus dem
Ordner einer anderen Sprache, wenn es zur Sprache der Bewerbung keinen
Bogen gibt, und dessen Bausteine ohne Fassung der Sprache. Nicht übersetzt
werden Plätze, E-Mail, Belege, Angaben und frühere Briefe.

Die Anfrage (``translation_request``) nennt je Verweis die Quelle; die
Rolle uebersetzer antwortet mit ``{Verweis: Text}``. Die Kontrolle nimmt
nur die gelisteten Verweise an, verlangt dieselben Zahlen und dieselben
Platzhalter wie die Quelle. Erst eine Übersetzung ohne Befund
(``translation``) setzt die Ablage der Auswahl wie freie Plätze ein. Ein
Verweis einer Sprachkarte ist der der Lebenslauf-Daten, etwa
``web:titel``; Bogen und Baustein heißen nach ihrer Datei.
"""

import re
from collections import Counter

from .anschreiben import genannte_bausteine
from .email import enthalten

CARD, SHEET, BLOCK = "card", "sheet", "block"
_NUMBER = re.compile(r"\d+")
_PLACEHOLDER = re.compile(r"\{\{[^{}]*\}\}|<[^<>]+>")


def sheet_ref(name):
    return f"anschreiben/{name}.md"


def block_ref(folder, name):
    return f"anschreiben/{folder}/bausteine/{name}.md"


def needed(cards, boegen, bausteine, bogen, sprache):
    """Je Verweis Art, Name, Quellsprache und Quelle; leer ohne Bedarf.

    ``cards`` sind die Sprachkarten der Fassung ohne Text der Sprache
    (Verweis: Karte); ihre Quelle ist der erste Text der Karte.
    """
    need = {
        ref: _entry(CARD, ref, *next(iter(card.items())))
        for ref, card in cards.items()
    }
    folder = _foreign_folder(boegen, bogen, sprache)
    if folder is None:
        return need
    need[sheet_ref(bogen)] = _entry(SHEET, bogen, folder, boegen[bogen])
    present = bausteine.get(sprache, {})
    for name in genannte_bausteine(boegen[bogen]):
        if name not in present:
            need[block_ref(folder, name)] = _entry(
                BLOCK, name, folder, bausteine[folder][name]
            )
    return need


def _entry(kind, name, language, source):
    return {
        "kind": kind, "name": name, "source_language": language,
        "source": source,
    }


def _foreign_folder(boegen, bogen, sprache):
    """Der Sprachordner des gewählten Bogens, wenn er übersetzt wird.

    Nur wenn es zur Sprache der Bewerbung gar keinen Bogen gibt; sonst
    bleibt der fremde Bogen ein Befund an die Auswahl.
    """
    folder, slash, _ = (bogen or "").partition("/")
    if bogen not in boegen or not slash or folder == sprache:
        return None
    if any(name.startswith(f"{sprache}/") for name in boegen):
        return None
    return folder


def language_quote_findings(need, quote, stelle, bewerbung):
    """Ohne wörtliche Fundstelle in der Anzeige wird nicht übersetzt.

    Gilt nur bei Bedarf (``need``) und wenn ``--sprache`` die Sprache nicht
    vorgibt (``bewerbung``); verglichen wie andere Zitate (``enthalten``).
    """
    if not need or (bewerbung or {}).get("sprache") is not None:
        return []
    if not (quote or "").strip():
        return [(
            "Sprache: Die Bewerbung wird übersetzt; nenne in language_quote "
            "die Stelle der Anzeige wörtlich, aus der die Sprache folgt."
        )]
    if not enthalten(quote, stelle):
        return [(
            f"Sprache: language_quote {quote!r} steht nicht wörtlich in der "
            "Stelle."
        )]
    return []


def require_translator(bewerbung):
    """Ohne Übersetzer im Profil hält der Lauf vor dem Aufruf.

    ``without_translator`` setzt nur der Startbefehl, wenn das Profil keine
    Rolle ``uebersetzer`` nennt. Fehlt das Feld, hat ki-dev oder ein
    früherer Startbefehl die Rolle verlangt.
    """
    if (bewerbung or {}).get("without_translator"):
        raise ValueError(
            "Die Bewerbung muss übersetzt werden, das Profil nennt aber keine "
            "Rolle uebersetzer; trage [uebersetzer] ins Profil ein (Muster: "
            "beispiele/profil.toml) und starte die Bewerbung neu"
        )


def covers(translation, need, sprache):
    """Ob eine Übersetzung im Lauf genau diesen Bedarf deckt."""
    if translation is None or translation["language"] != sprache:
        return False
    entries = translation["entries"]
    return entries.keys() == need.keys() and all(
        {k: v for k, v in entries[ref].items() if k != "text"} == need[ref]
        for ref in need
    )


def check_translation(context):
    """Übersetzung kontrollieren; nur ohne Befund geht sie in den Lauf.

    Beim ersten Befund ist das Ereignis ``rejected``: ``translation``
    bleibt leer, und die Rolle antwortet einmal erneut mit den Befunden.
    Hat auch die zweite Antwort einen, bricht der Lauf mit ``ValueError``
    ab. Ohne Befund steht in ``translation`` je Verweis Quelle und Text
    (``done``); die Ablage der Auswahl setzt sie ein.
    """
    data = context.inputs
    request, answer = data["translation_request"], data["translations"]
    rejections = data["translation_rejections"]
    findings = translation_findings(request["entries"], answer)
    if findings and rejections == 0:
        return {
            "event": "rejected", "translation": None,
            "translation_findings": findings, "translation_rejections": 1,
        }
    if findings:
        raise ValueError(
            "Übersetzung zweimal mit Befund: " + " ".join(findings)
        )
    entries = {
        ref: {**entry, "text": answer[ref]}
        for ref, entry in request["entries"].items()
    }
    return {
        "event": "done",
        "translation": {"language": request["language"], "entries": entries},
        "translation_findings": [], "translation_rejections": rejections,
    }


def translation_findings(entries, answer):
    """Befunde zu Verweisen, Zahlen und Platzhaltern; leer heißt gut."""
    findings = [
        f"Verweis {ref}: Übersetzung fehlt."
        for ref in entries if ref not in answer
    ] + [
        f"Verweis {ref}: nicht verlangt; übersetze nur die gelisteten "
        "Verweise."
        for ref in answer if ref not in entries
    ]
    for ref, entry in entries.items():
        if ref in answer:
            findings += _kept(ref, "Zahl", _NUMBER, entry["source"], answer[ref])
            findings += _kept(
                ref, "Platzhalter", _PLACEHOLDER, entry["source"], answer[ref]
            )
    return findings


def _kept(ref, what, pattern, source, text):
    """Dieselben Treffer in Quelle und Übersetzung, je gleich oft."""
    before, after = Counter(pattern.findall(source)), Counter(pattern.findall(text))
    missing, added = before - after, after - before
    findings = []
    if missing:
        findings.append(
            f"Verweis {ref}: {what} fehlt in der Übersetzung: "
            f"{', '.join(sorted(missing.elements()))}."
        )
    if added:
        findings.append(
            f"Verweis {ref}: {what} steht nicht in der Quelle: "
            f"{', '.join(sorted(added.elements()))}."
        )
    return findings


def card_texts(translation):
    """Übersetzter Text je Verweis einer Sprachkarte."""
    return {
        ref: entry["text"] for ref, entry in _entries(translation, CARD)
    }


def letter_sheets(boegen, translation):
    """Die Bögen, der übersetzte mit dem Text der Übersetzung."""
    return {
        **boegen,
        **{entry["name"]: entry["text"] for _, entry in _entries(
            translation, SHEET
        )},
    }


def letter_blocks(bausteine, sprache, translation):
    """Die Bausteine der Sprache, ergänzt um die übersetzten."""
    return {
        **bausteine.get(sprache, {}),
        **{entry["name"]: entry["text"] for _, entry in _entries(
            translation, BLOCK
        )},
    }


def sheet_language(translation):
    """Die Sprache des übersetzten Bogens, sonst ``None``."""
    for _, entry in _entries(translation, SHEET):
        return entry["source_language"]
    return None


def _entries(translation, kind):
    if translation is None:
        return []
    return [
        (ref, entry) for ref, entry in translation["entries"].items()
        if entry["kind"] == kind
    ]
