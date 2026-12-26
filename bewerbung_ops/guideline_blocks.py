"""Leitlinien einer Rolle als Abschnitt einer Übergabe."""

from .translation import sheet_language


def role_guidelines(turn, role, heading):
    """Leitlinien der Rolle: die des Pakets, dahinter die des Menschen.

    In ``auswahl`` ist die Sprache ohne ``--sprache`` noch offen: Dann
    stehen die Texte aller Sprachordner da, sonst nur der Text der
    Sprache der Bewerbung. Ohne Text dieser Sprache gilt der der Sprache
    eines übersetzten Bogens; ohne übersetzten Bogen keiner.
    """
    guidelines = turn.data["leitlinien"][role]
    if turn.state == "auswahl":
        language = (turn.data.get("bewerbung") or {}).get("sprache")
    else:
        language = turn.data["sprache"]
        if language not in guidelines["sprachen"]:
            language = (
                sheet_language(turn.data.get("translation")) or language
            )
    lines = ["", f"## {heading}", "", guidelines["paket"].strip()]
    for folder, text in guidelines["sprachen"].items():
        if language in (None, folder):
            lines += [
                "", f"### Leitlinien des Menschen ({folder})", "",
                text.strip(),
            ]
    return lines
