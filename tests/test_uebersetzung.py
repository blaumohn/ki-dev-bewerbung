"""Übersetzung nach Bedarf: Anfrage, Kontrolle, Einsetzen, Anzeige."""

import json
import shutil
from types import SimpleNamespace

import pytest
import yaml
from ablauf_beispiele import _gemischt, _sprachordner
from ablauf_hilfen import (
    OHNE_BEFUND,
    PRUEFER_TEXT,
    SCHREIBER_TEXT,
    VORLAGEN,
    _antwort,
    _brief,
    _nur_auswahl,
)

from bewerbung_ops import auswahl_ablegen, brief_ablegen, lesen_mit_previous
from bewerbung_ops.translation import check_translation

UEBERSETZER_TEXT = (VORLAGEN / "uebersetzung.txt").read_text("utf-8")
FRAGEN_TEXT = (VORLAGEN / "pre-questions.txt").read_text("utf-8")
FREIGABE = "Das Ergebnis liegt im Arbeitsordner:"
KARTE = "web:titel"
BOGEN = "anschreiben/de/web.md"
BAUSTEINE = ("kopf", "gruss", "vermerk")
ANZEIGE = """# Invented job: test automation for web services

Wolkenweg GmbH is looking for a person who builds web services in Python.
Please send your application in English.
Applications by email are not accepted; please use our portal.
"""
FUNDSTELLE = "Please send your application in English."
OHNE_MAIL = {
    "kanal": "ausgeschlossen",
    "fundstelle": "Applications by email are not accepted",
    "an": None, "kennzahl": None, "stellentitel": None, "betreff": None,
    "text": None,
}


def _nur_deutsch(ordner):
    """Englische Anzeige, ohne Sprachordner en; der Titel nur als deutsche
    Sprachkarte."""
    (ordner / "stelle.md").write_text(ANZEIGE, "utf-8")
    shutil.rmtree(ordner / "anschreiben" / "en")
    pfad = ordner / "lebenslauf" / "web.yaml"
    daten = yaml.safe_load(pfad.read_text("utf-8"))
    daten["titel"] = {"de": "Softwareentwicklung"}
    pfad.write_text(yaml.safe_dump(daten, allow_unicode=True), "utf-8")


def _quellen(ordner):
    """Verweis: Quelle, wie die Anfrage sie nennt."""
    de = ordner / "anschreiben" / "de"
    return {
        KARTE: "Softwareentwicklung",
        BOGEN: (de / "web.md").read_text("utf-8"),
        **{
            f"anschreiben/de/bausteine/{name}.md":
                (de / "bausteine" / f"{name}.md").read_text("utf-8")
            for name in BAUSTEINE
        },
    }


def _uebersetzt(ordner):
    """Eine Übersetzung ohne Befund: gleiche Zahlen und Platzhalter."""
    return {
        ref: "Software development" if ref == KARTE else f"[en] {quelle}"
        for ref, quelle in _quellen(ordner).items()
    }


def _englisch(**zusatz):
    antwort = _gemischt()
    return {**antwort, "sprache": "en", "language_quote": FUNDSTELLE, **zusatz}


def _bytes(ordner):
    return {p.name: p.read_bytes() for p in (ordner / "lebenslauf").iterdir()}


# Lauf


def test_lauf_ohne_kartentext_ruft_den_uebersetzer_einmal_und_haelt(mehrere):
    fall = mehrere
    _nur_deutsch(fall.ordner)
    vorher = _bytes(fall.ordner)
    antwort = _englisch()
    uebersetzung = {"event": "done", "translations": _uebersetzt(fall.ordner)}

    status = fall.starte(
        antwort, uebersetzer=(uebersetzung,),
        schreiber=(_brief(antwort["anschreiben"]["plaetze"], email=OHNE_MAIL),),
        pruefer=(OHNE_BEFUND,),
    )

    assert status["state"] == "freigabe", status
    assert len(fall.uebergaben(UEBERSETZER_TEXT)) == 1
    lebenslauf = yaml.safe_load((fall.ausgabe / "lebenslauf.yaml").read_text())
    assert lebenslauf["titel"] == "Software development"
    assert "[en] " in (fall.ausgabe / "anschreiben.md").read_text("utf-8")
    assert _bytes(fall.ordner) == vorher
    schreiber = fall.uebergaben(SCHREIBER_TEXT)[0]
    assert f"[en] {_quellen(fall.ordner)[BOGEN]}" in schreiber
    assert "en: Schreibe alle Texte in dieser Sprache" in schreiber
    assert "### Leitlinien des Menschen (de)" in schreiber
    (fragen,) = fall.uebergaben(FRAGEN_TEXT)
    assert "### Leitlinien des Menschen (de)" in fragen.partition(
        "## Leitlinien für Sätze im Brief"
    )[2]
    for text in (fall.uebergaben(PRUEFER_TEXT)[0], fall.uebergaben(FREIGABE)[-1]):
        assert "### web:titel" in text
        assert "Quelle (de):\n\nSoftwareentwicklung" in text
        assert "Übersetzung (en):\n\nSoftware development" in text
    freigabe = fall.uebergaben(FREIGABE)[-1]
    assert f"Fundstelle in der Anzeige: „{FUNDSTELLE}“" in freigabe
    assert "Keine Floskelliste der Sprache en hat den Brief geprüft" in freigabe


def test_deutsche_anzeige_ruft_keinen_uebersetzer(fall):
    status = fall.starte(_antwort(), uebersetzer=())

    assert status["state"] == "freigabe", status
    assert fall.uebergaben(UEBERSETZER_TEXT) == []
    freigabe = fall.uebergaben(FREIGABE)[-1]
    assert "Übersetzt in die Sprache" not in freigabe
    assert "Floskelliste" not in freigabe


@pytest.mark.parametrize("zweite_gut", [False, True])
def test_befund_im_lauf_fragt_den_uebersetzer_einmal_erneut(mehrere, zweite_gut):
    fall = mehrere
    _nur_deutsch(fall.ordner)
    antwort = _englisch()
    falsch, meldung = _falsch(fall.ordner, "verweis")
    zweite = _uebersetzt(fall.ordner) if zweite_gut else falsch

    status = fall.starte(
        antwort,
        uebersetzer=tuple(
            {"event": "done", "translations": t} for t in (falsch, zweite)
        ),
        schreiber=(_brief(antwort["anschreiben"]["plaetze"], email=OHNE_MAIL),),
        pruefer=(OHNE_BEFUND,),
    )

    uebergaben = fall.uebergaben(UEBERSETZER_TEXT)
    assert len(uebergaben) == 2
    assert meldung not in uebergaben[0]
    assert meldung in uebergaben[1]
    if zweite_gut:
        assert status["state"] == "freigabe", status
        return
    assert (status["status"], status["state"]) == (
        "stopped", "translation_check",
    ), status
    assert "zweimal mit Befund" in json.dumps(status, ensure_ascii=False)
    assert not (fall.ausgabe / "lebenslauf.yaml").exists()
    assert not (fall.ausgabe / "anschreiben.md").exists()


# Ablage der Auswahl, ohne ki-dev


def _ablage(ordner, antwort, translation=None, **laufdaten):
    eingelesen = lesen_mit_previous(SimpleNamespace(workdir=ordner, inputs={}))
    daten = {**eingelesen, **_nur_auswahl(antwort), **laufdaten}
    if translation is not None:
        daten["translation"] = translation
    return daten, auswahl_ablegen(SimpleNamespace(workdir=ordner, inputs=daten))


def _pruefe(ergebnis, antwort, abgewiesen=0):
    inputs = {
        "translation_request": ergebnis["translation_request"],
        "translations": antwort, "translation_rejections": abgewiesen,
    }
    return check_translation(SimpleNamespace(inputs=inputs))


def test_fremder_bogen_ohne_bogen_der_sprache_wird_uebersetzt(tmp_path):
    ordner = _sprachordner(tmp_path)
    _nur_deutsch(ordner)

    _, ergebnis = _ablage(ordner, _englisch())

    assert ergebnis["event"] == "translate"
    anfrage = ergebnis["translation_request"]
    assert anfrage["language"] == "en"
    assert {r: e["source"] for r, e in anfrage["entries"].items()} == (
        _quellen(ordner)
    )
    assert not (ordner / "ausgabe" / "lebenslauf.yaml").exists()


def test_mit_uebersetzung_legt_die_ablage_in_der_sprache_ab(tmp_path):
    ordner = _sprachordner(tmp_path)
    _nur_deutsch(ordner)
    antwort = _englisch()
    _, ergebnis = _ablage(ordner, antwort)
    geprueft = _pruefe(ergebnis, _uebersetzt(ordner))

    daten, abgelegt = _ablage(ordner, antwort, geprueft["translation"])
    daten.update(
        abgelegt, plaetze=antwort["anschreiben"]["plaetze"],
        email=OHNE_MAIL,
    )
    brief = brief_ablegen(SimpleNamespace(workdir=ordner, inputs=daten))

    assert geprueft["event"] == "done"
    assert abgelegt["event"] == "done"
    assert abgelegt["fassung"]["titel"] == "Software development"
    assert brief["event"] == "done", brief
    anschreiben = (ordner / "ausgabe" / "anschreiben.md").read_text("utf-8")
    # Der Bogen und seine drei Bausteine, je übersetzt.
    assert anschreiben.count("[en] ") == 4
    assert "{{baustein." not in anschreiben


@pytest.mark.parametrize(
    ("fundstelle", "meldung"),
    [(None, "nenne in language_quote die Stelle der Anzeige"),
     ("   ", "nenne in language_quote die Stelle der Anzeige"),
     ("Bitte auf Englisch.", "steht nicht wörtlich in der Stelle")],
    ids=["fehlt", "leer", "nicht-in-der-anzeige"],
)
def test_uebersetzung_ohne_fundstelle_geht_an_den_auswaehler(
    tmp_path, fundstelle, meldung
):
    ordner = _sprachordner(tmp_path)
    _nur_deutsch(ordner)

    _, ergebnis = _ablage(ordner, _englisch(language_quote=fundstelle))

    assert ergebnis["event"] == "korrektur"
    assert any(meldung in befund for befund in ergebnis["auswahl_befunde"])
    assert ergebnis["translation_request"] is None
    assert ergebnis["language_quote"] is None
    assert not (ordner / "ausgabe" / "lebenslauf.yaml").exists()


def test_fundstelle_mit_anderem_leerraum_genuegt(tmp_path):
    ordner = _sprachordner(tmp_path)
    _nur_deutsch(ordner)
    fundstelle = FUNDSTELLE.replace(" ", "\n  ")

    _, ergebnis = _ablage(ordner, _englisch(language_quote=fundstelle))

    assert ergebnis["event"] == "translate"
    assert ergebnis["language_quote"] == fundstelle


def test_vorgegebene_sprache_braucht_keine_fundstelle(tmp_path):
    ordner = _sprachordner(tmp_path)
    _nur_deutsch(ordner)
    daten, _ = _ablage(ordner, _englisch())

    _, ergebnis = _ablage(
        ordner, _englisch(language_quote=None),
        bewerbung={**(daten["bewerbung"] or {}), "sprache": "en"},
    )

    assert ergebnis["event"] == "translate"


def test_ohne_bogen_bleibt_der_ausgang_ohne_brief(tmp_path):
    ordner = _sprachordner(tmp_path)
    shutil.rmtree(ordner / "anschreiben" / "en")
    antwort = _englisch(anschreiben={"bogen": None})

    _, ergebnis = _ablage(ordner, antwort)

    assert ergebnis["event"] == "ohne_brief"
    assert ergebnis["translation_request"] is None


def test_mit_bogen_der_sprache_bleibt_der_fremde_bogen_ein_befund(tmp_path):
    ordner = _sprachordner(tmp_path)

    _, ergebnis = _ablage(ordner, _englisch())

    assert ergebnis["event"] == "korrektur"
    assert "möglich: en/web" in ergebnis["auswahl_befunde"][0]
    assert ergebnis["translation_request"] is None


def test_ohne_bedarf_gibt_es_keine_anfrage(tmp_path):
    ordner = _sprachordner(tmp_path)

    _, ergebnis = _ablage(ordner, _gemischt())

    assert ergebnis["event"] == "done"
    assert ergebnis["translation_request"] is None
    assert ergebnis["translation"] is None


def _falsch(ordner, art):
    antwort = _uebersetzt(ordner)
    if art == "zahl":
        antwort["anschreiben/de/bausteine/vermerk.md"] = "[en] ohne"
        return antwort, "Zahl fehlt"
    if art == "verweis":
        antwort["web:motivation"] = "Fremd."
        return antwort, "Verweis web:motivation: nicht verlangt"
    antwort[BOGEN] = antwort[BOGEN].replace("{{frei.bezug}}", "{{frei.anders}}")
    return antwort, "Platzhalter fehlt in der Übersetzung: {{frei.bezug}}"


@pytest.mark.parametrize("art", ["zahl", "verweis", "platzhalter"])
def test_befund_der_kontrolle_legt_nichts_ab(tmp_path, art):
    ordner = _sprachordner(tmp_path)
    _nur_deutsch(ordner)
    (ordner / "anschreiben/de/bausteine/vermerk.md").write_text(
        "Anlage: 2 Seiten\n", "utf-8"
    )
    _, ergebnis = _ablage(ordner, _englisch())
    antwort, meldung = _falsch(ordner, art)

    geprueft = _pruefe(ergebnis, antwort)

    assert geprueft["event"] == "rejected"
    assert geprueft["translation"] is None
    assert any(meldung in befund for befund in geprueft["translation_findings"])
    assert not (ordner / "ausgabe").exists() or not any(
        (ordner / "ausgabe").iterdir()
    )
    with pytest.raises(ValueError, match="zweimal mit Befund"):
        _pruefe(ergebnis, antwort, abgewiesen=1)
