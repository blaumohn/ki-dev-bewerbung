"""Kontextblöcke zu Sprache, Stellentitel und Lebenslauf-Änderungen."""

from .resume_changes import report_lines


def language(turn):
    """Die Sprache der Bewerbung; der Auswähler bestimmt sie, wenn frei."""
    head = ["", "## Sprache der Bewerbung", ""]
    if turn.state != "auswahl":
        return [*head, (
            f"{turn.data['sprache']}: Schreibe alle Texte in dieser "
            "Sprache, auch die E-Mail."
        )]
    given = (turn.data.get("bewerbung") or {}).get("sprache")
    if given is not None:
        return [*head, f"{given} (vom Menschen vorgegeben)"]
    known = ", ".join(turn.data.get("sprachen") or ())
    return [*head, (
        "Nicht vorgegeben: Nenne in sprache die, in der die Stelle die "
        f"Bewerbung erwartet. Möglich: {known}"
    )]


def job_title(turn):
    """Der Stellentitel aus ``--titel``; ohne: nichts."""
    title = turn.data.get("job_title")
    if title is None:
        return []
    return [
        "", "## Stellentitel vom Menschen", "",
        f"{title} (gilt, wenn die Stelle selbst keinen nennt)",
    ]


def resume_changes(turn):
    """Änderungen am Lebenslauf für Prüfer und Freigabe; ohne: nichts."""
    report = turn.data.get("resume_changes")
    if not report:
        return []
    return [
        "", "## Änderungen am Lebenslauf für diese Stelle",
        *report_lines(report),
    ]
