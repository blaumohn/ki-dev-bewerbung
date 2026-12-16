from pathlib import Path

import pytest
import yaml

from bewerbung_ops.auswahl import (
    auswahl_befunde,
    bauen,
    eindeutig_pruefen,
    mit_verweisen,
)
from bewerbung_ops.store import schreiben

FALL = Path(__file__).resolve().parent.parent / "beispiele" / "fall"
PLATZ = "lebenslauf:motivation"
FREI = {PLATZ: "Touren planen reizt mich."}
STATIONEN = "lebenslauf:berufserfahrung"
PUNKTE = "lebenslauf:berufserfahrung.0.stellen.0.punkte"


@pytest.fixture
def daten():
    return yaml.safe_load((FALL / "lebenslauf.yaml").read_text("utf-8"))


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


def test_auswahl_bestimmt_elemente_und_reihenfolge(daten):
    # Auch Teilmenge: Das mittlere Element fällt weg.
    auswahl = {
        STATIONEN: [f"{STATIONEN}.1", f"{STATIONEN}.0"],
        PUNKTE: [f"{PUNKTE}.2", f"{PUNKTE}.0"],
    }

    fassung = bauen({"lebenslauf": daten}, "lebenslauf", auswahl, FREI, "de")

    assert auswahl_befunde({"lebenslauf": daten}, "lebenslauf", auswahl, FREI, "de") == []
    assert [s["unternehmen"] for s in fassung["berufserfahrung"]] == [
        "Datenhof eG", "Nordlicht Software AG",
    ]
    # Station 0 steht nun hinten; ihr Verweis bleibt der Weg der Quelle.
    stelle = fassung["berufserfahrung"][1]["stellen"][0]
    assert [p["text"] for p in stelle["punkte"]] == [
        "Datenbankabfragen beschleunigt", "Webdienste in Python entwickelt",
    ]
    assert fassung["berufserfahrung"][0] == daten["berufserfahrung"][1]


def test_jedes_blatt_gleicht_der_quelle(daten):
    auswahl = {
        STATIONEN: [f"{STATIONEN}.1", f"{STATIONEN}.0"],
        PUNKTE: [f"{PUNKTE}.2"],
    }
    quelle = _blaetter(daten)
    # Wege der Ausgabe auf Wege der Quelle zurückführen.
    herkunft = {
        ("berufserfahrung", 0): ("berufserfahrung", 1),
        ("berufserfahrung", 1): ("berufserfahrung", 0),
    }

    fassung = _blaetter(bauen({"lebenslauf": daten}, "lebenslauf", auswahl, FREI, "de"))

    frei = fassung.pop(("motivation",))
    assert frei == FREI[PLATZ]
    assert len(fassung) == len(quelle) - 3
    for weg, blatt in fassung.items():
        weg_quelle = herkunft.get(weg[:2], weg[:2]) + weg[2:]
        if weg_quelle[:5] == ("berufserfahrung", 0, "stellen", 0, "punkte"):
            weg_quelle = (*weg_quelle[:5], 2, *weg_quelle[6:])
        assert blatt == quelle[weg_quelle]
        assert type(blatt) is type(quelle[weg_quelle])


def test_ohne_auswahl_bleiben_listen_und_schluessel_wie_in_der_quelle(daten):
    fassung = bauen({"lebenslauf": daten}, "lebenslauf", {}, FREI, "de")

    daten["motivation"] = FREI[PLATZ]
    assert fassung == daten
    assert list(fassung) == list(daten)
    assert list(fassung["berufserfahrung"][0]) == list(daten["berufserfahrung"][0])


def test_leere_auswahl_ergibt_leere_liste(daten):
    assert bauen({"lebenslauf": daten}, "lebenslauf", {STATIONEN: []}, FREI, "de")["berufserfahrung"] == []


def test_werte_ausser_text_bleiben_unveraendert():
    daten = {"a": [None, True, 0, 1.5, "", [], {}], "b": "<a> und <b>"}

    assert bauen({"lebenslauf": daten}, "lebenslauf", {}, {}, "de") == daten
    assert auswahl_befunde({"lebenslauf": daten}, "lebenslauf", {}, {}, "de") == []


def test_platzhalter_bleiben_in_ladbarem_yaml_stehen(daten, tmp_path):
    daten["titel"] = "{{kontakt.name}}"
    schreiben(tmp_path, {}, "", bauen({"lebenslauf": daten}, "lebenslauf", {}, FREI, "de"))

    datei = tmp_path / "ausgabe" / "lebenslauf.yaml"
    geladen = yaml.safe_load(datei.read_text("utf-8"))
    assert geladen["titel"] == "{{kontakt.name}}"


def test_freier_platz_mit_zeilenumbruch_wird_gefuellt():
    # So liest YAML einen Textblock mit |.
    daten = {"a": "<Motivation:\nzwei Sätze>\n", "b": ["<Anlass>"]}
    frei = {"lebenslauf:a": "Eins.", "lebenslauf:b.0": "Zwei."}

    assert auswahl_befunde({"lebenslauf": daten}, "lebenslauf", {}, frei, "de") == []
    assert bauen({"lebenslauf": daten}, "lebenslauf", {}, frei, "de") == {"a": "Eins.", "b": ["Zwei."]}


@pytest.mark.parametrize(
    ("auswahl", "verweis"),
    [
        ({"lebenslauf:hobbys": []}, "lebenslauf:hobbys"),
        ({"lebenslauf:profil": []}, "lebenslauf:profil"),
        ({"stationen": []}, "stationen"),
        ({STATIONEN: [f"{STATIONEN}.2"]}, f"{STATIONEN}.2"),
        ({STATIONEN: [f"{STATIONEN}.00"]}, f"{STATIONEN}.00"),
        ({STATIONEN: [f"{PUNKTE}.0"]}, f"{PUNKTE}.0"),
        ({STATIONEN: [f"{STATIONEN}.1"] * 3}, f"{STATIONEN}.1"),
    ],
    ids=["liste-unbekannt", "keine-liste", "ohne-datei",
         "element-fehlt", "andere-schreibweise", "andere-liste", "doppelt"],
)
def test_falscher_verweis_hat_einen_befund(daten, auswahl, verweis):
    [befund] = auswahl_befunde({"lebenslauf": daten}, "lebenslauf", auswahl, FREI, "de")

    assert f" {verweis} " in befund


@pytest.mark.parametrize(
    ("frei", "verweis"),
    [
        ({}, PLATZ),
        ({**FREI, "lebenslauf:hobby": "x"},
         "lebenslauf:hobby"),
        ({**FREI, "lebenslauf:kenntnisse.0.wert": "x"},
         "lebenslauf:kenntnisse.0.wert"),
        ({PLATZ: ""}, PLATZ),
        ({PLATZ: " \n"}, PLATZ),
        ({PLATZ: "Ich bin {{kontakt.name}}."}, PLATZ),
        ({PLATZ: "Ende}}"}, PLATZ),
        ({PLATZ: "<Motivation: zwei Sätze>"}, PLATZ),
    ],
    ids=["fehlt", "unbekannt", "kein-platz", "leer", "nur-leerraum",
         "platzhalter", "klammern", "freier-platz"],
)
def test_falscher_freier_text_hat_einen_befund(daten, frei, verweis):
    [befund] = auswahl_befunde({"lebenslauf": daten}, "lebenslauf", {}, frei, "de")

    assert f" {verweis} " in befund


def test_freier_platz_zaehlt_nur_in_der_gebauten_fassung():
    daten = {"a": [{"b": "<Text>"}, {"b": "fest"}]}
    auswahl = {"lebenslauf:a": ["lebenslauf:a.1"]}

    assert auswahl_befunde({"lebenslauf": daten}, "lebenslauf", auswahl, {}, "de") == []
    [befund] = auswahl_befunde({"lebenslauf": daten}, "lebenslauf", auswahl, {"lebenslauf:a.0.b": "x"}, "de")
    assert "lebenslauf:a.0.b" in befund
    assert bauen({"lebenslauf": daten}, "lebenslauf", auswahl, {}, "de") == {"a": [{"b": "fest"}]}


def test_anzeige_nennt_jedes_element_mit_verweis():
    daten = {"a": [{"b": ["x", "y"]}, "z"], "c": [], "d": 1}

    assert mit_verweisen(daten, "lebenslauf") == {
        "a": {
            "lebenslauf:a.0": {
                "b": {"lebenslauf:a.0.b.0": "x", "lebenslauf:a.0.b.1": "y"},
            },
            "lebenslauf:a.1": "z",
        },
        "c": [],
        "d": 1,
    }


def test_mehrdeutiger_verweis_wird_abgelehnt(daten):
    eindeutig_pruefen(daten, "lebenslauf", "lebenslauf.yaml")

    with pytest.raises(ValueError, match="lebenslauf:a.b "):
        eindeutig_pruefen(
            {"a": {"b": []}, "a.b": []}, "lebenslauf", "lebenslauf.yaml"
        )
