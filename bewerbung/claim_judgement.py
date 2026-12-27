"""Befehl ``urteil``: eine Aussage zeigen oder über sie urteilen, ohne KI."""

import sys

from bewerbung_ops.objects import read_object, read_objects, today, write_objects
from bewerbung_ops.quotes import normalized

from .daten import StartFehler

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
        if not reference.startswith("quelle:"):
            continue
        try:
            source = read_object(orte.daten, reference)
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
    judgement = {"grund": reason, "datum": today()}
    try:
        if text is not None:
            _check_wording(orte.daten, claim_id, text)
            claim = _reworded(claim, text)
        write_objects(
            orte.daten, [{**claim, "status": status, "urteil": judgement}],
        )
    except ValueError as error:
        raise StartFehler(str(error)) from error
    print(f"aussage:{claim_id}: {status}", flush=True)
    return 0


def _read_claim(data_folder, claim_id):
    try:
        return read_object(data_folder, f"aussage:{claim_id}")
    except ValueError as error:
        raise StartFehler(str(error)) from error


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
    (claims,) = read_objects(data_folder, "aussage")
    for other_id, other in claims.items():
        same = normalized(other["text"]) == normalized(text)
        if same and other_id != claim_id:
            raise StartFehler(
                f"den Wortlaut hat schon aussage:{other_id}; urteile dort"
            )
