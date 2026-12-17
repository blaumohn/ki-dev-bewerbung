"""Lauf mit mehreren Fassungen: Mischen und Eingabeprüfung."""

import json
import shutil

import pytest
import yaml
from ablauf_beispiele import MEHRERE, _gemischt
from ablauf_hilfen import (
    BEISPIELE,
    PRUEFER_TEXT,
    _fassung,
)

FASSUNGEN = {
    p.stem: yaml.safe_load(p.read_text("utf-8"))
    for p in sorted((MEHRERE / "lebenslauf").glob("*.yaml"))
}


def test_lauf_mit_mehreren_fassungen_mischt_beide_dateien(mehrere):
    fall = mehrere

    status = fall.starte(_gemischt())

    assert (status["status"], status["state"]) == (
        "awaiting_input", "freigabe",
    )
    web, test = FASSUNGEN["web"], FASSUNGEN["test"]
    station = web["berufserfahrung"][0]
    (stelle,) = station["stellen"]
    punkte = [
        test["berufserfahrung"][0]["stellen"][0]["punkte"][0],
        stelle["punkte"][0],
    ]
    assert _fassung(fall) == {
        **web,
        "motivation": "Freier Text.",
        "berufserfahrung": [
            {**station, "stellen": [{**stelle, "punkte": punkte}]},
            test["berufserfahrung"][1],
        ],
    }
    assert list(_fassung(fall)) == list(web)


def test_uebergabe_nennt_jede_fassung_und_jeden_bogen_als_liste(mehrere):
    fall = mehrere

    fall.starte(_gemischt())

    (uebergabe,) = fall.uebergaben()
    liste = uebergabe.partition("## Lebenslauf-Fassungen")[2]
    fassungen = liste.partition("## Anschreiben-Bögen")[0]
    zeilen = [z for z in fassungen.splitlines() if z]
    zeichen = {
        name: len((MEHRERE / "lebenslauf" / f"{name}.yaml").read_text("utf-8"))
        for name in ("test", "web")
    }
    assert zeilen == [
        f"- lebenslauf/{name}.yaml (Vorsatz: {name}, "
        f"{zeichen[name]} Zeichen)"
        for name in ("test", "web")
    ]
    boegen = liste.partition("## Anschreiben-Bögen")[2]
    assert [z.split(" (")[0] for z in boegen.splitlines() if z] == [
        "- anschreiben/de/web.md", "- anschreiben/en/web.md",
    ]


def _link(fall):
    ziel = fall.ordner / "lebenslauf" / "web.yaml"
    (fall.ordner / "lebenslauf" / "alt.yaml").symlink_to(ziel)


@pytest.mark.parametrize(
    ("aendern", "name"),
    [
        (lambda f: shutil.copyfile(
            BEISPIELE / "fall" / "lebenslauf.yaml",
            f.ordner / "lebenslauf.yaml",
        ), "lebenslauf.yaml"),
        (lambda f: [p.unlink() for p in (f.ordner / "lebenslauf").iterdir()],
         "lebenslauf/"),
        (lambda f: (f.ordner / "lebenslauf" / "web.yaml").rename(
            f.ordner / "lebenslauf" / "web.v2.yaml"
        ), "web.v2.yaml"),
        (_link, "alt.yaml"),
        (lambda f: (f.ordner / "lebenslauf" / "test.yaml").write_text(
            "a: [offen", "utf-8"
        ), "lebenslauf/test.yaml"),
        (lambda f: (f.ordner / "lebenslauf" / "test.yaml").write_text(
            "a: .nan", "utf-8"
        ), "lebenslauf/test.yaml"),
        (lambda f: (f.ordner / "lebenslauf" / "test.yaml").write_text(
            "{a: {b: [x]}, a.b: [y]}", "utf-8"
        ), "lebenslauf/test.yaml"),
    ],
    ids=["datei-und-ordner", "leer", "name", "link", "yaml", "json",
         "mehrdeutig"],
)
def test_falscher_ordner_haelt_vor_dem_ersten_aufruf(mehrere, aendern, name):
    fall = mehrere
    aendern(fall)

    status = fall.starte(_gemischt())

    assert (status["status"], status["state"]) == ("stopped", "einlesen")
    assert name in json.dumps(status, ensure_ascii=False)
    assert fall.uebergaben() == []


@pytest.mark.parametrize(
    ("aenderung", "verweis"),
    [
        ({"basis": "alt"}, "alt"),
        ({"auswahl": {"web:berufserfahrung.0.stellen.0.punkte": [
            "test:berufserfahrung.1.stellen.0.punkte.0"]}},
         "test:berufserfahrung.1.stellen.0.punkte.0"),
        ({"auswahl": {"web:kenntnisse": ["web:kenntnisse.0",
                                         "test:kenntnisse.0"]}},
         "test:kenntnisse.0"),
    ],
    ids=["grundlage", "andere-station", "doppelt"],
)
def test_befund_zur_mischung_geht_zur_auswahl(mehrere, aenderung, verweis):
    fall = mehrere
    schlecht = _gemischt()
    schlecht["lebenslauf"] = {**schlecht["lebenslauf"], **aenderung}

    status = fall.starte(schlecht, schlecht)

    assert status["state"] == "auswahl"
    assert not fall.ausgabe.exists()
    assert fall.uebergaben(PRUEFER_TEXT) == []
    erste, zweite, *_ = fall.uebergaben()
    befunde = zweite.removeprefix(erste.rstrip())
    assert f" {verweis} " in befunde
