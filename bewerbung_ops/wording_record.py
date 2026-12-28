"""Die Abstimmung vollständig als Datei für den Menschen; ohne KI.

Der Halt zeigt nur das Nötige zur Wahl (``wording_proposals``). Alles steht
in ``ausgabe/abstimmung.md``; die Datei ist nur zum Lesen, kein Schritt
liest sie.
"""

from .block_teile import indented
from .concerns import open_hit_lines
from .replaced_claims import agreed_lines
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
        lines += _question_lines(wording, draft, data["replaced_claims"])
        for number, version in enumerate(wording["versions"], 1):
            lines += [
                "", f"### Frage {wording['number']}, Fassung {number}",
                *_version_lines(version),
                *_open_hits(version["id"], data["concern_hits"]),
                *reading_lines(version["id"], data["text_readings"]),
            ]
    abstimmung_schreiben(context.workdir, "\n".join(lines) + "\n")
    return {
        "event": "done",
        "wording_file": f"{AUSGABE_ORDNER}/{ABSTIMMUNG_DATEI}",
    }


def _question_lines(wording, draft, replaced):
    return [
        "", f"## Frage {wording['number']} ({draft['kind']})",
        "", *indented(draft["question"]),
        *(agreed_lines(wording["number"], replaced) or _answer_lines(draft)),
        *_optional("Dein Einwand:", draft, "concern"),
        "", "Es fehlt:", "", *indented(missing_text(wording)),
        *_optional("So verstanden:", wording, "criticized"),
    ]


def _answer_lines(draft):
    """Die Antwort; zu einem Einwand der gewählte Vorschlag."""
    label = "Gewählter Vorschlag:" if "concern" in draft else "Deine Antwort:"
    return ["", label, "", *indented(draft["answer"])]


def _optional(label, entry, key):
    """Die Angabe mit Namen; nur zu einem Einwand gibt es sie."""
    return ["", label, "", *indented(entry[key])] if key in entry else []


def _open_hits(version_id, hits):
    lines = open_hit_lines(version_id, hits)
    return ["", *lines] if lines else []


def _version_lines(version):
    return [
        "", "Absicht:", "", *indented(version["intent"]),
        "", "Stelle der Anzeige:", "", *indented(version["job_quote"]),
        *_optional("Behebt den Einwand so:", version, "remedy"),
        "", "Wortlaut:", "", *indented(version["wording"]),
    ]
