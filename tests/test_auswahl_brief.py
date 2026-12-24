"""Auswahl und Brief getrennt: Belege, Befunde und Korrekturrunden des Schreibers."""

import tomllib

import pytest
import yaml
from ablauf_beispiele import (
    ERSTER_BRIEF,
    MEHRBOEGEN,
    UNBELEGT,
    ZWEITER_SATZ,
    _befund,
    _brief_text,
    _ersetzung,
    _gemischt,
    _wege,
)
from ablauf_hilfen import (
    ABLAUF,
    BEISPIELE,
    KORREKTUR_TEXT,
    LEBENSLAUF,
    OHNE_BEFUND,
    PLATZ,
    PRUEFER_TEXT,
    SCHREIBER_TEXT,
    STATIONEN,
    VORLAGEN,
    _abgelegt,
    _antwort,
    _brief,
    _ereignisse,
    _fassung,
    _ohne_bogen,
    _text,
)
from eingabe_hilfen import _ablauf_schreiben


def test_lauf_geht_ueber_auswahl_brief_und_pruefung_zur_freigabe(fall):
    antwort = _antwort()

    status = fall.starte(antwort)

    assert (status["status"], status["state"]) == (
        "awaiting_input", "freigabe",
    )
    assert [w[0] for w in _wege(fall)] == [
        "einlesen", "auswahl", "auswahl_ablage", "question_gate",
        "pre_questions", "suggestion_check", "pre_question", "pre_answering",
        "brief", "brief_ablage",
        "pruefung", "auswertung", "letter_gate", "letter_check",
        "letter_check_result", "blind_read", "blind_result",
        "open_findings",
    ]
    assert sorted(p.name for p in fall.ausgabe.iterdir()) == [
        "anschreiben.md", "lebenslauf.yaml", "restliste.yaml",
        "vorschlag.yaml",
    ]
    assert _abgelegt(fall) == (antwort["vorschlag"], _text(antwort))
    assert len(fall.uebergaben()) == len(fall.uebergaben(SCHREIBER_TEXT)) == 1


def test_auswahl_und_brief_sind_eigene_zustaende_und_rollen():
    ablauf = tomllib.loads(ABLAUF.read_text("utf-8"))
    rollen = {
        z["id"]: z.get("operation", [{}])[0].get("role")
        for z in ablauf["state"]
    }

    assert rollen["auswahl"] == "auswaehler"
    assert rollen["brief"] == "schreiber"
    assert rollen["pruefung"] == "pruefer"
    assert rollen["ueberarbeitung"] == "schreiber"
    assert rollen["nachbesserung"] == "korrektor"
    assert set(ablauf["roles"]) == {
        "auswaehler", "schreiber", "pruefer", "korrektor", "letter_checker",
        "blind_reader", "uebersetzer",
    }
    assert ablauf["roles"]["pruefer"] == {
        "beads": "none", "worktree": "read", "purpose": "review",
    }
    assert "entwurf" not in rollen
    assert not (VORLAGEN / "entwerfer.txt").exists()
    profil = tomllib.loads((BEISPIELE / "profil.toml").read_text("utf-8"))
    assert {
        "auswaehler", "schreiber", "pruefer", "korrektor", "letter_checker",
        "blind_reader", "uebersetzer",
    } <= set(profil)


def test_schreiber_sieht_nur_gewaehlten_bogen_und_gebaute_fassung(mehrere):
    fall = mehrere
    antwort = _gemischt()

    status = fall.starte(antwort)

    assert status["state"] == "freigabe"
    (auswahl,) = fall.uebergaben()
    (schreiber,) = fall.uebergaben(SCHREIBER_TEXT)
    # Die Auswahl nennt, was der Schreiber nicht sieht, als Pfad.
    for pfad in ("lebenslauf/web.yaml", "anschreiben/en/web.md"):
        assert pfad in auswahl, pfad
        assert pfad not in schreiber, pfad
    assert "## Bogen de/web" in schreiber
    assert MEHRBOEGEN["de/web"].strip() in schreiber
    fassung = schreiber.partition("## Lebenslauf (gebaute Fassung)")[2]
    fassung = fassung.partition("\n## ")[0]
    assert yaml.safe_load(fassung) == _fassung(fall)
    assert "test:berufserfahrung.1.unternehmen" in schreiber


def test_erste_uebergabe_der_auswahl_enthaelt_keinen_dateiinhalt(mehrere):
    mehrere.starte(_gemischt())

    erste = mehrere.uebergaben()[0]

    for text in ("Datenhof eG", "Brettspiele"):
        assert text not in erste, text
    nur_en = [
        z for z in MEHRBOEGEN["en/web"].splitlines()
        if len(z) > 15 and z not in MEHRBOEGEN["de/web"]
    ]
    assert nur_en
    for zeile in nur_en:
        assert zeile not in erste, zeile
    assert "- lebenslauf/web.yaml (Vorsatz: web, " in erste
    assert "- anschreiben/en/web.md (Name: en/web, " in erste
    assert "## Lebenslauf-Schema" not in erste


def test_beleg_ausserhalb_der_gebauten_fassung_geht_zur_auswahl(fall):
    station = LEBENSLAUF["berufserfahrung"][0]["unternehmen"]
    schlecht = _antwort(
        beleg=f"{STATIONEN}.0.unternehmen", wert=station,
        auswahl={STATIONEN: [f"{STATIONEN}.1"]},
    )

    # Ohne zweite gültige Antwort hält der mock-Executor in auswahl.
    status = fall.starte(schlecht, schlecht)

    assert status["state"] == "auswahl"
    assert fall.uebergaben(SCHREIBER_TEXT) == []
    assert not fall.ausgabe.exists()
    erste, zweite, *_ = fall.uebergaben()
    befunde = zweite.removeprefix(erste.rstrip())
    assert "## Befunde zur letzten Auswahl" in befunde
    assert f"Beleg {STATIONEN}.0.unternehmen kommt nicht in die gebaute" \
        in befunde


@pytest.mark.parametrize(
    "antwort",
    [
        _antwort(
            beleg=f"{STATIONEN}.1.unternehmen",
            wert=LEBENSLAUF["berufserfahrung"][1]["unternehmen"],
            auswahl={STATIONEN: [f"{STATIONEN}.1"]},
        ),
        _antwort(beleg=PLATZ, wert="Freier Text."),
    ],
    ids=["gewaehltes-element", "freier-text"],
)
def test_beleg_in_der_gebauten_fassung_wird_angenommen(fall, antwort):
    assert fall.starte(antwort)["state"] == "freigabe"
    assert _abgelegt(fall)[0] == antwort["vorschlag"]


@pytest.mark.parametrize(
    "aussagen",
    [
        [_antwort()["vorschlag"]["aussagen"][0]] * 6,
        [{"text": "x", "beleg": "lebenslauf:kenntnisse.0.wert", "wert": 5}],
    ],
    ids=["sechs", "ohne-anforderung"],
)
def test_hoechstens_fuenf_belege_je_mit_anforderung(fall, aussagen):
    antwort = {**_antwort(), "vorschlag": {"aussagen": aussagen}}

    status = fall.starte(antwort)

    assert status["state"] == "auswahl"
    assert not fall.ausgabe.exists()
    abgelehnt = [
        zeile for zeile in _ereignisse(fall)
        if zeile["event"] == "protocol_error"
    ]
    assert "aussagen" in abgelehnt[0]["reason"]


def test_fuenf_belege_werden_angenommen(fall):
    antwort = _antwort()
    antwort["vorschlag"]["aussagen"] *= 5

    assert fall.starte(antwort)["state"] == "freigabe"


def test_ohne_bogen_befund_zum_brief_geht_zur_auswahl(fall):
    status = fall.starte(
        _ohne_bogen(), _ohne_bogen(),
        pruefer=(_befund("brief", "Unbelegt: Spricht Dänisch."), OHNE_BEFUND),
    )

    assert status["state"] == "freigabe"
    assert fall.uebergaben(SCHREIBER_TEXT) == []
    _, zweite = fall.uebergaben()
    assert "- Unbelegt: Spricht Dänisch." in zweite
    assert ("auswertung", "zur_auswahl", "auswahl") in _wege(fall)


def test_befund_zum_brief_geht_in_korrekturrunde_des_schreibers(fall):
    befund = f"Unbelegt: „{UNBELEGT}“"

    status = fall.starte(
        _antwort(),
        schreiber=(
            _brief(ERSTER_BRIEF),
            _ersetzung((UNBELEGT, "Ich arbeite gern im Team.")),
        ),
        pruefer=(_befund("brief", befund), OHNE_BEFUND),
    )

    assert (status["status"], status["state"]) == (
        "awaiting_input", "freigabe",
    )
    wege = _wege(fall)
    for weg in (
        ("auswertung", "ueberarbeiten", "ueberarbeitung"),
        ("ueberarbeitung", "done", "anwenden"),
        ("anwenden", "done", "brief_ablage"),
    ):
        assert weg in wege, weg
    assert "nachbesserung" not in [w[0] for w in wege]
    assert ("auswertung", "korrektur", "brief") not in wege
    # Nur der beanstandete Satz ist ersetzt; der Rest bleibt wortgleich.
    erwartet = {
        **ERSTER_BRIEF, "bezug": "Ich arbeite gern im Team. Ich mag Python.",
    }
    assert _abgelegt(fall)[1] == _brief_text(erwartet)
    (brief,) = fall.uebergaben(SCHREIBER_TEXT)
    (korrektur,) = fall.uebergaben(KORREKTUR_TEXT)
    assert "## Plätze des Briefs" not in brief
    assert f"## Befunde zum letzten Brief\n\n- {befund}" in korrektur
    plaetze = korrektur.partition("## Plätze des Briefs")[2]
    assert yaml.safe_load(plaetze.partition("\n## ")[0]) == ERSTER_BRIEF
    for teil in ("## Stelle", "## Belege", "## Lebenslauf (gebaute Fassung)"):
        assert teil in korrektur, teil
    for teil in (
        "## Bogen", "## Hinweis", "## Lebenslauf-Daten",
        "## Lebenslauf-Fassungen",
    ):
        assert teil not in korrektur, teil
    vorher, nachher = fall.uebergaben(PRUEFER_TEXT)
    assert UNBELEGT in vorher
    assert UNBELEGT not in nachher
    assert "Ich arbeite gern im Team. Ich mag Python." in nachher
    assert len(fall.uebergaben()) == 1


def test_nach_korrekturrunden_ruft_der_lauf_den_korrektor(fall):
    neu_eins, neu_zwei = "Ich arbeite gern im Team.", "Ich prüfe genau."

    status = fall.starte(
        _antwort(),
        schreiber=(_brief(ERSTER_BRIEF), _ersetzung((UNBELEGT, neu_eins))),
        korrektor=(_ersetzung((ZWEITER_SATZ, neu_zwei)),),
        pruefer=(
            _befund("brief", "Erster."), _befund("brief", "Zweiter."),
            OHNE_BEFUND,
        ),
    )

    assert status["state"] == "freigabe"
    wege = _wege(fall)
    assert ("auswertung", "ueberarbeiten", "ueberarbeitung") in wege
    assert ("auswertung", "nachbessern", "nachbesserung") in wege
    assert ("nachbesserung", "done", "anwenden") in wege
    assert [w[0] for w in wege].count("ueberarbeitung") == 1
    assert len(fall.uebergaben(SCHREIBER_TEXT)) == 1
    _, nachbesserung = fall.uebergaben(KORREKTUR_TEXT)
    assert "- Zweiter." in nachbesserung
    assert neu_eins in nachbesserung.partition("## Plätze des Briefs")[2]
    # Der Korrektor ersetzt nur den beanstandeten Satz.
    erwartet = {
        **ERSTER_BRIEF,
        "bezug": f"{neu_eins} Ich mag Python.",
        "erfahrung": f"Ich baute Dienste. {neu_zwei}",
    }
    assert _abgelegt(fall)[1] == _brief_text(erwartet)
    assert len(fall.uebergaben(PRUEFER_TEXT)) == 3


def test_freigabe_erst_nach_pruefung_ohne_befund(fall):
    pruefungen = (_befund("brief", "Erster."), _befund("brief", "Zweiter."))

    # Ohne dritte Prüferantwort hält der mock-Executor in pruefung.
    status = fall.starte(
        _antwort(),
        schreiber=(_brief(ERSTER_BRIEF), _ersetzung((UNBELEGT, "Neu."))),
        korrektor=(_ersetzung((ZWEITER_SATZ, "Neu zwei.")),),
        pruefer=pruefungen,
    )

    assert status["state"] == "pruefung"
    assert len(fall.uebergaben(SCHREIBER_TEXT)) == 1
    assert len(fall.uebergaben(KORREKTUR_TEXT)) == 2
    assert len(fall.uebergaben()) == 1


@pytest.mark.parametrize(
    ("ersetzung", "befund"),
    [
        ((("Ich leitete elf Teams.", "x"),), "alt steht 0-mal"),
        ((("Ich ", "x"),), "alt steht 4-mal"),
        (((UNBELEGT, "{{kontakt.fax}}"),), "doppelte geschweifte Klammern"),
        (((UNBELEGT, "Neu."), (UNBELEGT, "Neu.")),
         "überschneidet sich"),
    ],
    ids=["fehlt", "mehrfach", "klammern", "doppelt"],
)
def test_ersetzungsfehler_geht_ohne_neue_runde_zurueck(fall, ersetzung,
                                                      befund):
    # Ohne dritte Antwort des Schreibers hält der mock-Executor; mit
    # gezählter Runde stünde er in nachbesserung (korrekturrunden 1).
    status = fall.starte(
        _antwort(),
        schreiber=(_brief(ERSTER_BRIEF), _ersetzung(*ersetzung)),
        pruefer=(_befund("brief", "Erster."),),
    )

    assert status["state"] == "ueberarbeitung"
    assert ("anwenden", "ueberarbeiten", "ueberarbeitung") in _wege(fall)
    assert "nachbesserung" not in [w[0] for w in _wege(fall)]
    assert _abgelegt(fall)[1] == _brief_text(ERSTER_BRIEF)
    erste, zweite = fall.uebergaben(KORREKTUR_TEXT)
    assert "## Befunde zu deinen letzten Ersetzungen" not in erste
    fehler = zweite.partition("## Befunde zu deinen letzten Ersetzungen")[2]
    assert befund in fehler
    assert "- Erster." in zweite
    assert UNBELEGT in zweite.partition("## Plätze des Briefs")[2]
    assert len(fall.uebergaben(PRUEFER_TEXT)) == 1


def test_ersetzungsfehler_des_korrektors_geht_an_den_korrektor(fall):
    # korrekturrunden 0: Der erste Befund geht gleich an den Korrektor.
    _ablauf_schreiben(fall.ordner, korrekturrunden=0)

    # Ohne zweite Antwort des Korrektors hält der mock-Executor.
    status = fall.starte(
        _antwort(), schreiber=(_brief(ERSTER_BRIEF),),
        korrektor=(_ersetzung(("Ich leitete elf Teams.", "x")),),
        pruefer=(_befund("brief", "Erster."),),
    )

    assert status["state"] == "nachbesserung"
    wege = _wege(fall)
    assert ("auswertung", "nachbessern", "nachbesserung") in wege
    assert ("anwenden", "nachbessern", "nachbesserung") in wege
    assert "ueberarbeitung" not in [w[0] for w in wege]
    assert _abgelegt(fall)[1] == _brief_text(ERSTER_BRIEF)
    erste, zweite = fall.uebergaben(KORREKTUR_TEXT)
    assert "## Befunde zu deinen letzten Ersetzungen" not in erste
    fehler = zweite.partition("## Befunde zu deinen letzten Ersetzungen")[2]
    assert "alt steht 0-mal" in fehler
    assert "- Erster." in zweite
    assert len(fall.uebergaben(PRUEFER_TEXT)) == 1


def test_ersetzungsfehler_zaehlt_keine_runde(fall):
    status = fall.starte(
        _antwort(),
        schreiber=(
            _brief(ERSTER_BRIEF), _ersetzung(("Fehlt.", "x")),
            _ersetzung((UNBELEGT, "Neu.")),
        ),
        pruefer=(_befund("brief", "Erster."), OHNE_BEFUND),
    )

    assert status["state"] == "freigabe"
    assert [w[0] for w in _wege(fall)].count("ueberarbeitung") == 2
    assert "nachbesserung" not in [w[0] for w in _wege(fall)]
    assert len(fall.uebergaben(PRUEFER_TEXT)) == 2
    erwartet = {**ERSTER_BRIEF, "bezug": "Neu. Ich mag Python."}
    assert _abgelegt(fall)[1] == _brief_text(erwartet)
