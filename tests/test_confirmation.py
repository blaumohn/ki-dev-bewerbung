"""Unbelegte Aussagen: Bestätigen oder Streichen an der Freigabe, Ablage."""

import json
import re
import subprocess

import pytest
import yaml
from ablauf_beispiele import (
    ERSTER_BRIEF,
    UNBELEGT,
    _ersetzung,
    _Kontext,
    _wege,
)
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
    _ohne_bogen,
    _pruefung,
    _unsupported,
)
from test_start import _zeile, anwender  # noqa: F401  (Fixture)

from bewerbung_ops import confirm_named, release

FREI = "Freier Text."
AUSSAGEN = [_unsupported("brief", UNBELEGT), _unsupported("auswahl", FREI)]
BLOCK = "## Vom Menschen bestätigte Angaben; sie gelten als belegt"


def _strike(quote):
    """Anfang des Streichbefunds; dahinter steht die Quelle."""
    return f"- Streiche die Aussage „{quote}“; der Mensch hat sie nicht bestätigt."


def _ask(fall, *weitere, aussagen=AUSSAGEN, befunde=(), **rollen):
    """Lauf bis zum ersten Halt; ``weitere`` sind die späteren Prüferantworten."""
    return fall.starte(
        rollen.pop("erste", None) or _antwort(), *rollen.pop("auswahl", ()),
        pruefer=(_pruefung(*befunde, unsupported=aussagen), *weitere),
        **{"schreiber": (_brief(ERSTER_BRIEF),), **rollen},
    )


def _answer(fall, nummern, event="freigeben", **felder):
    if event != "freigeben":
        felder.setdefault("hinweis", "Kürzer.")
    if nummern is not None:
        felder["confirmed"] = nummern
    return fall.rufe(
        "resume", "lauf", "--answer", json.dumps({"event": event, **felder}),
    )


def _message(fall):
    """Die letzte Frage an den Menschen, wie er sie liest."""
    dateien = (fall.laufordner / "inbox").glob("*.md")
    letzte = max(dateien, key=lambda p: int(re.search(r":(\d+)-", p.name)[1]))
    return letzte.read_text("utf-8")


def _entries(fall):
    return yaml.safe_load(fall.confirmed_file.read_text("utf-8"))


def test_unbelegte_aussage_haelt_erst_in_der_freigabe_nach_den_lesern(fall):
    status = _ask(fall)

    assert (status["status"], status["state"]) == ("awaiting_input", "freigabe")
    wege = _wege(fall)
    assert ("auswertung", "ok", "letter_gate") in wege
    assert ("letter_check", "done", "letter_check_result") in wege
    assert ("blind_read", "done", "blind_result") in wege
    meldung = _message(fall)
    assert f"1. Anschreiben oder E-Mail:\n\n    {UNBELEGT}\n" in meldung
    assert f"2. Belege oder Lebenslauf:\n\n    {FREI}" in meldung
    assert "der Lauf hält wieder hier" in meldung
    assert meldung.index("## Unbelegte Aussagen") < meldung.index(
        "Das Anschreiben ist aus dem Bogen"
    )
    assert BLOCK not in fall.uebergaben(PRUEFER_TEXT)[0]
    assert not fall.confirmed_file.exists()


def test_all_confirmed_files_the_claims_and_finishes(fall):
    aufrufe = _ask(fall)["usage"]["calls"]

    status = _answer(fall, [1, 2], rejected=[])

    assert (status["status"], status["usage"]["calls"]) == (
        "finished", aufrufe,
    )
    assert _entries(fall) == [{"text": UNBELEGT}, {"text": FREI}]
    ablauf = json.loads((fall.ordner / "eingabe/ablauf.json").read_text("utf-8"))
    assert ablauf["confirmed_file"] == str(fall.confirmed_file)
    assert [weg[:2] for weg in _wege(fall)[-2:]] == [
        ("freigabe", "freigeben"), ("release", "ok"),
    ]


def test_unnamed_selection_claim_is_struck_and_run_holds_again(fall):
    _ask(
        fall, OHNE_BEFUND, auswahl=(_antwort("Zweiter."),),
        schreiber=(_brief(ERSTER_BRIEF),) * 2,
    )

    status = _answer(fall, [1], rejected=[2])

    assert (status["status"], status["state"]) == ("awaiting_input", "freigabe")
    assert "## Unbelegte Aussagen" not in _message(fall)
    assert _entries(fall) == [{"text": UNBELEGT}]
    assert ("release", "zur_auswahl", "auswahl") in _wege(fall)
    ersteauswahl, zweiteauswahl = fall.uebergaben()
    assert _strike(FREI) in zweiteauswahl
    assert _strike(UNBELEGT) not in zweiteauswahl
    # Auswahl, Schreiber und Prüfer lesen die bestätigte Angabe als belegt.
    angabe = f"{BLOCK}\n\n    {UNBELEGT}"
    assert BLOCK not in ersteauswahl
    assert angabe in zweiteauswahl
    assert all(angabe in t for t in fall.uebergaben(SCHREIBER_TEXT)[1:])
    assert angabe in fall.uebergaben(PRUEFER_TEXT)[1]
    assert _answer(fall, None)["status"] == "finished"


def test_unnamed_letter_claim_goes_to_writer_and_controls_run_again(fall):
    ersetzung = _ersetzung((UNBELEGT, "Ich half Teams."))
    aufrufe = _ask(
        fall, OHNE_BEFUND, aussagen=[_unsupported("brief", UNBELEGT)],
        schreiber=(_brief(ERSTER_BRIEF), ersetzung),
    )["usage"]["calls"]

    status = _answer(fall, [], rejected=[1])

    assert (status["status"], status["state"]) == ("awaiting_input", "freigabe")
    # Korrektur, Prüfer, Brief-Leser und Leser ohne Vorwissen.
    assert status["usage"]["calls"] == aufrufe + 4
    assert not fall.confirmed_file.exists()
    [korrektur] = fall.uebergaben(KORREKTUR_TEXT)
    assert _strike(UNBELEGT) in korrektur
    assert ("release", "ueberarbeiten", "ueberarbeitung") in _wege(fall)


def test_findings_are_corrected_without_halt_despite_claims(fall):
    zusatz = {"ziel": "brief", "befund": "Satz zwei ist zu lang."}
    ersetzung = _ersetzung(("Ich mag Python.", "Ich mag Dienste."))
    status = _ask(
        fall, OHNE_BEFUND, aussagen=[_unsupported("brief", UNBELEGT)],
        befunde=(zusatz,), schreiber=(_brief(ERSTER_BRIEF), ersetzung),
    )

    assert status["state"] == "freigabe"
    [korrektur] = fall.uebergaben(KORREKTUR_TEXT)
    assert "- Satz zwei ist zu lang." in korrektur
    assert "Streiche die Aussage" not in korrektur
    assert ("auswertung", "ueberarbeiten", "ueberarbeitung") in _wege(fall)
    # Der zweite Prüfer meldet nichts: keine veraltete Liste.
    assert "## Unbelegte Aussagen" not in _message(fall)


@pytest.mark.parametrize(
    ("event", "ziel"),
    [("aendern", "hinweise"), ("brief_aendern", "letter_hint")],
)
def test_change_confirms_named_and_strikes_nothing(fall, event, ziel):
    offen = [_unsupported("auswahl", FREI)]
    _ask(
        fall, _pruefung(unsupported=offen), auswahl=(_antwort("Zweiter."),),
        schreiber=(_brief(ERSTER_BRIEF),) * 2,
    )

    status = _answer(fall, [1], event)

    assert status["state"] == "freigabe"
    assert _entries(fall) == [{"text": UNBELEGT}]
    assert (ziel, "gemerkt") in [(s, e) for s, e, _ in _wege(fall)]
    assert f"1. Belege oder Lebenslauf:\n\n    {FREI}" in _message(fall)
    uebergaben = [*fall.uebergaben(), *fall.uebergaben(SCHREIBER_TEXT)]
    assert not any("Streiche die Aussage" in t for t in uebergaben)
    assert fall.uebergaben(KORREKTUR_TEXT) == []
    # Die Nummer der vorigen Antwort gilt nicht weiter.
    assert _answer(fall, None)["state"] == "freigabe"
    assert "- freigeben braucht confirmed und rejected" in _message(fall)


def test_without_letter_confirmed_claim_leaves_the_list(fall):
    andere = "Zweite Aussage."
    aussagen = [_unsupported("auswahl", t) for t in (FREI, andere)]
    _ask(fall, aussagen=aussagen, erste=_ohne_bogen(), schreiber=())

    status = _answer(fall, [1], "brief_aendern")

    assert status["state"] == "freigabe"
    meldung = _message(fall)
    assert f"1. Belege oder Lebenslauf:\n\n    {andere}" in meldung
    assert f"    {FREI}" not in meldung
    assert "Es gibt kein Anschreiben" in meldung
    assert _answer(fall, [1], rejected=[])["status"] == "finished"
    assert _entries(fall) == [{"text": FREI}, {"text": andere}]


def _nothing_written(fall):
    assert not fall.confirmed_file.parent.exists()
    assert not (fall.ausgabe / "hinweise.yaml").exists()


@pytest.mark.parametrize(
    ("op", "nummern", "meldung"),
    [
        (release, None, "freigeben braucht confirmed und rejected"),
        (release, [3], "Die Nummer 3 gibt es nicht"),
        (release, [1, 3], "Die Nummer 3 gibt es nicht"),
        (release, [0], "Die Nummer 0 gibt es nicht"),
        (release, [1, 1], "Die Nummer 1 steht mehrfach"),
        (release, [1.0], "Die Nummern müssen ganze Zahlen"),
        (release, [1.5], "Die Nummern müssen ganze Zahlen"),
        (release, ["1"], "Die Nummern müssen ganze Zahlen"),
        (confirm_named, [3], "Die Nummer 3 gibt es nicht"),
        (confirm_named, [2, 2], "Die Nummer 2 steht mehrfach"),
    ],
)
def test_invalid_numbers_are_unclear_and_write_nothing(
    tmp_path, op, nummern, meldung,
):
    datei = tmp_path / "confirmed" / "0001.yaml"

    ergebnis = op(_Kontext({
        "unsupported": AUSSAGEN, "confirmed": nummern,
        "rejected": [] if op is release else None,
        "confirmed_file": str(datei), "confirmed_claims": [],
        "bogen": "anschreiben", "runde": 0, "korrekturrunden": 1,
        "sent_to_correction": [], "vorschlag": {"aussagen": []}, "fassung": {},
        "struck_claims": [],
    }))

    assert ergebnis["event"] == "unclear"
    assert meldung in ergebnis["confirmation_findings"][0]
    assert ergebnis["unsupported"] == AUSSAGEN
    assert ergebnis["confirmed_claims"] == []
    assert ergebnis["confirmed"] is None
    assert not datei.parent.exists()


@pytest.mark.parametrize(
    ("event", "nummern", "meldung"),
    [
        ("freigeben", None, "- freigeben braucht confirmed und rejected"),
        ("aendern", [3], "- Die Nummer 3 gibt es nicht"),
    ],
)
def test_invalid_answer_returns_to_approval_and_writes_nothing(
    fall, event, nummern, meldung,
):
    aufrufe = _ask(fall)["usage"]["calls"]

    status = _answer(fall, nummern, event)

    assert (status["status"], status["state"]) == ("awaiting_input", "freigabe")
    assert status["usage"]["calls"] == aufrufe
    assert meldung in _message(fall)
    assert f"1. Anschreiben oder E-Mail:\n\n    {UNBELEGT}" in _message(fall)
    _nothing_written(fall)
    assert _answer(fall, [1, 2], rejected=[])["status"] == "finished"


def test_confirmed_that_is_no_list_is_rejected(fall):
    _ask(fall)

    ergebnis = subprocess.run(
        ["ki-dev", "-f", str(ABLAUF), "resume", "lauf", "--answer",
         json.dumps({"event": "freigeben", "confirmed": 1}),
         "--runs-dir", str(fall.laeufe)],
        cwd=fall.ordner, env=fall.env, capture_output=True, text=True,
        check=False, timeout=120,
    )

    assert ergebnis.returncode != 0
    assert "confirmed" in ergebnis.stdout + ergebnis.stderr
    _nothing_written(fall)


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

    status = _answer(fall, [1], rejected=[2])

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

    status = _answer(fall, [1], rejected=[2])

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

    status = _answer(fall, [1], rejected=[2])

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

    _answer(fall, [1, 2], rejected=[])

    assert _entries(fall) == [
        {"text": "Alt."}, {"text": UNBELEGT}, {"text": FREI},
    ]


def test_start_shows_approval_with_confirmed_without_confirming(anwender):  # noqa: F811
    ergebnis = anwender.starte()

    zeile = _zeile(ergebnis.stdout, "Mit unbelegten Aussagen")
    assert "resume 0001 --answer" in zeile
    assert '{"event": "freigeben", "confirmed": [], "rejected": []}' in zeile


def test_reviewer_template_and_readme_describe_confirmation():
    pruefer = " ".join((VORLAGEN / "pruefer.txt").read_text("utf-8").split())
    assert "unsupported" in pruefer
    assert '"unsupported": [{"target": "brief", "quote": "…"}]' in pruefer
    readme = (WURZEL / "docs" / "bedienung.md").read_text("utf-8")
    assert '"confirmed": [], "rejected": []}\'' in readme
    assert "DATENORDNER/confirmed/NNNN.yaml" in readme
    freigabe = (VORLAGEN / "freigabe.txt").read_text("utf-8")
    assert "beantwortet freigeben jede" in " ".join(freigabe.split())
