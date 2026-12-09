"""Belege des Vorschlags gegen die Lebenslauf-Daten prüfen; ohne KI."""

_FEHLT = object()


def befunde(vorschlag, lebenslauf, gebaut=None):
    """Belege prüfen; eine leere Liste heißt in Ordnung.

    ``lebenslauf`` sind die Daten je Datei; ein Beleg nennt die Datei
    wie ein Verweis, etwa ``lebenslauf:profil.jahre_python``.

    ``gebaut`` ordnet jedem Einzelwert der gebauten Fassung seinen
    Verweis in der Quelle zu (ein freier Platz hat seinen Text). Ist es
    gegeben, muss jeder Beleg ein solcher Wert sein: ein Eintrag, der in
    die gebaute Fassung kommt, mit ihrem Wert.

    Die Belegprüfung erfasst nur die Aussagen des Vorschlags, nicht den
    freien Text des Anschreibens.
    """
    return _beleg_befunde(vorschlag, lebenslauf, gebaut)


def _beleg_befunde(vorschlag, lebenslauf, gebaut):
    aussagen = vorschlag.get("aussagen")
    if not aussagen:
        return ["Der Vorschlag enthält keine Aussage."]
    ergebnis = []
    for aussage in aussagen:
        text, beleg = aussage["text"], aussage["beleg"]
        datei = beleg.partition(":")[0]
        if ":" not in beleg or datei not in lebenslauf:
            ergebnis.append(
                f"Aussage „{text}“: Beleg {beleg} nennt keine Datei der "
                "Lebenslauf-Daten; ein Beleg sieht aus wie "
                "datei:weg.zum.eintrag."
            )
            continue
        eintrag = _beleg_eintrag(lebenslauf, beleg)
        if eintrag is not None and gebaut is not None:
            if beleg in gebaut:
                eintrag = (gebaut[beleg],)
            elif not isinstance(eintrag[0], (dict, list)):
                ergebnis.append(
                    f"Aussage „{text}“: Beleg {beleg} kommt nicht in die "
                    "gebaute Fassung (ausgabe/lebenslauf.yaml); belege "
                    "nur Einträge aus der Grundlage, aus gewählten "
                    "Elementen oder freie Texte."
                )
                continue
        if eintrag is None:
            ergebnis.append(
                f"Aussage „{text}“: Beleg {beleg} fehlt in den "
                "Lebenslauf-Daten."
            )
        elif (eintrag := eintrag[0]) != aussage["wert"]:
            ergebnis.append(
                f"Aussage „{text}“: Beleg {beleg} hat den Wert "
                f"{eintrag!r}, nicht {aussage['wert']!r}."
            )
    return ergebnis


def _beleg_eintrag(dateien, beleg):
    """Eintrag zum Beleg ``datei:pfad`` oder ``None``, wenn er fehlt."""
    datei, doppelpunkt, pfad = beleg.partition(":")
    if not doppelpunkt or datei not in dateien:
        return None
    eintrag = _eintrag(dateien[datei], pfad)
    return None if eintrag is _FEHLT else (eintrag,)


def _eintrag(daten, pfad):
    """Eintrag zum Punktpfad; Listen werden über die Position erreicht."""
    for teil in pfad.split("."):
        if isinstance(daten, dict) and teil in daten:
            daten = daten[teil]
        elif (
            isinstance(daten, list)
            and teil.isdecimal()
            and int(teil) < len(daten)
        ):
            daten = daten[int(teil)]
        else:
            return _FEHLT
    return daten
