"""Kontextblock der Dateiliste für den Auswähler."""


def selection_files(turn):
    """Fassungen, Bögen, Projektdateien, offene Aussagen und Schemapfad.

    Ohne Dateiinhalt. Laufdaten von vor der Ablage haben kein ``claims``.
    """
    files = turn.data["selection_files"]
    lines = [
        "", "## Lebenslauf-Fassungen", "",
        *_entries(files["resumes"], "Vorsatz"),
        "", "## Anschreiben-Bögen", "",
        *_entries(files["letters"], "Name"),
    ]
    if files["projects"]:
        lines += [
            "", "## Projektdateien", "", *_entries(files["projects"], "Name"),
        ]
    if files.get("claims"):
        lines += [
            "", "## Offene Aussagen: nur Vorschlag einer Vorabfrage, nie Beleg",
            "", *_entries(files["claims"], "Name"),
        ]
    if files["schema"] is not None:
        lines += ["", "## Lebenslauf-Schema", "", files["schema"]]
    return lines


def _entries(files, label):
    return [
        f"- {file['path']} ({label}: {file['name']}, "
        f"{file['chars']} Zeichen)"
        for file in files
    ]
