"""HR-Leser mit Folge: Einwände, entschiedene Punkte, reader_rounds, kept."""

import json
from types import SimpleNamespace

import pytest
from ablauf_beispiele import ERSTER_BRIEF, _ersetzung, _wege
from ablauf_hilfen import OHNE_BEFUND, _antwort, _brief, _letter_check
from blind_hilfen import BLIND_TEXT, _blind_read, _einwand, freigabe_meldung
from eingabe_hilfen import _ablauf_schreiben
from vorab_hilfen import _vorab_antwort
from wording_hilfen import _gelesen, _lesung, _urteil, _wording

from bewerbung.probe_verdict import HIT, verdict
from bewerbung_ops import anwenden
from bewerbung_ops.decided import decided_points
from bewerbung_ops.reading import eingaben_lesen

ZITAT = "Ich mag Python."
ERSATZ = "Ich arbeite mit Python."
EINWAND = _einwand("Zur KI steht nichts da.", ZITAT)
BEFUND = (
    f"Einwand 1 eines HR-Lesers: Zur KI steht nichts da. Zitat: „{ZITAT}“"
)
OFFEN = "## Offene Funde"
EINWAND_DATEN = {"text": "Zur KI steht nichts da.", "quotes": [ZITAT],
                 "kind": "doubt"}
BEHALTEN = [{"number": 1, "reason": "Dazu gibt es keine Tatsache."}]


def _lauf(fall, leser, schreiber=(), pruefer=2):
    return fall.starte(
        _antwort(), schreiber=(_brief(ERSTER_BRIEF), *schreiber),
        pruefer=(OHNE_BEFUND,) * pruefer,
        letter_checker=(_letter_check(),) * 3, blind_reader=leser,
    )


def test_open_objection_is_corrected_once_then_shown_verbatim(fall):
    leser = _blind_read(einwaende=[EINWAND])

    status = _lauf(fall, (leser, leser), (_ersetzung((ZITAT, ERSATZ)),))

    assert (status["status"], status["state"]) == (
        "awaiting_input", "freigabe",
    )
    wege = _wege(fall)
    assert wege.count(("blind_result", "ueberarbeiten", "ueberarbeitung")) == 1
    assert wege[-2:] == [
        ("blind_result", "done", "open_findings"),
        ("open_findings", "done", "freigabe"),
    ]
    korrektur = [
        t for t in _uebergaben(fall) if BEFUND in t
        and t.startswith("Rolle: Korrektur")
    ]
    assert len(korrektur) == 1
    meldung = freigabe_meldung(fall)
    assert OFFEN in meldung
    assert "    Zur KI steht nichts da." in meldung
    assert f"    Zitat: {ZITAT}" in meldung


# Bestätigt als gewählter Vorschlag oder als bestätigte Fassung eigenen Texts.
_GRUND = "Ich nenne Grund 1."
_LESUNG = _lesung(_gelesen("1a", "Grund 1"), _gelesen("1b", "Anderes"))
_BESTAETIGUNG = {
    "vorschlag": ([], [], [{"number": 1, "suggestion": 1}], None),
    "fassung": (
        [_urteil(_wording(1, _GRUND, "Ich nenne Anderes."))],
        [_LESUNG, _LESUNG],
        [{"number": 1, "text": "Stichworte."}],
        {"event": "answered", "answers": [{"number": 1, "version": 1}]},
    ),
}


@pytest.mark.parametrize("art", list(_BESTAETIGUNG))
def test_objection_to_a_confirmed_sentence_is_corrected_and_reported(fall, art):
    urteile, lesungen, antworten, entscheidung = _BESTAETIGUNG[art]
    grund, neu = _GRUND, "Ich nenne einen klaren Grund."
    brief = {**ERSTER_BRIEF, "bezug": f"{grund} {ZITAT}"}
    leser = _blind_read(einwaende=[
        _einwand("Der Grund trägt nicht.", grund), EINWAND,
    ])
    status = fall.starte(
        _antwort(),
        schreiber=(
            _brief(brief), _ersetzung((grund, neu), (ZITAT, ERSATZ)),
        ),
        pruefer=(OHNE_BEFUND,) * 2, letter_checker=(_letter_check(),) * 2,
        blind_reader=(*lesungen, leser, _blind_read()),
        vorab=[_vorab_antwort(fall.ordner), *urteile],
    )
    assert status["state"] == "pre_question"

    status = fall.beantworte_vorab(*antworten)
    if entscheidung is not None:
        assert status["state"] == "pre_wording"
        status = fall.rufe(
            "resume", "lauf", "--answer", json.dumps(entscheidung)
        )

    assert status["state"] == "freigabe"
    (korrektur,) = [
        t for t in _uebergaben(fall) if t.startswith("Rolle: Korrektur")
    ]
    einwand = (
        "Einwand 1 eines HR-Lesers: Der Grund trägt nicht. "
        f"Zitat: „{grund}“ (bestätigter Satz: nur umformulieren, Aussage "
        "behalten)"
    )
    assert f"- {einwand}\n" in korrektur
    assert f"- {BEFUND.replace('Einwand 1', 'Einwand 2')}\n" in korrektur
    meldung = freigabe_meldung(fall)
    assert (
        "Änderung 1 (vom Bewerber bestätigt):\n"
        f"Alt:\n    {grund}\nNeu:\n    {neu}\nBefund:\n    {einwand}\n"
    ) in meldung
    # Auch ohne Hinweis nennt sie die Änderung am unbestätigten Satz.
    assert f"Änderung 2:\nAlt:\n    {ZITAT}\nNeu:\n    {ERSATZ}\n" in meldung
    assert "## Bestätigte Texte, die nicht im Brief stehen" not in meldung
    abgelegt = (fall.ordner.parent / "antworten").rglob("*.yaml")
    assert any(grund in p.read_text("utf-8") for p in abgelegt)


def _uebergaben(fall):
    ordner = fall.laufordner / "handoffs" / "turns"
    return [p.read_text("utf-8") for p in ordner.rglob("*") if p.is_file()]


def test_zero_reader_rounds_keeps_the_flow_and_shows_the_objection(fall):
    _ablauf_schreiben(fall.ordner, reader_rounds=0)

    status = _lauf(fall, (_blind_read(einwaende=[EINWAND]),), pruefer=1)

    assert status["state"] == "freigabe"
    assert ("blind_result", "done", "open_findings") in _wege(fall)
    assert OFFEN in freigabe_meldung(fall)


def test_objection_to_a_decided_point_stays_out_of_the_correction(fall):
    (fall.ordner / "anschreiben.md").rename(fall.ordner / "bogen.md")
    ordner = fall.ordner / "anschreiben"
    ordner.mkdir()
    (fall.ordner / "bogen.md").rename(ordner / "anschreiben.md")
    (ordner / "entschieden.yaml").write_text(
        "- id: gehalt\n  text: Ohne Gehaltsangabe 8151.\n", "utf-8"
    )
    leser = _blind_read(einwaende=[
        _einwand("Kein Gehalt.", decided="gehalt"),
        _einwand("Platzhalter.", decided="kontakt_platzhalter"),
    ])

    status = _lauf(fall, (leser,), pruefer=1)

    assert status["state"] == "freigabe"
    assert ("blind_result", "done", "open_findings") in _wege(fall)
    (uebergabe,) = fall.uebergaben(BLIND_TEXT)
    assert "- gehalt: Ohne Gehaltsangabe 8151." in uebergabe
    assert "- kontakt_platzhalter: " in uebergabe
    assert "- link_platzhalter: " in uebergabe
    meldung = freigabe_meldung(fall)
    assert "    Kein Gehalt. (schon entschieden: gehalt)" in meldung
    assert "    Platzhalter. (schon entschieden: kontakt_platzhalter)" in meldung


def test_kept_for_all_objections_is_valid_without_replacement(fall):
    erster = _blind_read(einwaende=[EINWAND])

    status = _lauf(
        fall, (erster, _blind_read()), (_ersetzung(kept=BEHALTEN),),
    )

    assert status["state"] == "freigabe"
    assert ("anwenden", "done", "brief_ablage") in _wege(fall)
    meldung = freigabe_meldung(fall)
    assert OFFEN in meldung
    assert (
        "    Zur KI steht nichts da. Grund: Dazu gibt es keine Tatsache."
        in meldung
    )
    assert f"    Zitat: {ZITAT}" in meldung


def _anwenden(findings, reader, kept, ersetzungen=()):
    return anwenden(SimpleNamespace(inputs={
        "plaetze": {"a": ZITAT}, "email": None, "email_neu": None,
        "ersetzungen": list(ersetzungen), "kept": kept, "runde": 1,
        "korrekturrunden": 1, "brief_befunde": findings,
        "reader_findings": reader, "kept_objections": [],
        "pre_answers": [], "protected_findings": [],
        "checker_findings": [], "letter_changes": [],
        "hinweise": [], "earlier_hints": [],
        "after_letter_hint": False,
        "blind_objections": [EINWAND_DATEN],
    }))


def test_kept_is_rejected_for_findings_of_other_checks():
    ersetzung = [{"alt": ZITAT, "neu": ERSATZ}]

    ergebnis = _anwenden(["Unbelegt."], [], BEHALTEN, ersetzung)

    assert ergebnis["event"] == "ueberarbeiten"
    assert ergebnis["plaetze"] == {"a": ZITAT}
    assert "kept gilt nur" in ergebnis["ersetzung_befunde"][0]
    assert ergebnis["kept_objections"] == []


@pytest.mark.parametrize("kept", [
    [], BEHALTEN,
    [*BEHALTEN, *BEHALTEN], [{"number": 3, "reason": "x"}],
])
def test_unchanged_round_needs_every_objection_in_kept(kept):
    befunde = ["Einwand 1", "Einwand 2"]

    ergebnis = _anwenden(befunde, befunde, kept)

    assert ergebnis["event"] == "ueberarbeiten"
    assert ergebnis["ersetzung_befunde"]


def test_probe_counts_a_corrected_objection_as_hit(fall):
    _lauf(
        fall, (_blind_read(einwaende=[EINWAND]), _blind_read()),
        (_ersetzung((ZITAT, ERSATZ)),),
    )

    assert verdict(fall.laufordner, ["KI"]) == HIT


def test_unknown_decided_id_rejects_the_answer(fall):
    falsch = _blind_read(einwaende=[_einwand("x", decided="GEHEIM")])

    status = _lauf(fall, (falsch, falsch), pruefer=1)

    assert status["state"] == "freigabe"
    meldung = freigabe_meldung(fall)
    assert "objections.0.decided: unbekannte id" in meldung
    assert "GEHEIM" not in meldung


@pytest.mark.parametrize("wert", [-1, 1.5, "1", True])
def test_invalid_reader_rounds_halts_the_run(fall, wert):
    pfad = fall.ordner / "eingabe" / "ablauf.json"
    ablauf = json.loads(pfad.read_text("utf-8"))
    pfad.write_text(json.dumps({**ablauf, "reader_rounds": wert}), "utf-8")

    status = fall.starte(_antwort())

    text = json.dumps(status, ensure_ascii=False)
    assert "eingabe/ablauf.json: reader_rounds: ganze Zahl ab 0" in text
    assert not fall.uebergaben()


@pytest.mark.parametrize(("inhalt", "genannt"), [
    ("- id: a\n", "entschieden.0.text: fehlt"),
    ("- {id: a, text: ' '}\n", "entschieden.0.text: nicht leerer Text"),
    ("- {id: link_platzhalter, text: t}\n", "entschieden.0.id: doppelte id"),
    ("{}\n", "entschieden: Liste erwartet"),
    ("[", "kein gültiges YAML"),
])
def test_invalid_decided_file_names_file_and_field(tmp_path, inhalt, genannt):
    ordner = tmp_path / "anschreiben"
    ordner.mkdir()
    (ordner / "anschreiben.md").write_text("Guten Tag,\n\n{{frei.a}}\n", "utf-8")
    (ordner / "entschieden.yaml").write_text(inhalt, "utf-8")
    (tmp_path / "stelle.md").write_text("Stelle", "utf-8")
    (tmp_path / "lebenslauf.yaml").write_text("a: 1\n", "utf-8")

    with pytest.raises(ValueError, match="anschreiben/entschieden.yaml") as e:
        eingaben_lesen(tmp_path)

    assert genannt in str(e.value)


def test_package_points_come_first():
    punkte = decided_points("- {id: eigen, text: t}\n", "x.yaml")

    assert [p["id"] for p in punkte] == [
        "kontakt_platzhalter", "link_platzhalter", "eigen",
    ]
