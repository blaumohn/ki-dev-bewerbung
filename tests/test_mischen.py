"""Mehrere Lebenslauf-Fassungen: Grundlage wählen, Elemente mischen."""

from pathlib import Path

import pytest
import yaml

from bewerbung_ops.auswahl import auswahl_befunde, bauen

MEHRERE = Path(__file__).resolve().parent.parent / "beispiele" / "mehrere"
FREI = {"web:profil.motivation": "Tests machen Webdienste verlässlich."}
GEMISCHT = {
    "web:stationen": ["web:stationen.0", "test:stationen.1",
                      "web:stationen.1"],
    "web:stationen.0.stichpunkte": [
        "test:stationen.0.stichpunkte.0", "web:stationen.0.stichpunkte.0",
    ],
    "test:stationen.1.stichpunkte": ["test:stationen.1.stichpunkte.0"],
    "web:kenntnisse": ["web:kenntnisse.0", "test:kenntnisse.1"],
}


@pytest.fixture
def dateien():
    return {
        pfad.stem: yaml.safe_load(pfad.read_text("utf-8"))
        for pfad in sorted((MEHRERE / "lebenslauf").glob("*.yaml"))
    }


def _blaetter(wert, weg=()):
    if isinstance(wert, dict):
        teile = wert.items()
    elif isinstance(wert, list):
        teile = enumerate(wert)
    else:
        return {weg: wert}
    return {
        pfad: blatt
        for teil, inhalt in teile
        for pfad, blatt in _blaetter(inhalt, (*weg, teil)).items()
    }


def _quelle(dateien, verweis):
    datei, _, pfad = verweis.partition(":")
    wert = dateien[datei]
    for teil in pfad.split("."):
        wert = wert[int(teil)] if isinstance(wert, list) else wert[teil]
    return wert


def test_fassung_mischt_elemente_aus_beiden_dateien(dateien):
    assert auswahl_befunde(dateien, "web", GEMISCHT, FREI) == []

    fassung = bauen(dateien, "web", GEMISCHT, FREI)

    web, test = dateien["web"], dateien["test"]
    assert [s["firma"] for s in fassung["stationen"]] == [
        "Nordlicht Software AG", "Prüfwerk GmbH", "Datenhof eG",
    ]
    assert fassung["stationen"][0]["stichpunkte"] == [
        "Automatische Tests eingeführt", "Webdienste in Python entwickelt",
    ]
    assert fassung["stationen"][1] == {
        **test["stationen"][1],
        "stichpunkte": test["stationen"][1]["stichpunkte"][:1],
    }
    assert fassung["kenntnisse"] == ["Python", "pytest"]
    assert fassung["profil"]["berufsbezeichnung"] == "Softwareentwicklung"
    # Aufbau und Schlüsselreihenfolge der Grundlage.
    assert list(fassung) == list(web)
    assert list(fassung["profil"]) == list(web["profil"])


def test_jedes_blatt_gleicht_der_quelle_am_verweis(dateien):
    # Herkunft jedes Listenelements der Fassung.
    herkunft = {
        ("stationen", 0): "web:stationen.0",
        ("stationen", 0, "stichpunkte", 0):
            "test:stationen.0.stichpunkte.0",
        ("stationen", 0, "stichpunkte", 1): "web:stationen.0.stichpunkte.0",
        ("stationen", 1): "test:stationen.1",
        ("stationen", 1, "stichpunkte", 0):
            "test:stationen.1.stichpunkte.0",
        ("stationen", 2): "web:stationen.1",
        ("kenntnisse", 0): "web:kenntnisse.0",
        ("kenntnisse", 1): "test:kenntnisse.1",
    }

    blaetter = _blaetter(bauen(dateien, "web", GEMISCHT, FREI))

    assert blaetter.pop(("profil", "motivation")) == FREI[
        "web:profil.motivation"
    ]
    assert blaetter
    for weg, blatt in blaetter.items():
        laengen = [n for n in range(len(weg), 0, -1) if weg[:n] in herkunft]
        if laengen:
            n = laengen[0]
            rest = ".".join(map(str, weg[n:]))
            verweis = herkunft[weg[:n]] + (f".{rest}" if rest else "")
        else:
            verweis = "web:" + ".".join(map(str, weg))
        quelle = _quelle(dateien, verweis)
        assert blatt == quelle, verweis
        assert type(blatt) is type(quelle), verweis


def test_gewaehltes_element_behaelt_seinen_aufbau():
    dateien = {"a": {"l": [{"x": 1, "y": 2}]}, "b": {"l": [{"y": 3, "x": 4,
                                                            "z": 5}]}}
    auswahl = {"a:l": ["b:l.0", "a:l.0"]}

    assert auswahl_befunde(dateien, "a", auswahl, {}) == []
    fassung = bauen(dateien, "a", auswahl, {})

    assert fassung == {"l": [{"y": 3, "x": 4, "z": 5}, {"x": 1, "y": 2}]}
    assert list(fassung["l"][0]) == ["y", "x", "z"]


def test_nicht_genannte_liste_bleibt_wie_in_ihrer_datei(dateien):
    auswahl = {"web:stationen": ["test:stationen.1"]}

    fassung = bauen(dateien, "web", auswahl, FREI)

    assert fassung["stationen"] == [dateien["test"]["stationen"][1]]
    assert fassung["kenntnisse"] == dateien["web"]["kenntnisse"]


@pytest.mark.parametrize(
    ("auswahl", "verweis", "text"),
    [
        ({"web:stationen.0.stichpunkte": ["test:stationen.1.stichpunkte.0"]},
         "test:stationen.1.stichpunkte.0", "anderen Element"),
        ({"web:kenntnisse": ["test:stationen.0.stichpunkte.0"]},
         "test:stationen.0.stichpunkte.0", "nicht am Weg"),
        ({"web:kenntnisse": ["test:stationen.0"]},
         "test:stationen.0", "nicht am Weg"),
        ({"web:kenntnisse": ["web:kenntnisse.0", "test:kenntnisse.0"]},
         "test:kenntnisse.0", "doppelt"),
        ({"web:stationen": ["web:stationen.0", "test:stationen.0"]},
         "test:stationen.0", "doppelt"),
        ({"web:kenntnisse": ["alt:kenntnisse.0"]},
         "alt:kenntnisse.0", "kein Element"),
        ({"test:kenntnisse": ["test:kenntnisse.0"]},
         "test:kenntnisse", "keine Liste der gebauten Fassung"),
        ({"web:stationen": ["web:stationen.0"],
          "web:stationen.1.stichpunkte": ["web:stationen.1.stichpunkte.0"]},
         "web:stationen.1.stichpunkte", "keine Liste der gebauten Fassung"),
    ],
    ids=["andere-station", "fremder-weg", "fremder-weg-element",
         "doppelter-wert", "doppelte-station", "unbekannte-datei",
         "liste-nicht-gewaehlt", "liste-im-nicht-gewaehlten-element"],
)
def test_falsche_mischung_ist_ein_befund(dateien, auswahl, verweis, text):
    [befund] = auswahl_befunde(dateien, "web", auswahl, FREI)

    assert f" {verweis} " in befund
    assert text in befund


def test_unbekannte_grundlage_ist_ein_befund(dateien):
    [befund] = auswahl_befunde(dateien, "alt", {}, FREI)

    assert " alt " in befund


def test_freie_plaetze_nur_der_gebauten_fassung(dateien):
    frei = {"test:profil.motivation": "Text."}

    befunde = auswahl_befunde(dateien, "web", {}, frei)

    assert len(befunde) == 2
    assert " web:profil.motivation " in befunde[0]
    assert " test:profil.motivation " in befunde[1]


def test_freier_platz_im_gewaehlten_element_traegt_seinen_vorsatz():
    dateien = {"a": {"l": ["fest"]}, "b": {"l": ["<Anlass>"]}}
    auswahl = {"a:l": ["b:l.0"]}
    frei = {"b:l.0": "Eigener Text."}

    assert auswahl_befunde(dateien, "a", auswahl, frei) == []
    assert bauen(dateien, "a", auswahl, frei) == {"l": ["Eigener Text."]}


def test_einzelwerte_vergleichen_typgenau_ohne_freie_plaetze():
    dateien = {
        "a": {"l": [{"x": True, "t": "<A>", "p": ["eins"]}]},
        "b": {"l": [{"x": 1, "p": ["zwei"]}, {"x": True, "t": "<B>",
                                               "p": ["drei"]}]},
    }
    gleich = {"a:l.0.p": ["a:l.0.p.0", "b:l.1.p.0"]}
    anders = {"a:l.0.p": ["b:l.0.p.0"]}

    assert auswahl_befunde(dateien, "a", gleich, {"a:l.0.t": "T"}) == []
    assert bauen(dateien, "a", gleich, {"a:l.0.t": "T"})["l"][0]["p"] == [
        "eins", "drei",
    ]
    [befund] = auswahl_befunde(dateien, "a", anders, {"a:l.0.t": "T"})
    assert " b:l.0.p.0 " in befund


def test_readme_erklaert_ordner_grundlage_mischregel_und_grenze():
    readme = (MEHRERE.parent.parent / "README.md").read_text("utf-8")

    for text in ("`lebenslauf/`", "**Grundlage.**", "`basis`",
                 "**Mischregel.**", "**Längengrenze.**",
                 "--handoff-max-chars", "`web:stationen.1`"):
        assert text in readme
    assert "versteht der Ablauf noch nicht" not in readme


OHNE_EINZELWERTE = {
    "a": {"l": [{"t": "<a>", "p": ["x"]}, {"t": "<b>", "p": ["y"]}]},
}


def test_elemente_ohne_einzelwerte_sind_nie_doppelt():
    auswahl = {"a:l": ["a:l.0", "a:l.1"]}
    frei = {"a:l.0.t": "A.", "a:l.1.t": "B."}

    assert auswahl_befunde(OHNE_EINZELWERTE, "a", auswahl, frei) == []
    assert bauen(OHNE_EINZELWERTE, "a", auswahl, frei) == {
        "l": [{"t": "A.", "p": ["x"]}, {"t": "B.", "p": ["y"]}],
    }


def test_element_ohne_einzelwerte_mischt_sich_mit_keinem_anderen():
    dateien = {**OHNE_EINZELWERTE, "b": {"l": [{"t": "<c>", "p": ["z"]}]}}
    frei = {"a:l.0.t": "A.", "a:l.1.t": "B."}

    for fremd in ("a:l.1.p.0", "b:l.0.p.0"):
        auswahl = {"a:l.0.p": ["a:l.0.p.0", fremd]}
        [befund] = auswahl_befunde(dateien, "a", auswahl, frei)
        assert f" {fremd} " in befund
        assert "anderen Element" in befund
    eigen = {"a:l.0.p": ["a:l.0.p.0"]}
    assert auswahl_befunde(dateien, "a", eigen, frei) == []


def test_kein_folgebefund_zu_freien_plaetzen_eines_doppels():
    dateien = {
        "a": {"l": [{"n": 1, "t": "<a>"}]},
        "b": {"l": [{"n": 1, "t": "<b>"}]},
    }
    auswahl = {"a:l": ["a:l.0", "b:l.0"]}
    frei = {"a:l.0.t": "A.", "b:l.0.t": "B."}

    [befund] = auswahl_befunde(dateien, "a", auswahl, frei)

    assert " b:l.0 ist doppelt" in befund


def test_gleicher_wert_aus_einer_datei_ist_doppelt():
    dateien = {"a": {"k": ["Python", "Python"]}}

    [befund] = auswahl_befunde(dateien, "a", {"a:k": ["a:k.0", "a:k.1"]},
                               {})

    assert " a:k.1 " in befund
