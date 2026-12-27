"""Was ein neuer Lauf aus der Ablage der Aussagen bekommt; ohne KI.

``collect`` übernimmt den Eingang und liest die Ablage. Bestätigtes geht mit
Status und Quelle in den Lauf, Offenes nur als Vorschlag für Vorabfragen,
Abgelehntes gar nicht: Es fehlt in den Kopien von ``antworten/`` und
``projekte/``, in Zitaten und in den früheren Antworten bei ``revise``
(``rejected_previous``). Fassungen und Bögen ändert das Programm nie; steht
dort Abgelehntes, hält der Start.
"""

from dataclasses import dataclass
from pathlib import Path

from bewerbung_ops.entry_files import read_entries, write_entries
from bewerbung_ops.objects import CONFIRMED, OPEN, STATUS_LABELS, read_object
from bewerbung_ops.pre_questions import ANSWERS_SCHEMA
from bewerbung_ops.quotes import normalized
from bewerbung_ops.reading import (
    BOGEN_DATEI,
    BOGEN_ORDNER,
    LEBENSLAUF_DATEI,
    LEBENSLAUF_ORDNER,
    LEITLINIEN_DATEIEN,
)
from bewerbung_ops.run_claims import write_run_claims

from .claim_import import import_claims
from .daten import StartFehler
from .object_index import read_all
from .rejected import Rejected
from .rejected_previous import mark_rejected
from .text_values import searchable, text_values

_ANSWERS = "eingabe/antworten/"
_PROJECTS = "eingabe/projekte/"
# Felder einer Quelle, die der Lauf sieht.
_SOURCE_FIELDS = ("titel", "fundstelle", "zitat")


@dataclass(frozen=True)
class ClaimInputs:
    """Die Aussagen eines Laufs und die Kopien ohne Abgelehntes.

    ``filtered`` nennt nur Dateien, in denen etwas entfällt: Zielname →
    Inhalt. Alle übrigen Kopien bleiben, wie sie sind. ``previous`` ist der
    Inhalt von ``previous.json``, ohne frühere Bewerbung ``None``. ``notes``
    sind Zeilen für den Menschen, mit Kennungen statt Wortlaut.
    """

    confirmed: list
    unjudged: list
    filtered: dict
    previous: dict | None
    notes: list

    def write(self, workdir):
        """``eingabe/aussagen/`` anlegen und die Kopien ersetzen."""
        write_run_claims(workdir, self.confirmed, self.unjudged)
        for name, content in self.filtered.items():
            write_entries(Path(workdir) / name, content)


def collect(orte, files, earlier=None):
    """Die ``ClaimInputs`` eines neuen Laufs.

    ``files`` ist Zielname → Quelle aus ``eingaben_pruefen``, ``earlier`` die
    ``FruehereBewerbung`` bei ``revise``. Der Eingang ist danach übernommen,
    sonst ist nichts geändert. Eine ungültige Aussage oder Abgelehntes in
    Fassung, Bogen oder Baustein ist ein ``StartFehler``.
    """
    import_claims(orte)
    index = read_all(orte.daten, ("aussage", "quelle"))
    if index.errors:
        raise StartFehler("; ".join(index.errors))
    claims = {o.id: o.data for o in index.objects if o.kind == "aussage"}
    sources = {o.id: o.data for o in index.objects if o.kind == "quelle"}
    rejected = Rejected.of(claims)
    _check_evidence(files, orte.daten, rejected)
    try:
        answers = _answers(files)
        filtered = {
            **_filtered_answers(answers, rejected),
            **_filtered_projects(files, rejected),
        }
        blocked = _blocked(claims, rejected)
        allowed = {i: c for i, c in claims.items() if i not in blocked}
        confirmed = _run_claims(allowed, sources, CONFIRMED, rejected)
        unjudged = _run_claims(allowed, sources, OPEN, rejected)
    except ValueError as error:
        raise StartFehler(str(error)) from error
    # Der Auswähler sieht diese Texte schon als frühere Antwort oder Beleg.
    shown = {
        normalized(text) for entries in answers.values()
        for entry in entries for text in _answer_texts(entry)
    } | {normalized(claim["text"]) for claim in confirmed}
    previous, notes = _marked_previous(earlier, answers, rejected)
    return ClaimInputs(
        confirmed,
        [c for c in unjudged if normalized(c["text"]) not in shown],
        filtered, previous,
        [*_blocked_notes(claims, blocked), *notes],
    )


def _check_evidence(files, data_folder, rejected):
    """Fassung, Bogen und Baustein sind selbst Beleg: Abgelehntes hält."""
    if not rejected.wordings:
        return
    places = []
    for path in _evidence_files(files):
        name = path.relative_to(data_folder)
        try:
            text = path.read_text("utf-8-sig")
        except UnicodeDecodeError as error:
            raise StartFehler(f"{name}: kein UTF-8-Text") from error
        places += [
            f"aussage:{claim_id} in {name}"
            for claim_id in rejected.found_in(searchable(text, path.name))
        ]
    if places:
        raise StartFehler(
            "Abgelehnte Aussagen stehen noch in deinen Daten: "
            f"{'; '.join(places)}. Ändere die Dateien oder urteile neu "
            "(python -m bewerbung urteil KENNUNG)"
        )


def _evidence_files(files):
    """Fassungen, Bögen und Bausteine; Leitlinien belegen nichts."""
    for name, pattern in (
        (LEBENSLAUF_DATEI, None), (LEBENSLAUF_ORDNER, "*.yaml"),
        (BOGEN_DATEI, None), (BOGEN_ORDNER, "*.md"),
    ):
        if name not in files:
            continue
        paths = [files[name]] if pattern is None else files[name].rglob(pattern)
        yield from (p for p in sorted(paths) if p.name not in LEITLINIEN_DATEIEN)


def _answers(files):
    """Zielname → Einträge je Datei aus ``antworten/``."""
    return {
        name: read_entries(
            path, ANSWERS_SCHEMA, "antworten", name.removeprefix("eingabe/"),
        )
        for name, path in files.items() if name.startswith(_ANSWERS)
    }


def _answer_texts(entry):
    return [entry[name] for name in ("answer", "wording") if name in entry]


def _filtered_answers(answers, rejected):
    kept = {
        name: [e for e in entries if not any(map(rejected.claims_of, _answer_texts(e)))]
        for name, entries in answers.items()
    }
    return {name: kept[name] for name in answers if kept[name] != answers[name]}


def _filtered_projects(files, rejected):
    """Projektdateien, in denen eine Textstelle Abgelehntes trägt."""
    if not rejected.wordings:
        return {}
    filtered = {}
    for name, path in files.items():
        if not name.startswith(_PROJECTS):
            continue
        project = read_object(
            "projekt", path.stem, path, name.removeprefix("eingabe/"),
        )
        kept = [
            passage for passage in project["passages"]
            if not rejected.found_in(text_values(passage))
        ]
        if kept != project["passages"]:
            filtered[name] = {**project, "passages": kept}
    return filtered


def _marked_previous(earlier, answers, rejected):
    """``previous.json``, dazu Zeilen zu entfallenen Antworten und Fundorten."""
    if earlier is None:
        return None, []
    previous, places, dropped = mark_rejected(
        earlier.previous,
        answers.get(f"{_ANSWERS}{earlier.nummer}.yaml", []),
        [entry for entries in answers.values() for entry in entries],
        rejected,
    )
    return previous, [
        *(
            f"Abgelehnt, Antwort entfällt: aussage:{claim_id} in Bewerbung "
            f"{earlier.nummer}, Frage: {normalized(question)}"
            for claim_id, question in dropped
        ),
        *(
            f"Abgelehnt, wird nicht übernommen: aussage:{claim_id} in {place} "
            f"der Bewerbung {earlier.nummer}"
            for claim_id, place in places
        ),
    ]


def _blocked(claims, rejected):
    """Kennung → die abgelehnten, deren Wortlaut die Aussage enthält."""
    return {
        claim_id: found for claim_id, claim in claims.items()
        if claim_id not in rejected.ids
        and (found := rejected.claims_of(claim["text"]))
    }


def _blocked_notes(claims, blocked):
    return [
        f"Nicht im Lauf: aussage:{claim_id} "
        f"({STATUS_LABELS[claims[claim_id]['status']]}) enthält den Wortlaut von "
        f"{', '.join(f'aussage:{i}' for i in found)} (abgelehnt). Urteile neu oder "
        "formuliere um (python -m bewerbung urteil KENNUNG)"
        for claim_id, found in blocked.items()
    ]


def _run_claims(claims, sources, status, rejected):
    """Die Aussagen mit ``status`` in der Form des Laufs, jeder Text einmal."""
    chosen = {}
    for claim_id, claim in claims.items():
        if claim["status"] == status:
            chosen.setdefault(normalized(claim["text"]), (claim_id, claim))
    return [_run_claim(i, claim, sources, rejected) for i, claim in chosen.values()]


def _run_claim(claim_id, claim, sources, rejected):
    entry = {
        "id": claim_id, "text": claim["text"], "status": claim["status"],
        "quellen": [
            _source(
                reference, sources, rejected,
                f"aussagen/{claim_id}.yaml: quellen.{n}",
            )
            for n, reference in enumerate(claim.get("quellen", []))
        ],
    }
    if "projekt" in claim:
        entry["projekt"] = claim["projekt"].partition(":")[2]
    if "umfang" in claim:
        entry["umfang"] = claim["umfang"]
    return entry


def _source(reference, sources, rejected, place):
    """Titel, Fundstelle und Zitat zum Verweis; ``place`` nennt sein Feld.

    Ein Zitat mit abgelehntem Wortlaut fehlt; Titel und Fundstelle bleiben.
    """
    kind, _, object_id = reference.partition(":")
    if kind == "projekt":
        return {"titel": f"Projekt {object_id}"}
    if object_id not in sources:
        raise ValueError(f"{place}: Verweis ins Leere")
    source = sources[object_id]
    fields = {name: source[name] for name in _SOURCE_FIELDS if name in source}
    if "zitat" in fields and rejected.found_in([fields["zitat"]]):
        del fields["zitat"]
    return fields
