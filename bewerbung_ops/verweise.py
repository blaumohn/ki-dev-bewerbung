"""Verweise wie ``web:stationen.1``: Datei, Doppelpunkt, Weg; ohne KI."""


def aufloesen(dateien, verweis):
    """(Datei, Weg, Wert) zum Verweis oder ``None``.

    Im Weg sind Listenpositionen Zahlen; ein Verweis nennt sie ohne
    führende Null.
    """
    datei, doppelpunkt, pfad = verweis.partition(":")
    if not doppelpunkt or datei not in dateien:
        return None
    wert, weg = dateien[datei], []
    for teil in pfad.split(".") if pfad else ():
        schritt = _schritt(wert, teil)
        if schritt is None:
            return None
        wert, wegteil = schritt
        weg.append(wegteil)
    return datei, tuple(weg), wert


def _schritt(wert, teil):
    """(Unterwert, Wegteil) oder ``None``, wenn ``teil`` nirgends hinführt."""
    if isinstance(wert, dict):
        return (wert[teil], teil) if teil in wert else None
    if isinstance(wert, list) and _ist_listenposition(teil, len(wert)):
        return wert[int(teil)], int(teil)
    return None


def _ist_listenposition(teil, laenge):
    return (
        teil.isdecimal() and teil == str(int(teil)) and int(teil) < laenge
    )


def verweis_text(datei, weg):
    return f"{datei}:{'.'.join(map(str, weg))}"
