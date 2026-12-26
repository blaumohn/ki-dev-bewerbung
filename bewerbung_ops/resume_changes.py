"""Änderungen am Lebenslauf einer Bewerbung prüfen und anwenden; ohne KI.

Der Auswähler passt die Fassung an die Stelle an: Er ersetzt einzelne
Texte oder ergänzt einen Eintrag, jeweils mit Beleg. Ein Beleg ist ein
Wert der Lebenslauf-Daten (``datei:weg`` mit genau diesem Wert), ein Zitat
aus einer Projektdatei (``projekt:NAME:FUNDSTELLE``) oder eine vom Menschen
bestätigte Angabe (``bestaetigt`` mit ihrem Wortlaut). Der Wortlaut steht
statt einer Nummer, weil sich Nummern zwischen Läufen verschieben.

Änderbar sind nur Titel und Motivation der Fassung sowie Einträge unter
``tags`` und ``punkte``. Alles andere (Arbeitgeber, Stellentitel,
Zeitraum, Ort, Abschluss) bleibt, wie es in den Daten steht. Die Dateien
des Menschen ändert der Ablauf nie.
"""

from .auswahl import fassung_ziele, text_mangel
from .lang_map import is_lang_map, lookup
from .project_files import PROJECT_PREFIX, evidence_problem
from .quotes import normalized
from .verweise import aufloesen

CONFIRMED = "bestaetigt"
TOP_LEVEL_FIELDS = ("titel", "motivation")
LIST_FIELDS = ("punkte", "tags")
TEXT_KEY = "text"


class Changes:
    """Geprüfte Änderungen; der Bau fragt sie je Text und je Liste ab."""

    def __init__(self, replacements, additions):
        self._replacements = replacements
        self._additions = additions

    def text(self, reference, value):
        """Der neue Text zum Verweis, sonst ``value``."""
        return self._replacements.get(reference, value)

    def insert(self, reference, entries):
        """Ergänzungen der Liste in ``entries`` einfügen.

        Ohne ``position`` oder hinter dem Ende kommt ein Eintrag ans Ende.
        """
        for entry, position in self._additions.get(reference, ()):
            place = len(entries) if position is None else int(position)
            entries.insert(place, entry)


def check_changes(sources, resume, language, confirmed, projects):
    """(Befunde, ``Changes``, Bericht) zu ``resume["aenderungen"]``.

    Setzt eine Auswahl ohne Befund voraus. Der Bericht nennt je Änderung
    Ziel, ``vorher`` (``None`` bei einer Ergänzung), ``nachher`` und
    Belege; ihn lesen Prüfer und Mensch. Mit Befund sind ``Changes`` und
    Bericht unvollständig und nicht zu verwenden.
    """
    requested = resume.get("aenderungen") or []
    if not requested:
        return [], None, []
    texts, lists = fassung_ziele(
        sources, resume["basis"], resume["auswahl"], language
    )
    findings, replacements, additions, report = [], {}, {}, []
    for number, change in enumerate(requested, 1):
        target = _leaf(sources, change["ziel"], language)
        problems = _target_problems(target, texts, lists)
        if target in replacements:
            problems.append(f"{target} ist schon geändert")
        if problem := text_mangel(change["neu"]):
            problems.append(f"neu {problem}")
        problems += _evidence_problems(
            sources, change["belege"], confirmed, projects
        )
        if problems:
            findings += [f"Änderung {number}: {text}." for text in problems]
            continue
        before = texts.get(target)
        if target in lists:
            additions.setdefault(target, []).append(
                (_entry(sources, target, change["neu"]), change.get("position"))
            )
        else:
            replacements[target] = change["neu"]
        report.append({
            "ziel": target, "vorher": before, "nachher": change["neu"],
            "belege": change["belege"],
        })
    return findings, Changes(replacements, additions), report


def _leaf(sources, target, language):
    """Nennt ``target`` eine Sprachkarte, der Verweis ihres Textes."""
    found = aufloesen(sources, target)
    if found is None or not is_lang_map(found[2]):
        return target
    hit = lookup(found[2], language)
    return target if hit is None else f"{target}.{hit[0]}"


def _entry(sources, target, text):
    """Ein neuer Eintrag in der Form der Liste: Text oder ``{text: …}``.

    Eine leere Liste zeigt keine Form; dort gilt die der Karriere-Vorlage.
    """
    existing = aufloesen(sources, target)[2]
    if existing:
        as_mapping = isinstance(existing[0], dict) and not is_lang_map(
            existing[0]
        )
    else:
        as_mapping = target.endswith(".punkte")
    return {TEXT_KEY: text} if as_mapping else text


def _target_problems(target, texts, lists):
    path = target.partition(":")[2].split(".")
    if not _changeable(path, target in lists):
        return [(
            f"{target} ist nicht änderbar; änderbar sind nur titel und "
            "motivation der Fassung und Einträge unter tags und punkte"
        )]
    if target in lists or isinstance(texts.get(target), str):
        return []
    return [(
        f"{target} ist kein Text und keine Liste der gebauten Fassung in "
        "der Sprache der Bewerbung (freie Plätze füllst du mit frei)"
    )]


def _changeable(path, is_list):
    """Titel und Motivation ganz oben, sonst nur ``tags`` und ``punkte``.

    Eine Liste nimmt Ergänzungen an, wenn sie selbst so heißt. Ein Text
    ist änderbar als Eintrag einer solchen Liste oder als deren ``text``;
    dahinter steht höchstens der Schlüssel einer Sprachkarte.
    """
    if is_list:
        return path[-1] in LIST_FIELDS
    if path[0] in TOP_LEVEL_FIELDS:
        return len(path) <= 2
    places = [i for i, part in enumerate(path) if part in LIST_FIELDS]
    if not places:
        return False
    rest = path[places[-1] + 2:]
    if rest[:1] == [TEXT_KEY]:
        rest = rest[1:]
    return len(rest) <= 1


def _evidence_problems(sources, evidence, confirmed, projects):
    known = {normalized(text) for text in confirmed}
    problems = []
    for entry in evidence:
        reference, value = entry["beleg"], entry["wert"]
        if reference == CONFIRMED:
            if normalized(str(value)) not in known:
                problems.append(
                    f"der Beleg {CONFIRMED} steht nicht wörtlich unter den "
                    f"bestätigten Angaben: {value!r}"
                )
            continue
        if reference.startswith(PROJECT_PREFIX):
            if problem := evidence_problem(projects, reference, value):
                problems.append(problem)
            continue
        found = aufloesen(sources, reference)
        if found is None:
            problems.append(
                f"Beleg {reference} fehlt in den Lebenslauf-Daten"
            )
        elif isinstance(found[2], (dict, list)):
            problems.append(
                f"Beleg {reference} ist kein einzelner Wert; nenne den "
                "Eintrag darin, bei einer Sprachkarte mit Sprachschlüssel"
            )
        elif type(found[2]) is not type(value) or found[2] != value:
            problems.append(
                f"Beleg {reference} hat den Wert {found[2]!r}, nicht "
                f"{value!r}"
            )
    return problems


def report_lines(report):
    """Jede Änderung als vorher, nachher und Beleg, Texte eingerückt."""
    lines = []
    for number, change in enumerate(report, 1):
        before = change["vorher"]
        lines += ["", f"{number}. {change['ziel']}", ""]
        lines += _quoted("vorher", "(neuer Eintrag)" if before is None else before)
        lines += _quoted("nachher", change["nachher"])
        for entry in change["belege"]:
            source = entry["beleg"]
            name = "bestätigte Angabe" if source == CONFIRMED else source
            lines += _quoted(f"Beleg {name}", str(entry["wert"]))
    return lines


def _quoted(label, text):
    """Eingerückt, damit keine Zeile des Textes Überschrift wird."""
    first, *rest = text.splitlines() or [""]
    return [f"    {label}: {first}", *(f"      {line}" for line in rest)]
