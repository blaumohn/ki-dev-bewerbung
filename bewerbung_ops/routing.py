"""Wohin es nach den Befunden der Prüfung geht; neutral, ohne Ein-/Ausgabe.

``auswerten``, ``anwenden`` und ``release`` leiten damit gleich: Das Modul
importiert nichts aus dem Paket und kennt nur seine Eingaben.
"""


def route(befunde, bogen, runde, korrekturrunden):
    """Ereignis, Befunde je Rolle und Rundenzähler zu den ``befunde``.

    Ein Befund zur Auswahl geht an die Auswahl, ohne Bogen jeder Befund.
    Sonst zählen Befunde zum Brief eine Runde hoch: Solange ``runde``
    höchstens ``korrekturrunden`` ist, ändert der Schreiber gezielt
    (``ueberarbeiten``), danach der Korrektor (``nachbessern``). Ohne
    Befund ist das Ereignis ``ok``.
    """
    ohne_bogen = bogen is None
    zur_auswahl = [
        b["befund"] for b in befunde if ohne_bogen or b["ziel"] == "auswahl"
    ]
    zum_brief = [
        b["befund"] for b in befunde
        if not ohne_bogen and b["ziel"] == "brief"
    ]
    if zur_auswahl:
        ereignis = "zur_auswahl"
    elif zum_brief:
        runde += 1
        ereignis = korrekturrolle(runde, korrekturrunden)
    else:
        ereignis = "ok"
    return {
        "event": ereignis, "auswahl_befunde": zur_auswahl,
        "brief_befunde": zum_brief, "runde": runde,
    }


def korrekturrolle(runde, korrekturrunden):
    """Ereignis zur Rolle der Runde: Schreiber oder Korrektor."""
    return "ueberarbeiten" if runde <= korrekturrunden else "nachbessern"
