"""Übersetzung: Leitlinien, Floskel-Hinweis und Fundstelle in den Blöcken."""

from types import SimpleNamespace

import pytest

from bewerbung_ops.blocks import BLOCKS

KARTE = "web:titel"
BOGEN = "anschreiben/de/web.md"
ANZEIGE = "# Invented job\n\nPlease send your application in English.\n"


def _turn(state, **data):
    return SimpleNamespace(state=state, data=data)


def _leitlinien(sprachen):
    return {"schreiber": {"paket": "Paket.", "sprachen": sprachen}}


UEBERSETZUNG = {"language": "en", "entries": {BOGEN: {
    "kind": "sheet", "name": "de/web", "source_language": "de",
    "source": "Quelle.", "text": "Text.",
}}}


def test_ohne_leitlinien_der_sprache_gelten_die_des_bogens():
    turn = _turn(
        "brief", sprache="en", translation=UEBERSETZUNG,
        leitlinien=_leitlinien({"de": "- de"}),
    )

    assert "### Leitlinien des Menschen (de)" in BLOCKS["leitlinien"](turn)


@pytest.mark.parametrize("translation", [None, {"language": "en", "entries": {
    KARTE: {
        "kind": "card", "name": KARTE, "source_language": "de",
        "source": "Quelle.", "text": "Text.",
    },
}}])
def test_ohne_uebersetzten_bogen_keine_fremden_leitlinien(translation):
    turn = _turn(
        "brief", sprache="en", translation=translation,
        leitlinien=_leitlinien({"de": "- de"}),
    )

    assert "### Leitlinien des Menschen (de)" not in BLOCKS["leitlinien"](turn)


def test_leitlinien_der_sprache_gehen_vor():
    turn = _turn(
        "brief", sprache="en", translation=UEBERSETZUNG,
        leitlinien=_leitlinien({"de": "- de", "en": "- en"}),
    )

    zeilen = BLOCKS["leitlinien"](turn)

    assert "### Leitlinien des Menschen (en)" in zeilen
    assert "### Leitlinien des Menschen (de)" not in zeilen


@pytest.mark.parametrize("state", ["pre_questions", "wording"])
@pytest.mark.parametrize(("translation", "schreiber", "sprachen"), [
    (UEBERSETZUNG, {"de": "- de"}, ["de"]),
    (UEBERSETZUNG, {"de": "- de", "en": "- en"}, ["en"]),
    (None, {"de": "- de"}, []),
], ids=["bogen", "eigene-sprache", "ohne-uebersetzung"])
def test_leitlinien_fuer_briefsaetze_waehlen_ihre_sprache_selbst(
    state, translation, schreiber, sprachen,
):
    """Der Auswähler hat hier immer einen Text der Sprache der Bewerbung."""
    turn = _turn(
        state, sprache="en", translation=translation,
        leitlinien={
            "auswaehler": {"paket": "Eigene.", "sprachen": {"en": "- a"}},
            **_leitlinien(schreiber),
        },
    )

    zeilen = BLOCKS["leitlinien"](turn)

    grenze = zeilen.index("## Leitlinien für Sätze im Brief")
    assert "### Leitlinien des Menschen (en)" in zeilen[:grenze]
    assert [z for z in zeilen[grenze:] if z.startswith("### ")] == [
        f"### Leitlinien des Menschen ({s})" for s in sprachen
    ]


@pytest.mark.parametrize(
    ("floskeln", "translation", "gemeldet"),
    [({}, UEBERSETZUNG, True), ({"en": ["x"]}, UEBERSETZUNG, False),
     ({}, None, False)],
)
def test_freigabe_nennt_fehlende_floskelliste_der_sprache(
    floskeln, translation, gemeldet
):
    turn = _turn(
        "freigabe", sprache="en", floskeln=floskeln, translation=translation,
    )

    assert bool(BLOCKS["phrase_notice"](turn)) is gemeldet


def test_fundstelle_ohne_treffer_in_der_anzeige_wird_vermerkt():
    turn = _turn(
        "freigabe", sprache="en", stelle=ANZEIGE, language_quote="Erfunden.",
    )

    assert "(steht so nicht in der Anzeige)" in BLOCKS["language_source"](
        turn
    )[1]
