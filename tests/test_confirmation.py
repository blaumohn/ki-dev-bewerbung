"""Rückfrage zu unbelegten Aussagen: Halt, Bestätigen oder Streichen, Ablage."""

import json
import re
import subprocess

import pytest
import yaml
from ablauf_beispiele import ERSTER_BRIEF, UNBELEGT, _ersetzung, _wege
from ablauf_hilfen import (
    ABLAUF,
    KORREKTUR_TEXT,
    OHNE_BEFUND,
    PRUEFER_TEXT,
    SCHREIBER_TEXT,
    VORLAGEN,
    WURZEL,
    _antwort,
    _brief,
    _pruefung,
    _unsupported,
)
from test_start import _zeile, anwender  # noqa: F401  (Fixture)

FREI = "Freier Text."
AUSSAGEN = [_unsupported("brief", UNBELEGT), _unsupported("auswahl", FREI)]
BLOCK = "## Vom Menschen bestätigte Angaben; sie gelten als belegt"


def _strike(quote):
    return f"- Streiche die Aussage „{quote}“; der Mensch hat sie nicht bestätigt."


def _ask(fall, *weitere, aussagen=AUSSAGEN, befunde=(), **rollen):
    """Lauf bis zur Rückfrage; ``weitere`` sind die späteren Prüferantworten."""
    return fall.starte(
        _antwort(), *rollen.pop("auswahl", ()),
        pruefer=(_pruefung(*befunde, unsupported=aussagen), *weitere),
        **{"schreiber": (_brief(ERSTER_BRIEF),), **rollen},
    )


def _answer(fall, nummern):
    return fall.rufe(
        "resume", "lauf", "--answer",
        json.dumps({"event": "decided", "confirmed": nummern}),
    )


def _message(fall):
    """Die letzte Rückfrage, wie der Mensch sie liest."""
    dateien = (fall.laufordner / "inbox").glob("*.md")
    letzte = max(dateien, key=lambda p: int(re.search(r":(\d+)-", p.name)[1]))
    return letzte.read_text("utf-8")


def _entries(fall):
    return yaml.safe_load(fall.confirmed_file.read_text("utf-8"))


def test_unbelegte_aussage_haelt_mit_nummerierter_message(fall):
    status = _ask(fall)

    assert (status["status"], status["state"]) == (
        "awaiting_input", "confirmation",
    )
    assert status["answers"] == ["decided"]
    meldung = _message(fall)
    assert f"1. Anschreiben oder E-Mail:\n\n    {UNBELEGT}\n" in meldung
    assert f"2. Belege oder freie Texte:\n\n    {FREI}" in meldung
    assert BLOCK not in fall.uebergaben(PRUEFER_TEXT)[0]
    assert not fall.confirmed_file.exists()


def test_all_confirmed_goes_to_approval_with_only_the_letter_check(fall):
    aufrufe = _ask(fall)["usage"]["calls"]

    status = _answer(fall, [1, 2])

    assert status["state"] == "freigabe"
    # Nur die Fragenliste zum Brief und der Leser ohne Vorwissen rufen die
    # KI; Auswahl, Schreiber und Prüfer nicht.
    assert status["usage"]["calls"] == aufrufe + 2
    assert _entries(fall) == [{"text": UNBELEGT}, {"text": FREI}]
    ablauf = json.loads((fall.ordner / "eingabe/ablauf.json").read_text("utf-8"))
    assert ablauf["confirmed_file"] == str(fall.confirmed_file)
    assert _wege(fall)[-7:] == [
        ("confirmation", "decided", "decision"),
        ("decision", "ok", "letter_gate"),
        ("letter_gate", "with_letter", "letter_check"),
        ("letter_check", "done", "letter_check_result"),
        ("letter_check_result", "ok", "blind_read"),
        ("blind_read", "done", "blind_result"),
        ("blind_result", "done", "freigabe"),
    ]


def test_float_number_asks_again_without_crash(fall):
    # ki-dev lässt 1.0 als ganze Zahl durch; decide fängt es ab.
    _ask(fall)

    status = _answer(fall, [1.0])

    assert (status["status"], status["state"]) == (
        "awaiting_input", "confirmation",
    )
    assert "- Die Nummern müssen ganze Zahlen" in _message(fall)
    assert not fall.confirmed_file.parent.exists()
    assert _answer(fall, [1, 2])["state"] == "freigabe"


def test_unnamed_selection_claim_goes_back_to_selection(fall):
    _ask(
        fall, OHNE_BEFUND, auswahl=(_antwort("Zweiter."),),
        schreiber=(_brief(ERSTER_BRIEF),) * 2,
    )

    status = _answer(fall, [1])

    assert status["state"] == "freigabe"
    assert _entries(fall) == [{"text": UNBELEGT}]
    zweite = fall.uebergaben()[1]
    assert _strike(FREI) in zweite
    assert _strike(UNBELEGT) not in zweite
    assert ("decision", "zur_auswahl", "auswahl") in _wege(fall)
    # Auswahl, Schreiber und Prüfer lesen die bestätigte Angabe als belegt.
    angabe = f"{BLOCK}\n\n    {UNBELEGT}"
    ersteauswahl, zweiteauswahl = fall.uebergaben()
    assert BLOCK not in ersteauswahl
    assert angabe in zweiteauswahl
    assert all(angabe in t for t in fall.uebergaben(SCHREIBER_TEXT)[1:])
    assert angabe in fall.uebergaben(PRUEFER_TEXT)[1]


def test_unnamed_letter_claim_goes_to_writer(fall):
    aussagen = [_unsupported("brief", UNBELEGT)]
    ersetzung = _ersetzung((UNBELEGT, "Ich half Teams."))
    _ask(
        fall, OHNE_BEFUND, aussagen=aussagen,
        schreiber=(_brief(ERSTER_BRIEF), ersetzung),
    )

    status = _answer(fall, [])

    assert status["state"] == "freigabe"
    assert not fall.confirmed_file.exists()
    korrektur = fall.uebergaben(KORREKTUR_TEXT)
    assert len(korrektur) == 1
    assert _strike(UNBELEGT) in korrektur[0]
    assert ("decision", "ueberarbeiten", "ueberarbeitung") in _wege(fall)


def test_other_findings_route_as_before_after_decision(fall):
    zusatz = {"ziel": "brief", "befund": "Satz zwei ist zu lang."}
    ersetzung = _ersetzung(("Ich mag Python.", "Ich mag Dienste."))
    _ask(
        fall, OHNE_BEFUND, aussagen=[_unsupported("brief", UNBELEGT)],
        befunde=(zusatz,), schreiber=(_brief(ERSTER_BRIEF), ersetzung),
    )

    status = _answer(fall, [1])

    assert status["state"] == "freigabe"
    [korrektur] = fall.uebergaben(KORREKTUR_TEXT)
    assert "- Satz zwei ist zu lang." in korrektur
    assert "Streiche die Aussage" not in korrektur
    # Prüfer und Schreiber lesen die bestätigte Angabe als belegt.
    ersterpruefer, zweiter = fall.uebergaben(PRUEFER_TEXT)
    assert BLOCK not in ersterpruefer
    assert f"{BLOCK}\n\n    {UNBELEGT}" in zweiter
    assert f"{BLOCK}\n\n    {UNBELEGT}" in korrektur


def _reject(fall, antwort):
    ergebnis = subprocess.run(
        ["ki-dev", "-f", str(ABLAUF), "resume", "lauf",
         "--answer", json.dumps(antwort), "--runs-dir", str(fall.laeufe)],
        cwd=fall.ordner, env=fall.env, capture_output=True, text=True,
        check=False, timeout=120,
    )
    assert ergebnis.returncode != 0
    assert "confirmed" in ergebnis.stdout + ergebnis.stderr


@pytest.mark.parametrize(
    "antwort",
    [{"event": "decided"}, {"event": "decided", "confirmed": [1, 1]},
     {"event": "decided", "confirmed": [0]},
     {"event": "decided", "confirmed": [1.5]},
     {"event": "decided", "confirmed": ["1"]},
     {"event": "decided", "confirmed": 1}],
    ids=["ohne", "doppelt", "null", "bruch", "text", "keine-liste"],
)
def test_invalid_answer_is_rejected_and_run_stays(fall, antwort):
    aufrufe = _ask(fall)["usage"]["calls"]

    _reject(fall, antwort)

    assert not fall.confirmed_file.exists()
    status = _answer(fall, [1, 2])
    # Eine abgewiesene Antwort kostet nichts; danach nur die beiden Leser.
    assert (status["state"], status["usage"]["calls"]) == (
        "freigabe", aufrufe + 2,
    )


@pytest.mark.parametrize("nummern", [[3], [1, 3]], ids=["nur", "mit-gültiger"])
def test_number_above_claim_count_asks_again(fall, nummern):
    _ask(fall)

    status = _answer(fall, nummern)

    assert (status["status"], status["state"]) == (
        "awaiting_input", "confirmation",
    )
    assert "- Die Nummer 3 gibt es nicht" in _message(fall)
    assert f"1. Anschreiben oder E-Mail:\n\n    {UNBELEGT}" in _message(fall)
    assert not fall.confirmed_file.exists()
    assert not fall.confirmed_file.parent.exists()
    assert _answer(fall, [1, 2])["state"] == "freigabe"
    assert _entries(fall) == [{"text": UNBELEGT}, {"text": FREI}]


GEHEIM = "Geheimer Eintrag."


@pytest.mark.parametrize(
    ("inhalt", "feldpfad"),
    [
        ([{"text": ""}], "confirmed.0.text"),
        ([{"txt": GEHEIM}], "confirmed.0.text: fehlt"),
        ([{"text": GEHEIM, "extra": 1}], "confirmed.0.extra: unbekanntes Feld"),
        ([{"text": 5}], "confirmed.0.text"),
        ({"text": GEHEIM}, "confirmed: Liste erwartet"),
    ],
)
def test_invalid_file_aborts_and_stays_unchanged(
    fall, inhalt, feldpfad,
):
    _ask(fall)
    fall.confirmed_file.parent.mkdir()
    fall.confirmed_file.write_text(yaml.safe_dump(inhalt), "utf-8")
    vorher = fall.confirmed_file.read_bytes()

    status = _answer(fall, [1])

    meldung = json.dumps(status, ensure_ascii=False)
    assert status["status"] != "awaiting_input"
    assert str(fall.confirmed_file) in meldung
    assert feldpfad in meldung
    assert GEHEIM not in meldung
    assert fall.confirmed_file.read_bytes() == vorher
    assert [p.name for p in fall.confirmed_file.parent.iterdir()] == [
        fall.confirmed_file.name,
    ]


def _break_file(fall, inhalt):
    _ask(fall)
    fall.confirmed_file.parent.mkdir()
    fall.confirmed_file.write_bytes(inhalt)


@pytest.mark.parametrize(
    "inhalt",
    [f"text: [{GEHEIM}\n".encode(), b"- text: \xff\xfe\n"],
    ids=["yaml-syntax", "kein-utf8"],
)
def test_unreadable_file_names_file_without_value_and_stays(fall, inhalt):
    _break_file(fall, inhalt)

    status = _answer(fall, [1])

    meldung = json.dumps(status, ensure_ascii=False)
    assert status["status"] != "awaiting_input"
    assert f"{fall.confirmed_file} ist kein gültiges YAML" in meldung
    assert GEHEIM not in meldung
    assert fall.confirmed_file.read_bytes() == inhalt
    assert [p.name for p in fall.confirmed_file.parent.iterdir()] == [
        fall.confirmed_file.name,
    ]


def test_directory_instead_of_file_names_file_and_stays(fall):
    _ask(fall)
    fall.confirmed_file.mkdir(parents=True)

    status = _answer(fall, [1])

    assert status["status"] != "awaiting_input"
    assert f"{fall.confirmed_file} nicht lesbar" in json.dumps(
        status, ensure_ascii=False
    )
    assert list(fall.confirmed_file.iterdir()) == []


def test_vorhandene_entries_bleiben_und_nichts_wird_doppelt(fall):
    _ask(fall)
    fall.confirmed_file.parent.mkdir()
    fall.confirmed_file.write_text(
        yaml.safe_dump([{"text": "Alt."}, {"text": UNBELEGT}]), "utf-8"
    )

    _answer(fall, [1, 2])

    assert _entries(fall) == [
        {"text": "Alt."}, {"text": UNBELEGT}, {"text": FREI},
    ]


def test_start_shows_confirmation_answer_without_confirming(anwender):  # noqa: F811
    ergebnis = anwender.starte()

    zeile = _zeile(ergebnis.stdout, "Rückfrage")
    assert "resume 0001 --answer" in zeile
    assert '{"event": "decided", "confirmed": []}' in zeile


def test_reviewer_template_and_readme_describe_confirmation():
    pruefer = " ".join((VORLAGEN / "pruefer.txt").read_text("utf-8").split())
    assert "unsupported" in pruefer
    assert '"unsupported": [{"target": "brief", "quote": "…"}]' in pruefer
    readme = (WURZEL / "README.md").read_text("utf-8")
    beispiel = '--answer \'{"event": "decided", "confirmed": []}\''
    assert beispiel in readme
    assert "DATENORDNER/confirmed/NNNN.yaml" in readme
    freigabe = (VORLAGEN / "freigabe.txt").read_text("utf-8")
    assert "Rückfrage statt zu einem Befund an den Schreiber" in " ".join(
        freigabe.split()
    )
    assert "Rückfrage" in readme
