"""Die Abstimmung vollständig als Datei für den Menschen; ohne KI.

Der Halt zeigt nur das Nötige zur Wahl (``wording_proposals``). Alles steht
in ``ausgabe/abstimmung.md``; die Datei ist nur zum Lesen, kein Schritt
liest sie.
"""

from .block_teile import indented
from .store import ABSTIMMUNG_DATEI, AUSGABE_ORDNER, abstimmung_schreiben
from .wording_reads import reading_lines
from .wordings import missing_text


def record_wordings(context):
    """``ausgabe/abstimmung.md`` vor dem Halt der Abstimmung schreiben.

    ``wording_file`` ist ihr Pfad im Arbeitsordner; der Halt nennt ihn.
    """
    data = context.inputs
    lines = ["# Abstimmung deiner Antworten"]
    for wording in data["pre_wordings"]:
        draft = data["pre_drafts"][wording["number"] - 1]
        lines += _question_lines(wording, draft)
        for number, version in enumerate(wording["versions"], 1):
            lines += [
                "", f"### Frage {wording['number']}, Fassung {number}",
                *_version_lines(version),
                *reading_lines(version["id"], data["text_readings"]),
            ]
    abstimmung_schreiben(context.workdir, "\n".join(lines) + "\n")
    return {
        "event": "done",
        "wording_file": f"{AUSGABE_ORDNER}/{ABSTIMMUNG_DATEI}",
    }


def _question_lines(wording, draft):
    return [
        "", f"## Frage {wording['number']} ({draft['kind']})",
        "", *indented(draft["question"]),
        "", "Deine Antwort:", "", *indented(draft["answer"]),
        "", "Es fehlt:", "", *indented(missing_text(wording)),
    ]


def _version_lines(version):
    return [
        "", "Absicht:", "", *indented(version["intent"]),
        "", "Stelle der Anzeige:", "", *indented(version["job_quote"]),
        "", "Wortlaut:", "", *indented(version["wording"]),
    ]
