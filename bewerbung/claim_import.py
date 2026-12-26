"""Befehl ``uebernehmen``: den Eingang als Aussagen ablegen, ohne KI.

Aus ``confirmed/``, ``angaben/`` und ``antworten/`` entstehen Objekte unter
``aussagen/`` und ``quellen/``; der Eingang bleibt, wie er ist. Der Text ist
der Schlüssel einer Aussage. Hat der Mensch mit ``urteil`` geurteilt, ändert
die Übernahme die Aussage nicht mehr; sonst steigt der Status nur, von offen
über bestätigt zu abgelehnt. Die Ausgabe nennt Kennungen und Dateien, nie den
Text einer Aussage.
"""

from collections import Counter
from dataclasses import dataclass, field

from bewerbung_ops.objects import (
    CONFIRMED,
    KINDS,
    OPEN,
    REJECTED,
    object_files,
    write_object,
)
from bewerbung_ops.quotes import normalized

from .claim_entries import read_inputs
from .claim_origin import short_hash, source_object, with_finding
from .daten import StartFehler
from .object_index import read_all
from .text_values import SourceError

# Der Status aus mehreren Einträgen ist der letzte, der vorkommt.
_RANK = (OPEN, CONFIRMED, REJECTED)
_LABELS = {OPEN: "offen", CONFIRMED: "bestätigt", REJECTED: "abgelehnt"}


@dataclass(frozen=True)
class Stored:
    """Der Bestand der Ablage: Aussagen je Kennung, vorhandene Verweise."""

    claims: dict
    sources: set
    projects: set


@dataclass
class Plan:
    """Was zu schreiben und zu melden ist."""

    sources: dict = field(default_factory=dict)
    claims: list = field(default_factory=list)
    created: Counter = field(default_factory=Counter)
    raised: Counter = field(default_factory=Counter)
    conflicts: list = field(default_factory=list)
    unread: list = field(default_factory=list)


def import_claims(orte):
    """Exitcode 0, wenn der Eingang übernommen ist.

    Ist eine Datei im Eingang oder in der Ablage ungültig, hält der Befehl
    vor dem Schreiben.
    """
    try:
        stored = _stored(orte.daten)
        plan = _plan(read_inputs(orte.daten), stored, orte.quellen)
    except ValueError as error:
        raise StartFehler(f"{error}; nichts geschrieben") from error
    _write(orte.daten, plan)
    _report(plan)
    return 0


def _stored(data_folder):
    index = read_all(data_folder, ("quelle", "aussage"))
    if index.errors:
        raise ValueError("; ".join(index.errors))
    folder = KINDS["projekt"].folder
    projects = object_files("projekt", data_folder / folder, folder)
    return Stored(
        {o.id: o.data for o in index.objects if o.kind == "aussage"},
        {o.id for o in index.objects if o.kind == "quelle"},
        {name for name, _path in projects},
    )


def _plan(entries, stored, folders):
    plan = Plan()
    for claim_id, group in _grouped(entries, stored.claims).items():
        claim = stored.claims.get(claim_id)
        if claim is not None and "urteil" in claim:
            continue
        status = max((entry.status for entry in group), key=_RANK.index)
        _note_conflict(plan, claim_id, group)
        if claim is None:
            plan.created[status] += 1
            claim = _new_claim(claim_id, group, stored.projects)
        elif _RANK.index(status) > _RANK.index(claim["status"]):
            plan.raised[status] += 1
        else:
            continue
        sources = [
            _plan_source(plan, claim_id, entry, stored, folders)
            for entry in group
        ]
        plan.claims.append({
            **claim, "status": status,
            "quellen": list(dict.fromkeys([*claim.get("quellen", []), *sources])),
        })
    return plan


def _grouped(entries, claims):
    """Kennung der Aussage → ihre Einträge.

    Ein Text gehört zur vorhandenen Aussage, die ihn hat oder früher hatte,
    gleich mit welcher Kennung; darum kommt ein ersetzter Wortlaut nicht
    wieder. Sonst ist die Kennung der Hash des Texts.
    """
    known = _known_texts(claims)
    groups = {}
    for entry in entries:
        text = normalized(entry.text)
        claim_id = known.get(text) or short_hash(text)
        groups.setdefault(claim_id, []).append(entry)
    return groups


def _known_texts(claims):
    """Text → Kennung; der heutige Wortlaut geht einem früheren vor."""
    former = {
        normalized(text): claim_id
        for claim_id, claim in claims.items() for text in claim.get("frueher", [])
    }
    current = {normalized(c["text"]): claim_id for claim_id, c in claims.items()}
    return {**former, **current}


def _note_conflict(plan, claim_id, group):
    """Einen bestätigten und abgelehnten Text mit seinen Dateien vormerken."""
    confirmed, rejected = (
        ", ".join(dict.fromkeys(e.judged_in for e in group if e.status == status))
        for status in (CONFIRMED, REJECTED)
    )
    if confirmed and rejected:
        plan.conflicts.append(
            f"aussage:{claim_id}: bestätigt in {confirmed}, abgelehnt in "
            f"{rejected}; es gilt abgelehnt"
        )


def _new_claim(claim_id, group, projects):
    """Die Aussage ohne Quellen; je Feld zählt der erste Eintrag damit."""
    claim = {"art": "aussage", "id": claim_id, "text": group[0].text, "status": OPEN}
    scopes = [e.details["umfang"] for e in group if "umfang" in e.details]
    references = [r for e in group if (r := _project(e, projects)) is not None]
    if scopes:
        claim["umfang"] = scopes[0]
    if references:
        claim["projekt"] = references[0]
    return claim


def _project(entry, projects):
    """Verweis auf das Projekt des Eintrags, wenn es seine Datei gibt."""
    name = entry.details.get("projekt")
    return f"projekt:{name}" if name in projects else None


def _plan_source(plan, claim_id, entry, stored, folders):
    """Verweis auf die Quelle des Eintrags; eine neue kommt in den Plan."""
    source = source_object(entry, _project(entry, stored.projects), folders)
    reference = f"quelle:{source['id']}"
    if source["id"] not in stored.sources and source["id"] not in plan.sources:
        try:
            source = with_finding(source, folders)
        except SourceError as error:
            plan.unread.append(f"aussage:{claim_id}: {reference}: {error}")
        plan.sources[source["id"]] = source
    return reference


def _write(data_folder, plan):
    """Quellen zuerst: Ein Abbruch lässt keinen Verweis ins Leere."""
    for data in (*plan.sources.values(), *plan.claims):
        write_object(data_folder, data)


def _report(plan):
    for line in plan.unread:
        print(f"Zitat nicht geprüft: {line}")
    for line in plan.conflicts:
        print(f"Widerspruch: {line}")
    parts = ", ".join(f"{_LABELS[s]} {plan.created[s]}" for s in _RANK)
    print(f"Neue Aussagen: {plan.created.total()} ({parts})")
    print(f"Vorhandene, jetzt bestätigt: {plan.raised[CONFIRMED]}")
    print(f"Vorhandene, jetzt abgelehnt: {plan.raised[REJECTED]}")
    print(f"Widersprüchlich: {len(plan.conflicts)}", flush=True)
