"""Kontextblöcke der Übersetzung: Anfrage, Befunde, Quelle und Text."""


def translation_request(turn):
    """Die Verweise mit ihrer Quelle, die der Übersetzer übersetzt."""
    request = turn.data["translation_request"]
    lines = ["", f"## Zu übersetzen in die Sprache {request['language']}"]
    for ref, entry in request["entries"].items():
        lines += [
            "", f"### {ref} (Quelle: {entry['source_language']})", "",
            entry["source"],
        ]
    return lines


def translation_findings(turn):
    findings = turn.data.get("translation_findings") or []
    if not findings:
        return []
    return [
        "", "## Befunde zu deiner letzten Übersetzung", "",
        *(f"- {finding}" for finding in findings),
    ]


def translations(turn):
    """Je übersetztem Verweis Quelle und Übersetzung; ohne: nichts."""
    translation = turn.data.get("translation")
    if translation is None:
        return []
    language = translation["language"]
    lines = [
        "", f"## Übersetzt in die Sprache {language}", "",
        (
            "Die Kontrolle hat Verweise, Zahlen und Platzhalter geprüft, "
            "nicht die Bedeutung; vergleiche Quelle und Übersetzung."
        ),
    ]
    for ref, entry in translation["entries"].items():
        lines += [
            "", f"### {ref}", "", f"Quelle ({entry['source_language']}):",
            "", entry["source"], "", f"Übersetzung ({language}):", "",
            entry["text"],
        ]
    return lines


def phrase_notice(turn):
    """Ob eine Floskelliste der Sprache den übersetzten Lauf geprüft hat."""
    language = turn.data["sprache"]
    if turn.data.get("translation") is None or language in turn.data[
        "floskeln"
    ]:
        return []
    return ["", (
        f"Keine Floskelliste der Sprache {language} hat den Brief geprüft: "
        f"anschreiben/{language}/floskeln.txt fehlt, und die Liste einer "
        "anderen Sprache gilt nicht für Übersetztes."
    )]


def language_source(turn):
    """Die Sprache der Bewerbung und ihre Fundstelle in der Anzeige."""
    quote = turn.data.get("language_quote")
    if not quote:
        return []
    found = "" if quote in turn.data["stelle"] else (
        " (steht so nicht in der Anzeige)"
    )
    return ["", (
        f"Sprache der Bewerbung: {turn.data['sprache']}; Fundstelle in der "
        f"Anzeige: „{quote}“{found}"
    )]


TRANSLATION_BLOCKS = {
    "translation_request": translation_request,
    "translation_findings": translation_findings,
    "translations": translations,
    "phrase_notice": phrase_notice,
    "language_source": language_source,
}
