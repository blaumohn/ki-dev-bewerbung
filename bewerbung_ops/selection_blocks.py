"""Kontextblock der Dateiliste für den Auswähler."""


def selection_files(turn):
    """Fassungen, Bögen, Projektdateien und Schemapfad; ohne Dateiinhalt."""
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
    if files["schema"] is not None:
        lines += ["", "## Lebenslauf-Schema", "", files["schema"]]
    return lines


def _entries(files, label):
    return [
        f"- {file['path']} ({label}: {file['name']}, "
        f"{file['chars']} Zeichen)"
        for file in files
    ]
