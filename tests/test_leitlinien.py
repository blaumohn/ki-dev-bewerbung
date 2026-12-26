"""Leitlinien je Rolle und Hinweise in den Korrekturrunden."""

import json
import shutil
from types import SimpleNamespace

import ablauf_hilfen
import pytest
from ablauf_beispiele import (
    ERSTER,
    _aendere,
    _befund,
    _ersetzung,
    _gemischt,
    _hinweisblock,
    _sprachordner,
    _wege,
)
from ablauf_hilfen import (
    KORREKTUR_TEXT,
    OHNE_BEFUND,
    SCHREIBER_TEXT,
    VORLAGEN,
    WURZEL,
    _antwort,
    _brief,
)
from blind_hilfen import BLIND_TEXT, OHNE_EINDRUCK
from vorab_hilfen import _vorab_antwort
from wording_hilfen import (
    ABSTIMMUNG_TEXT,
    LESER_TEXT,
    STICHWORTE,
    _lesung_eins,
    _urteil,
    _wording,
)

from bewerbung_ops.blocks import BLOCKS
from bewerbung_ops.reading import eingaben_lesen

FRAGEN_TEXT = (VORLAGEN / "pre-questions.txt").read_text("utf-8")
BRIEFSAETZE = "\n## Leitlinien für Sätze im Brief\n"
PAKET = {
    rolle: (VORLAGEN / f"leitlinien-{rolle}.txt").read_text("utf-8").strip()
    for rolle in ("schreiber", "auswaehler")
}


def _schreiben(ordner, rolle, sprache, text):
    pfad = ordner / "anschreiben" / sprache / f"leitlinien-{rolle}.md"
    pfad.write_text(text, "utf-8")


def _eigene(ordner):
    """Je Rolle und Sprache ein erkennbarer Text."""
    for rolle in PAKET:
        for sprache in ("de", "en"):
            _schreiben(ordner, rolle, sprache, f"- {rolle} {sprache}\n")


def _erwartet(uebergabe, rolle, *sprachen):
    """Die Paketdatei der Rolle, dahinter genau die Texte der Sprachen."""
    andere = {"schreiber": "auswaehler", "auswaehler": "schreiber"}[rolle]
    assert PAKET[andere] not in uebergabe
    assert BRIEFSAETZE not in uebergabe
    ende = uebergabe.index(PAKET[rolle]) + len(PAKET[rolle])
    for sprache in ("de", "en"):
        text = f"### Leitlinien des Menschen ({sprache})\n\n- {rolle} {sprache}"
        if sprache in sprachen:
            assert text in uebergabe[ende:]
        else:
            assert text not in uebergabe


# Lesen


def test_leitlinien_des_datenordners_je_sprache_und_kein_bogen(tmp_path):
    ordner = _sprachordner(tmp_path)
    _eigene(ordner)

    gelesen = eingaben_lesen(ordner)

    for rolle, paket in PAKET.items():
        leitlinien = gelesen["leitlinien"][rolle]
        assert leitlinien["paket"].strip() == paket
        assert leitlinien["sprachen"] == {
            "de": f"- {rolle} de\n", "en": f"- {rolle} en\n",
        }
    assert sorted(gelesen["vorlage"]) == ["de/web", "en/web"]
    assert [d["name"] for d in gelesen["dateien"]["letters"]] == [
        "de/web", "en/web",
    ]


def test_ohne_datei_im_datenordner_nur_das_paket(tmp_path):
    ordner = _sprachordner(tmp_path)
    for pfad in ordner.rglob("leitlinien-*.md"):
        pfad.unlink()

    gelesen = eingaben_lesen(ordner)

    for leitlinien in gelesen["leitlinien"].values():
        assert leitlinien["sprachen"] == {}


def test_unlesbare_datei_im_datenordner_haelt_mit_namen(tmp_path):
    ordner = _sprachordner(tmp_path)
    (ordner / "anschreiben" / "de" / "leitlinien-schreiber.md").write_bytes(
        b"\xff\xfe"
    )

    with pytest.raises(ValueError, match="de/leitlinien-schreiber.md"):
        eingaben_lesen(ordner)


@pytest.mark.parametrize(
    "ort", ["anschreiben", "anschreiben/de/bausteine"],
    ids=["ueber-den-sprachordnern", "bei-den-bausteinen"],
)
def test_leitlinien_am_falschen_ort_halten_mit_namen(tmp_path, ort):
    ordner = _sprachordner(tmp_path)
    (ordner / ort / "leitlinien-schreiber.md").write_text("- x\n", "utf-8")

    with pytest.raises(ValueError, match=f"{ort}/leitlinien-schreiber.md"):
        eingaben_lesen(ordner)


# Block


@pytest.mark.parametrize(
    ("bewerbung", "sprachen"),
    [(None, ("de", "en")), ({"titel": "T"}, ("de", "en")),
     ({"titel": "T", "sprache": "en"}, ("en",))],
    ids=["ohne-bewerbung", "ohne-sprache", "mit-sprache"],
)
def test_auswaehler_bekommt_ohne_sprache_alle_sprachordner(
    bewerbung, sprachen,
):
    leitlinien = {
        rolle: {
            "paket": paket,
            "sprachen": {s: f"- {rolle} {s}" for s in ("de", "en")},
        }
        for rolle, paket in PAKET.items()
    }
    turn = SimpleNamespace(
        state="auswahl",
        data={"leitlinien": leitlinien, "bewerbung": bewerbung},
    )

    text = "\n".join(BLOCKS["leitlinien"](turn))

    _erwartet(text, "auswaehler", *sprachen)


# Übergaben


def test_jede_uebergabe_traegt_leitlinien_und_hinweis(mehrere):
    """Auswahl, Brief, Überarbeitung und Nachbesserung nach einem Hinweis."""
    _eigene(mehrere.ordner)
    plaetze = {
        "stelle": "Entwicklerin.", "bezug": "Ich leitete Teams.",
        "erfahrung": "Ich baute Dienste.",
    }
    befund = _befund("brief", "Zu lang.")
    mehrere.starte(
        _gemischt(), _gemischt(),
        schreiber=(
            _brief(plaetze), _brief(plaetze),
            _ersetzung(("Ich baute Dienste.", "Ich baute zwei Dienste.")),
        ),
        korrektor=(
            _ersetzung(("Ich baute zwei Dienste.", "Ich baute drei.")),
        ),
        pruefer=(OHNE_BEFUND, befund, befund, OHNE_BEFUND),
    )

    status = _aendere(mehrere, ERSTER)

    assert status["state"] == "freigabe", status
    wege = _wege(mehrere)
    assert ("auswertung", "ueberarbeiten", "ueberarbeitung") in wege
    assert ("auswertung", "nachbessern", "nachbesserung") in wege
    for uebergabe in mehrere.uebergaben():
        _erwartet(uebergabe, "auswaehler", "de", "en")
    briefe = mehrere.uebergaben(SCHREIBER_TEXT)
    korrekturen = mehrere.uebergaben(KORREKTUR_TEXT)
    assert (len(briefe), len(korrekturen)) == (2, 2)
    for uebergabe in [*briefe, *korrekturen]:
        _erwartet(uebergabe, "schreiber", "de")
    for uebergabe in korrekturen:
        assert f"    {ERSTER}" in _hinweisblock(uebergabe)


def _abschnitt(text):
    """Der Text bis zur nächsten Überschrift zweiter Ebene."""
    return text.partition("\n## ")[0].strip()


def _beide_rollen(uebergabe):
    """Die Abschnitte des Auswählers und des Schreibers, in dieser Folge."""
    assert uebergabe.count("\n## Leitlinien\n") == 1
    assert uebergabe.count(BRIEFSAETZE) == 1
    eigene, _, briefsaetze = uebergabe.partition("\n## Leitlinien\n")[
        2
    ].partition(BRIEFSAETZE)
    return _abschnitt(eigene), _abschnitt(briefsaetze)


def _bis_zur_abstimmung(fall):
    """Lauf über Vorabfragen, Abstimmung und beide Lesungen zum Halt."""
    urteil = _urteil(_wording(1, zitate=(
        "Webdienste in Python weiterentwickeln",
        "Automatische Tests aufbauen und pflegen",
    )))
    fall.starte(
        _gemischt(), vorab=[_vorab_antwort(fall.ordner), urteil],
        blind_reader=(_lesung_eins(), _lesung_eins(), *OHNE_EINDRUCK),
    )
    status = fall.beantworte_vorab({"number": 1, "text": STICHWORTE})
    assert status["state"] == "pre_wording", status


def test_vorabfragen_und_fassungen_bekommen_beide_leitlinien(mehrere):
    _eigene(mehrere.ordner)

    _bis_zur_abstimmung(mehrere)

    (fragen,) = mehrere.uebergaben(FRAGEN_TEXT)
    (fassungen,) = mehrere.uebergaben(ABSTIMMUNG_TEXT)
    for uebergabe in (fragen, fassungen):
        assert _beide_rollen(uebergabe) == tuple(
            f"{PAKET[rolle]}\n\n"
            f"### Leitlinien des Menschen (de)\n\n- {rolle} de"
            for rolle in ("auswaehler", "schreiber")
        )


def test_ohne_eigene_leitlinien_des_schreibers_nur_die_des_pakets(mehrere):
    _eigene(mehrere.ordner)
    (mehrere.ordner / "anschreiben" / "de" / "leitlinien-schreiber.md").unlink()

    _bis_zur_abstimmung(mehrere)

    for rollentext in (FRAGEN_TEXT, ABSTIMMUNG_TEXT):
        (uebergabe,) = mehrere.uebergaben(rollentext)
        eigene, briefsaetze = _beide_rollen(uebergabe)
        assert "- auswaehler de" in eigene
        assert briefsaetze == PAKET["schreiber"]


def test_leser_ohne_vorwissen_bekommt_keine_leitlinien(mehrere):
    _eigene(mehrere.ordner)
    _bis_zur_abstimmung(mehrere)

    status = mehrere.beantworte_vorab({"number": 1, "version": 1})

    assert status["state"] == "freigabe", status
    lesungen = mehrere.uebergaben(LESER_TEXT)
    briefe = mehrere.uebergaben(BLIND_TEXT)
    assert len(lesungen) == 2
    assert briefe
    for uebergabe in [*lesungen, *briefe]:
        assert "Leitlinien" not in uebergabe
        for rolle, paket in PAKET.items():
            assert paket not in uebergabe
            assert f"- {rolle} de" not in uebergabe


@pytest.fixture
def paketkopie(tmp_path, monkeypatch):
    """Eine Kopie des Pakets; der Lauf nutzt ihre Ablaufdatei."""
    ziel = tmp_path / "paket"
    for name in ("bewerbung_ops", "templates"):
        shutil.copytree(
            WURZEL / name, ziel / name,
            ignore=shutil.ignore_patterns("__pycache__"),
        )
    shutil.copyfile(WURZEL / "bewerbung.toml", ziel / "bewerbung.toml")
    monkeypatch.setattr(ablauf_hilfen, "ABLAUF", ziel / "bewerbung.toml")
    return ziel


@pytest.mark.parametrize("rolle", ["schreiber", "auswaehler"])
def test_fehlende_paketdatei_haelt_vor_dem_ersten_aufruf(
    fall, paketkopie, rolle,
):
    name = f"leitlinien-{rolle}.txt"
    (paketkopie / "templates" / "bewerbung" / name).unlink()

    status = fall.starte(_antwort())

    assert (status["status"], status["state"]) == ("stopped", "einlesen")
    assert name in json.dumps(status, ensure_ascii=False)
    assert fall.uebergaben() == []


# Rollentexte


@pytest.mark.parametrize(("vorlage", "saetze"), [
    (FRAGEN_TEXT, "Vorschläge"), (ABSTIMMUNG_TEXT, "Fassungen"),
], ids=["pre-questions", "wording"])
def test_vorlagen_verlangen_die_leitlinien_fuer_briefsaetze(vorlage, saetze):
    assert (
        f"- {saetze} halten die Leitlinien für Sätze im Brief ein; Regeln "
        "über den ganzen Brief gelten dort nicht."
    ) in " ".join(vorlage.split())


@pytest.mark.parametrize(
    "pfad",
    [*sorted(VORLAGEN.glob("leitlinien-*.txt")),
     *sorted((WURZEL / "beispiele").rglob("leitlinien-*.md"))],
    ids=lambda pfad: f"{pfad.parent.name}/{pfad.name}",
)
def test_leitlinien_dateien_sind_listen(pfad):
    zeilen = pfad.read_text("utf-8").splitlines()

    assert zeilen[0].startswith("- ")
    for zeile in zeilen:
        assert zeile.startswith(("- ", "  ")), zeile


def test_schreiber_leitlinien_nennen_spiegeln_und_volle_passung():
    text = " ".join(PAKET["schreiber"].split())

    for teil in (
        "Verweise nicht auf die Anzeige als Ganzes",
        "behaupte nicht, alles Verlangte zu erfüllen",
        "was Ihre Anzeige gemeinsam verlangt",
        "Ich erfülle alle Ihre Anforderungen.",
    ):
        assert teil in text, teil
