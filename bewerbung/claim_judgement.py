"""Befehl ``urteil``: eine Aussage zeigen oder über sie urteilen, ohne KI."""

import os
import sys

from bewerbung_ops.objects import (
    KINDS,
    OBJECT_ID,
    read_object,
    today,
    write_object,
)
from bewerbung_ops.quotes import normalized

from .daten import StartFehler
from .object_index import read_all

# Felder einer Quelle in der Anzeige.
_SHOWN = ("typ", "titel", "ordner", "fundstelle", "frage", "zitat", "gefunden")


def show(orte, claim_id):
    """Text, Status, Quellen und Zitate; Exitcode 1, wenn eine Quelle fehlt."""
    claim = _read_claim(orte.daten, claim_id)
    print(f"aussage:{claim_id}")
    print(f"Text: {claim['text']}")
    print(f"Status: {claim['status']}")
    for former in claim.get("frueher", []):
        print(f"Früher: {former}")
    if "urteil" in claim:
        print(f"Urteil vom {claim['urteil']['datum']}: {claim['urteil']['grund']}")
    errors = []
    for reference in claim.get("quellen", []):
        print(f"Quelle: {reference}")
        kind, _, object_id = reference.partition(":")
        if kind != "quelle":
            continue
        try:
            source = _read(orte.daten, kind, object_id)
        except ValueError as error:
            errors.append(str(error))
            continue
        for name in _SHOWN:
            if name in source:
                print(f"  {name}: {source[name]}")
    sys.stdout.flush()
    for error in errors:
        print(f"Fehler: {error}", file=sys.stderr)
    return 1 if errors else 0


def judge(orte, claim_id, status, reason, text=None):
    """Status und Urteil von heute speichern, mit ``text`` neuer Wortlaut.

    Der alte Wortlaut bleibt unter ``frueher``.
    """
    if status is None:
        raise StartFehler(
            "--grund und --text gelten nur mit --bestaetigt oder --abgelehnt"
        )
    if reason is None or not reason.strip():
        raise StartFehler("ein Urteil braucht --grund mit Text")
    claim = _read_claim(orte.daten, claim_id)
    if text is not None:
        _check_wording(orte.daten, claim_id, text)
        claim = _reworded(claim, text)
    judgement = {"grund": reason, "datum": today()}
    path = write_object(
        orte.daten, {**claim, "status": status, "urteil": judgement},
    )
    print(f"aussage:{claim_id}: {status}, {path}", flush=True)
    return 0


def _read_claim(data_folder, claim_id):
    try:
        return _read(data_folder, "aussage", claim_id)
    except ValueError as error:
        raise StartFehler(str(error)) from error


def _read(data_folder, kind, object_id):
    """Das Objekt; ein fehlendes ist ein ``ValueError`` mit seiner Kennung."""
    file = KINDS[kind].path(object_id)
    path = data_folder / file
    if not OBJECT_ID.fullmatch(object_id) or not os.path.lexists(path):
        raise ValueError(f"{kind}:{object_id} gibt es nicht")
    return read_object(kind, object_id, path, file)


def _reworded(claim, text):
    """Die Aussage mit neuem Wortlaut; der heutige steht nie in ``frueher``."""
    former = [
        old for old in (*claim.get("frueher", []), claim["text"])
        if normalized(old) != normalized(text)
    ]
    reworded = {**claim, "text": text, "frueher": former}
    if not former:
        del reworded["frueher"]
    return reworded


def _check_wording(data_folder, claim_id, text):
    """Ein neuer Wortlaut hat Text und gehört keiner anderen Aussage."""
    if not text.strip():
        raise StartFehler("--text ist leer")
    for other in read_all(data_folder, ("aussage",)).objects:
        same = normalized(other.data["text"]) == normalized(text)
        if same and other.id != claim_id:
            raise StartFehler(
                f"den Wortlaut hat schon aussage:{other.id}; urteile dort"
            )
