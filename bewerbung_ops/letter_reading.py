"""Ein fertiger Brief, absatzweise von zwei Lesern gelesen; ohne KI.

Ops des Ablaufs ``letter_reading.toml`` (``rat lesung``): ``read_letter``
teilt den Brief der Lesemappe in Absätze mit Kennung, gelesen und geprüft
wird wie in der Abstimmung (``wording_reads``), ``report_readings`` macht
aus beiden Lesungen den Bericht. Der Brief bleibt, wie er ist.
"""

import re
from pathlib import Path

from .block_teile import indented
from .quotes import normalized
from .wording_reads import agreement, reading_lines, readings_of

# Der Startbefehl legt die Mappe im Arbeitsordner des Laufs an.
FOLDER = "lesemappe"
JOB_FILE = "stelle.md"
LETTER_FILE = "anschreiben.md"

NOTHING = "- nichts"
_HEADING = re.compile(r"^ {0,3}#{1,6}(?:[ \t].*)?$", re.MULTILINE)
_BLANK_LINES = re.compile(r"\n(?:[ \t]*\n)+")
_SENTENCE_ENDS = (".", "!", "?")
# Darf hinter dem Satzzeichen stehen: Anführungszeichen, Klammern, Sternchen.
_CLOSING = "\"'“”‘’«»‹›)]}*"
_LIST_ITEM = re.compile(r"[ \t]*(?:[-*+•]|\d{1,9}[.)])[ \t]+.*\w")
# Ein Datum wie „3. MONAT 2026“ oder „3. 5. 2026“ beginnt wie ein Listenpunkt.
_DATE = re.compile(r"[ \t]*\d{1,2}\.[ \t]*(?:[^\W\d]+\.?|\d{1,2}\.)[ \t]*\d{4}\b")


def split_letter(letter):
    """Absätze und übrige Blöcke des Briefs, je in ihrer Reihenfolge.

    Ein Block steht zwischen Leerzeilen; eine Überschrift ist immer ein
    eigener. Ein Absatz ist ein Block, der keine Überschrift ist und auf
    Punkt, Ausrufe- oder Fragezeichen endet (schließende Anführungszeichen,
    Klammern und Sternchen zählen nicht) oder eine Aufzählung ist. Übrig
    bleiben so in jeder Sprache Kopf, Datum, Überschrift, Anrede und Gruß.
    Eine Anrede mit Ausrufezeichen gilt als Absatz und wird gelesen.
    """
    separated = _HEADING.sub(r"\n\n\g<0>\n\n", letter)
    blocks = [b.strip() for b in _BLANK_LINES.split(separated) if b.strip()]
    return (
        [block for block in blocks if _is_paragraph(block)],
        [block for block in blocks if not _is_paragraph(block)],
    )


def _is_paragraph(block):
    if _HEADING.match(block):
        return False
    return block.rstrip(_CLOSING).endswith(_SENTENCE_ENDS) or _is_list(block)


def _is_list(block):
    """Die erste Zeile ist ein Punkt der Aufzählung oder mehrere sind es.

    Ein einzelner weiter unten kann im Kopf stehen, etwa „2. Etage“.
    """
    items = [
        bool(_LIST_ITEM.match(line)) and not _DATE.match(line)
        for line in block.splitlines()
    ]
    return items[0] or sum(items) > 1


def read_letter(context):
    """Stelle, Absätze (A1, A2 …) und Übriges; die Lesungen beginnen."""
    folder = Path(context.workdir) / FOLDER
    found, unread = split_letter((folder / LETTER_FILE).read_text("utf-8"))
    if not found:
        raise ValueError(f"{FOLDER}/{LETTER_FILE} enthält keinen Absatz")
    return {
        "event": "done",
        "stelle": (folder / JOB_FILE).read_text("utf-8"),
        "texts_to_read": [
            {"id": f"A{number}", "text": text}
            for number, text in enumerate(found, 1)
        ],
        "unread_blocks": unread,
        "text_readings": [], "reading_findings": [], "reading_rejections": 0,
    }


def report_readings(context):
    """Bericht für den Menschen: Gemeinsames, Einzelnes, alles, Ungelesenes.

    Das Ergebnis hat die Form einer Rollenantwort (``update.feedback``), damit
    ``rat`` den Bericht wie den einer Rolle liest.
    """
    texts = context.inputs["texts_to_read"]
    text_readings = context.inputs["text_readings"]
    both, single = [], []
    for text in texts:
        readings = readings_of(text["id"], text_readings)
        both += _said_by_both(text["id"], readings)
        single += _said_by_one(text["id"], readings)
    lines = [
        "## Was beide sagen", "", *(both or [NOTHING]),
        "", "## Was nur einer sagt", "", *(single or [NOTHING]),
        "", "## Absätze und Lesungen",
    ]
    for text in texts:
        lines += [
            "", f"### {text['id']}", "", *indented(text["text"]),
            *reading_lines(text["id"], text_readings),
        ]
    lines += ["", "## Nicht gelesen", *_unread(context.inputs["unread_blocks"])]
    return {"event": "done", "update": {"feedback": "\n".join(lines)}}


def _unread(blocks):
    """Jeder Block im Wortlaut, damit keiner still wegfällt."""
    if not blocks:
        return ["", NOTHING]
    return [line for block in blocks for line in ("", *indented(block))]


def _said_by_both(text_id, readings):
    """Gleiches Urteil und Stellen, die beide nicht einordnen können."""
    lines = []
    if _same_vote(readings):
        lines.append(f"- {text_id}: {agreement(readings)}")
    first, second = map(_unclear, readings)
    common = [quote for quote in first if quote in second]
    if common:
        lines.append(f"- {text_id}: Nicht einzuordnen: {_quoted(common)}")
    return lines


def _said_by_one(text_id, readings):
    """Wer allein weglegt, mit Stelle, und was nur einer unklar findet."""
    lines = []
    if not _same_vote(readings):
        number, reading = next(
            (n, r) for n, r in enumerate(readings, 1) if not r["read_on"]
        )
        lines.append(
            f"- {text_id}: Nur Leser {number} legt weg: "
            f"{_quoted([normalized(reading['quote'])])}"
        )
    unclear = [_unclear(reading) for reading in readings]
    for number, (own, other) in enumerate((unclear, unclear[::-1]), 1):
        alone = [quote for quote in own if quote not in other]
        if alone:
            lines.append(
                f"- {text_id}: Nur Leser {number} kann nicht einordnen: "
                f"{_quoted(alone)}"
            )
    return lines


def _same_vote(readings):
    return len({reading["read_on"] for reading in readings}) == 1


def _unclear(reading):
    """Die unklaren Stellen, Leerraum vereinheitlicht, jede einmal."""
    return list(dict.fromkeys(map(normalized, reading["unclear"])))


def _quoted(quotes):
    return ", ".join(f"„{quote}“" for quote in quotes)
