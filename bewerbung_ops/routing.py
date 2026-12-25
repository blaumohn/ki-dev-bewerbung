"""Wohin es nach den Befunden der Prüfung geht; neutral, ohne Ein-/Ausgabe.

``auswerten``, ``anwenden`` und ``release`` leiten damit gleich: Das Modul
importiert nichts aus dem Paket und kennt nur seine Eingaben.
"""


def route(befunde, bogen, runde, korrekturrunden, from_reader=False):
    """Ereignis, Befunde je Rolle und Rundenzähler zu den ``befunde``.

    Ein Befund zur Auswahl geht an die Auswahl, ohne Bogen jeder Befund.
    Sonst zählen Befunde zum Brief eine Runde hoch: Solange ``runde``
    höchstens ``korrekturrunden`` ist, ändert der Schreiber gezielt
    (``ueberarbeiten``), danach der Korrektor (``nachbessern``). Befunde
    aus Fragenliste und HR-Lesung (``from_reader``) zählen auch eine Runde,
    gehen aber immer an den Schreiber. Ohne Befund ist das Ereignis ``ok``.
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
        ereignis = korrekturrolle(runde, korrekturrunden, from_reader)
    else:
        ereignis = "ok"
    return {
        "event": ereignis, "auswahl_befunde": zur_auswahl,
        "brief_befunde": zum_brief, "runde": runde,
    }


def korrekturrolle(runde, korrekturrunden, from_reader=False):
    """Ereignis zur Rolle der Runde: Schreiber oder Korrektor.

    Einwände und Alarme (``from_reader``) behebt immer der Schreiber.
    """
    if from_reader or runde <= korrekturrunden:
        return "ueberarbeiten"
    return "nachbessern"
