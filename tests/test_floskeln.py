"""Floskelliste je Sprache: Lesen, Vergleich und Weg in die Korrekturrunde."""

import json
import shutil
from types import SimpleNamespace

import pytest
from ablauf_beispiele import (
    MEHRBOEGEN,
    _gemischt,
    _sprachordner,
    _wege,
)
from ablauf_hilfen import (
    BEISPIELE,
    KORREKTUR_TEXT,
    OHNE_EMAIL,
    SCHREIBER_TEXT,
    WURZEL,
    _brief,
)

from bewerbung.daten import eingaben_kopieren, eingaben_pruefen
from bewerbung_ops import brief_ablegen, lesen
from bewerbung_ops.phrases import parse_phrases, phrase_findings
from bewerbung_ops.reading import eingaben_lesen

# Erfundene Floskeln; das Paket bringt keine mit.
LEER = "Deshalb bewerbe ich mich bei Ihnen."
LEER_ANDERS = "deshalb  bewerbe\nich mich BEI ihnen."
ERSATZ = "Ich leitete bei Prüfwerk zehn Teams."
FLOSKELN = "# erfunden\n\nDeshalb bewerbe ich mich bei Ihnen\n"


def _befund(platz, phrase):
    return (
        f"Anschreiben: Platz {platz} enthält die Floskel „{phrase}“. "
        "Ersetze den Satz durch eine konkrete Aussage oder streiche ihn."
    )


def _plaetze(bezug):
    return {"stelle": "Entwicklerin.", "bezug": bezug,
            "erfahrung": "Ich baute Dienste."}


def _liste_schreiben(ordner, text=FLOSKELN, sprache="de"):
    (ordner / "anschreiben" / sprache / "floskeln.txt").write_text(
        text, "utf-8"
    )


# Vergleich und Format


@pytest.mark.parametrize(
    "text", [LEER, LEER_ANDERS, f"Ich lese Ihre Stelle. {LEER} Gerne.",
             LEER.upper()],
    ids=["gleich", "leerraum-und-schreibweise", "teil-eines-satzes",
         "grossbuchstaben"],
)
def test_floskel_im_platz_ergibt_befund_mit_platz_und_floskel(text):
    gefunden = phrase_findings(
        {"stelle": "Dev.", "bezug": text}, ["Deshalb bewerbe ich mich bei Ihnen"]
    )

    assert gefunden == [_befund("bezug", "Deshalb bewerbe ich mich bei Ihnen")]


def test_floskel_nur_als_teil_eines_wortes_ist_kein_treffer():
    assert phrase_findings(
        {"bezug": "Ich bewerben mich; sie bewerbet sich."}, ["bewerbe"],
    ) == []
    assert phrase_findings({"bezug": "Ich bewerbe mich."}, ["bewerbe"]) \
        == [_befund("bezug", "bewerbe")]


def test_je_platz_und_floskel_ein_befund():
    gefunden = phrase_findings(
        {"a": "Alpha. Beta.", "b": "Beta.", "c": "Gamma."},
        ["alpha", "beta"],
    )

    assert gefunden == [
        _befund("a", "alpha"), _befund("a", "beta"), _befund("b", "beta"),
    ]


def test_leere_zeilen_und_kommentare_sind_keine_floskeln():
    text = "\n  \n# Kommentar\n   # eingerückt\nEine Floskel \n\nZwei  \n"

    assert parse_phrases(text) == ["Eine Floskel", "Zwei"]
    assert phrase_findings({"a": "Kommentar. Text."}, parse_phrases(text)) \
        == []
    assert parse_phrases("") == []


def test_doppelte_floskel_zaehlt_einmal():
    assert parse_phrases("Eine  Floskel\neine floskel\n") == ["Eine  Floskel"]


# Lesen


def test_lesen_liefert_die_floskeln_je_sprache(tmp_path):
    ordner = _sprachordner(tmp_path)
    _liste_schreiben(ordner, "Erste\n# nein\n\nZweite\n")

    eingaben = eingaben_lesen(ordner)

    assert eingaben["floskeln"] == {"de": ["Erste", "Zweite"], "en": []}
    assert "floskeln.txt" not in json.dumps(eingaben["vorlage"])


@pytest.mark.parametrize(
    "ort",
    ["anschreiben", "anschreiben/de/bausteine", "anschreiben/de/unter"],
)
def test_floskeln_ausserhalb_eines_sprachordners_halten_mit_dateinamen(
    tmp_path, ort,
):
    ordner = _sprachordner(tmp_path)
    (ordner / ort).mkdir(exist_ok=True)
    (ordner / ort / "floskeln.txt").write_text("X\n", "utf-8")

    with pytest.raises(ValueError, match=r"floskeln\.txt") as fehler:
        eingaben_lesen(ordner)

    assert f"{ort}/floskeln.txt" in str(fehler.value)


def test_floskeln_ohne_sprachordner_halten_mit_dateinamen(tmp_path):
    ordner = tmp_path / "flach"
    shutil.copytree(BEISPIELE / "fall", ordner)
    (ordner / "anschreiben").mkdir()
    (ordner / "anschreiben.md").rename(ordner / "anschreiben" / "web.md")
    (ordner / "anschreiben" / "floskeln.txt").write_text("X\n", "utf-8")

    with pytest.raises(ValueError, match=r"anschreiben/floskeln\.txt"):
        eingaben_lesen(ordner)


def test_startbefehl_kopiert_floskeln_in_den_arbeitsordner(tmp_path):
    ordner = _sprachordner(tmp_path / "quelle")
    _liste_schreiben(ordner)
    ziel = tmp_path / "arbeit"
    ziel.mkdir()

    eingaben_kopieren(
        eingaben_pruefen(ordner / "stelle.md", ordner), ziel
    )

    assert (ziel / "anschreiben" / "de" / "floskeln.txt").read_text(
        "utf-8"
    ) == FLOSKELN


# Brief-Ablage


def _ablage(ordner, plaetze, runde=0, email=OHNE_EMAIL, bogen="de/web"):
    daten = {
        **lesen(SimpleNamespace(workdir=ordner, inputs={})),
        "bogen": bogen, "plaetze": plaetze, "email": email, "runde": runde,
        "sprache": bogen.partition("/")[0] if "/" in bogen else "de",
        "translation": None,
    }
    return brief_ablegen(SimpleNamespace(workdir=ordner, inputs=daten))


@pytest.mark.parametrize(
    ("runde", "ereignis", "zaehler"),
    [(0, "ueberarbeiten", 1), (1, "nachbessern", 2)],
    ids=["schreiber", "korrektor"],
)
def test_ablage_leitet_floskel_in_die_korrekturrunde(
    tmp_path, runde, ereignis, zaehler,
):
    ordner = _sprachordner(tmp_path)
    _liste_schreiben(ordner)

    ergebnis = _ablage(ordner, _plaetze(f"Ich lese. {LEER_ANDERS}"), runde)

    assert ergebnis["event"] == ereignis
    assert ergebnis["runde"] == zaehler
    assert ergebnis["brief_befunde"] == [
        _befund("bezug", "Deshalb bewerbe ich mich bei Ihnen")
    ]
    assert ergebnis["brief_bogen"] == "de/web"
    assert not (ordner / "ausgabe" / "anschreiben.md").exists()


def test_ablage_prueft_floskeln_nur_in_gefuellten_plaetzen(tmp_path):
    ordner = _sprachordner(tmp_path)
    fest = "Über eine Einladung zu einem Gespräch freue ich mich."
    baustein = "Mit freundlichen Grüßen"
    assert fest in MEHRBOEGEN["de/web"]
    assert baustein in (
        ordner / "anschreiben" / "de" / "bausteine" / "gruss.md"
    ).read_text("utf-8")
    _liste_schreiben(ordner, f"{fest}\n{baustein}\nMeinen Lebenslauf\n")

    ergebnis = _ablage(ordner, _plaetze("Ich leitete Teams."))

    assert ergebnis["event"] == "done"
    assert ergebnis["brief_befunde"] == []
    assert (ordner / "ausgabe" / "anschreiben.md").exists()


def test_ablage_ohne_floskelliste_oder_andere_sprache_legt_ab(tmp_path):
    ordner = _sprachordner(tmp_path)
    plaetze = _plaetze(LEER)

    ohne = _ablage(ordner, plaetze)
    _liste_schreiben(ordner, "Deshalb bewerbe ich mich bei Ihnen\n", "en")
    andere = _ablage(ordner, plaetze)

    assert (ohne["event"], andere["event"]) == ("done", "done")


def test_befund_zu_plaetzen_geht_vor_den_floskeln(tmp_path):
    ordner = _sprachordner(tmp_path)
    _liste_schreiben(ordner)
    plaetze = {"stelle": "Dev.", "bezug": LEER}

    ergebnis = _ablage(ordner, plaetze)

    assert ergebnis["event"] == "korrektur"
    assert ergebnis["runde"] == 0
    assert all("Floskel" not in b for b in ergebnis["brief_befunde"])


# Ablauf mit der echten bewerbung.toml


def _ersetzung(alt, neu):
    return {
        "event": "done", "ersetzungen": [{"alt": alt, "neu": neu}],
        "email_neu": None, "kept": [],
    }


def test_floskel_geht_in_die_korrekturrunde_und_nicht_zurueck_in_den_brief(
    mehrere,
):
    _liste_schreiben(mehrere.ordner)

    status = mehrere.starte(
        _gemischt(),
        schreiber=(
            _brief(_plaetze(f"Ich lese. {LEER_ANDERS} Danke.")),
            _ersetzung(LEER_ANDERS, ERSATZ),
        ),
    )

    assert status["state"] == "freigabe"
    wege = _wege(mehrere)
    assert ("brief_ablage", "ueberarbeiten", "ueberarbeitung") in wege
    assert ("anwenden", "done", "brief_ablage") in wege
    assert ("brief_ablage", "korrektur", "brief") not in wege
    assert len(mehrere.uebergaben(SCHREIBER_TEXT)) == 1
    (korrektur,) = mehrere.uebergaben(KORREKTUR_TEXT)
    assert _befund("bezug", "Deshalb bewerbe ich mich bei Ihnen") in korrektur
    brief = (mehrere.ausgabe / "anschreiben.md").read_text("utf-8")
    assert ERSATZ in brief
    assert "bewerbe" not in brief


def test_floskel_nach_den_runden_des_schreibers_geht_an_den_korrektor(
    mehrere,
):
    _liste_schreiben(mehrere.ordner)

    status = mehrere.starte(
        _gemischt(),
        schreiber=(
            _brief(_plaetze(f"Ich lese. {LEER}")),
            _ersetzung(LEER, f"{LEER} Ja."),
        ),
        korrektor=(_ersetzung(f"{LEER} Ja.", ERSATZ),),
    )

    assert status["state"] == "freigabe"
    wege = _wege(mehrere)
    assert ("brief_ablage", "ueberarbeiten", "ueberarbeitung") in wege
    assert ("brief_ablage", "nachbessern", "nachbesserung") in wege
    _, beim_korrektor = mehrere.uebergaben(KORREKTUR_TEXT)
    assert _befund(
        "bezug", "Deshalb bewerbe ich mich bei Ihnen"
    ) in beim_korrektor
    assert ERSATZ in (mehrere.ausgabe / "anschreiben.md").read_text("utf-8")


def test_ohne_floskelliste_verhaelt_sich_der_ablauf_wie_bisher(mehrere):
    status = mehrere.starte(
        _gemischt(), schreiber=(_brief(_plaetze(LEER)),),
    )

    assert status["state"] == "freigabe"
    wege = _wege(mehrere)
    assert ("brief_ablage", "done", "pruefung") in wege
    assert not [w for w in wege if w[0] == "anwenden"]
    assert LEER in (mehrere.ausgabe / "anschreiben.md").read_text("utf-8")


def test_floskeln_ausserhalb_eines_sprachordners_halten_den_lauf_vor_der_ki(
    mehrere,
):
    (mehrere.ordner / "anschreiben" / "floskeln.txt").write_text(
        "X\n", "utf-8"
    )

    status = mehrere.starte(_gemischt())

    assert (status["status"], status["state"]) == ("stopped", "einlesen")
    assert "anschreiben/floskeln.txt" in json.dumps(
        status, ensure_ascii=False
    )
    assert mehrere.uebergaben() == []


def test_readme_beschreibt_ort_format_vergleich_und_weg():
    readme = (WURZEL / "docs" / "daten.md").read_text("utf-8")
    abschnitt = readme.partition("## Floskelliste")[2].partition("\n## ")[0]

    for teil in ("anschreiben/<sprache>/floskeln.txt", "UTF-8",
                 "eine\n  Floskel je Zeile", "Groß- und Kleinschreibung",
                 "Wortgrenzen", "gefüllten Plätze", "Korrekturrunde",
                 "max_agent_calls"):
        assert teil in abschnitt, teil
