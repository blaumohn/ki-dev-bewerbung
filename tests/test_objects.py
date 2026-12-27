"""Bestand der Objekte: speichern, lesen und die Bedingungen der Datenbank."""

import re
import sqlite3
from copy import deepcopy

import pytest
from objekt_hilfen import COMMIT, VOLL, ablegen, gespeichert, mit_sqlite3

from bewerbung_ops import objects
from bewerbung_ops.confirmed_entries import SCOPES
from bewerbung_ops.objects import (
    KINDS,
    STATUS_LABELS,
    is_reference,
    read_object,
    read_objects,
    write_objects,
)

GEHEIM = "Streng vertraulicher Absatz"
PFLICHT = {
    "quelle": ["typ", "titel"], "aussage": ["text", "status"],
    "projekt": ["commit", "date"],
}


def _objekt(art, **felder):
    return {**deepcopy(VOLL[art]), **felder}


@pytest.fixture
def daten(tmp_path):
    ablegen(tmp_path, *VOLL.values())
    return tmp_path


def _abgelehnt(daten, objekt):
    """Meldung zum Objekt; der Bestand bleibt, wie er ist."""
    vorher = gespeichert(daten)
    with pytest.raises(ValueError, match=".") as fehler:
        write_objects(daten, [objekt])
    assert gespeichert(daten) == vorher
    assert GEHEIM not in str(fehler.value)
    return str(fehler.value)


# Speichern und lesen
@pytest.mark.parametrize("art", KINDS)
def test_alle_merkmale_kommen_in_ihrer_reihenfolge_zurueck(daten, art):
    objekt = VOLL[art]

    gelesen = read_object(daten, f"{art}:{objekt['id']}")

    assert gelesen == objekt
    assert list(gelesen) == list(objekt)


@pytest.mark.parametrize("art", KINDS)
def test_pflichtmerkmale_genuegen_und_jedes_ist_noetig(daten, art):
    knapp = {"art": art, "id": "knapp", **{n: VOLL[art][n] for n in PFLICHT[art]}}
    write_objects(daten, [knapp])
    leer = {"passages": [], "parts": [], "packages": []} if art == "projekt" else {}
    assert read_object(daten, f"{art}:knapp") == {**knapp, **leer}

    for name in PFLICHT[art]:
        ohne = {n: w for n, w in _objekt(art, id="neu").items() if n != name}
        assert _abgelehnt(daten, ohne) == f"{art}:neu: {name}: fehlt"


def test_leere_listen_einer_aussage_fehlen(daten):
    write_objects(daten, [_objekt("aussage", quellen=[], frueher=[])])

    assert not {"quellen", "frueher"} & set(read_object(daten, "aussage:deploy"))


def test_neuer_inhalt_ersetzt_auch_kuerzere_listen(daten):
    neu = _objekt("projekt", passages=[], packages=["a.txt"], date="2026-12-09")

    write_objects(daten, [neu])

    assert read_object(daten, "projekt:kiesel") == neu


def test_gleiche_objekte_aendern_die_datei_nicht(daten):
    datei = daten / "bewerbung.sqlite"
    vorher = datei.read_bytes(), datei.stat().st_mtime_ns

    ablegen(daten, *deepcopy(list(VOLL.values())))

    assert (datei.read_bytes(), datei.stat().st_mtime_ns) == vorher


def test_unbekannte_kennung(daten):
    with pytest.raises(ValueError, match="^aussage:weg gibt es nicht$"):
        read_object(daten, "aussage:weg")


def test_reihenfolge_wie_dateinamen(daten):
    kennungen = ["kiesel-2", "Übung", "a_1", "a", "a-b", "0001"]
    ablegen(daten, *(_objekt("projekt", id=k) for k in kennungen))

    (projekte,) = read_objects(daten, "projekt")

    assert [f"{k}.yaml" for k in projekte] == sorted(f"{k}.yaml" for k in projekte)


# Verstöße
@pytest.mark.parametrize(("art", "felder", "meldung"), [
    ("quelle", {"typ": GEHEIM}, "typ: unzulässiger Wert"),
    ("quelle", {"titel": ""}, "titel: unzulässiger Wert"),
    ("quelle", {"gefunden": "gestern"}, "gefunden: unzulässiger Wert"),
    ("quelle", {"datum": "2026-1-1"}, "datum: unzulässiger Wert"),
    ("quelle", {"commit": GEHEIM}, "commit: unzulässiger Wert"),
    ("quelle", {"zitat": ""}, "zitat: unzulässiger Wert"),
    ("quelle", {"projekt": "projekt:weg"}, "projekt: Verweis ins Leere"),
    ("quelle", {"projekt": f"quelle:{GEHEIM}"}, "projekt: Verweis projekt:ID erwartet"),
    ("quelle", {"rolle": GEHEIM}, "rolle: unbekanntes Merkmal"),
    ("aussage", {"status": GEHEIM}, "status: unzulässiger Wert"),
    ("aussage", {"typ": GEHEIM}, "typ: unzulässiger Wert"),
    ("aussage", {"umfang": GEHEIM}, "umfang: unzulässiger Wert"),
    ("aussage", {"datum": "2026-11-03\n"}, "datum: unzulässiger Wert"),
    ("aussage", {"commit": "A" * 40}, "commit: unzulässiger Wert"),
    ("aussage", {"projekt": "projekt:weg"}, "projekt: Verweis ins Leere"),
    ("aussage", {"quellen": ["quelle:lob", "quelle:weg"]},
     "quellen.1: Verweis ins Leere"),
    ("aussage", {"quellen": ["projekt:weg"]}, "quellen.0: Verweis ins Leere"),
    ("aussage", {"quellen": [f"aussage:{GEHEIM}"]},
     "quellen.0: Verweis quelle:ID oder projekt:ID erwartet"),
    ("aussage", {"quellen": [None]}, "quellen.0: unzulässiger Wert"),
    ("aussage", {"frueher": ["Baut alles.", ""]}, "frueher.1: unzulässiger Wert"),
    ("aussage", {"frueher": [None]}, "frueher.0: fehlt"),
    ("aussage", {"frueher": GEHEIM}, "frueher: Liste erwartet"),
    ("aussage", {"urteil": {"grund": GEHEIM}}, "urteil: unzulässiger Wert"),
    ("aussage", {"urteil": {"grund": "", "datum": "2026-12-01"}},
     "urteil.grund: unzulässiger Wert"),
    ("aussage", {"urteil": {"grund": GEHEIM, "datum": "heute"}},
     "urteil.datum: unzulässiger Wert"),
    ("projekt", {"commit": "a" * 39}, "commit: unzulässiger Wert"),
    ("projekt", {"date": GEHEIM}, "date: unzulässiger Wert"),
    ("projekt", {"packages": ["a", ""]}, "packages.1: unzulässiger Wert"),
    ("projekt", {"passages": [{"source": "README.md", "section": None, "text": "a"}]},
     "passages.0.source: unzulässiger Wert"),
    ("projekt", {"passages": [{"source": "a:1", "section": "", "text": "a"}]},
     "passages.0.section: unzulässiger Wert"),
    ("projekt", {"passages": [{"source": "a:1", "section": None}]},
     "passages.0.text: fehlt"),
    ("projekt", {"parts": [{"path": "a", "language": "Go", "files": 0, "source": "b"}]},
     "parts.0.files: unzulässiger Wert"),
    ("projekt", {"parts": [{"path": "a", "language": "Go", "files": "x", "source": "b"}]},
     "parts.0.files: unzulässiger Wert"),
])
def test_verstoss_nennt_art_kennung_und_merkmal(daten, art, felder, meldung):
    objekt = _objekt(art, **felder)

    assert _abgelehnt(daten, objekt) == f"{art}:{objekt['id']}: {meldung}"


@pytest.mark.parametrize("art", KINDS)
@pytest.mark.parametrize("kennung", ["", "a b", "a.b", "../a", "a:b", "a]", "a\n", "~"])
def test_unzulaessige_kennung(daten, art, kennung):
    assert _abgelehnt(daten, _objekt(art, id=kennung)) == (
        f"{art}:{kennung}: id: unzulässiger Wert"
    )


def test_kennung_mit_umlaut_strich_und_ziffern(daten):
    write_objects(daten, [_objekt("aussage", id="Größe-2_a")])

    assert read_object(daten, "aussage:Größe-2_a")["text"] == "Baut Deploys."


def test_ein_verstoss_verwirft_alle_objekte_des_aufrufs(daten):
    vorher = gespeichert(daten)

    with pytest.raises(ValueError, match="^aussage:b: status: "):
        write_objects(daten, [
            _objekt("aussage", id="a"), _objekt("aussage", id="b", status="x"),
        ])

    assert gespeichert(daten) == vorher


def test_erstes_objekt_legt_die_datenbank_an_ein_ungueltiges_nicht(tmp_path):
    assert read_objects(tmp_path, *KINDS) == ({}, {}, {})
    write_objects(tmp_path, [])
    with pytest.raises(ValueError, match="^projekt:kiesel: commit: "):
        write_objects(tmp_path, [_objekt("projekt", commit="x")])
    assert not list(tmp_path.iterdir())

    write_objects(tmp_path, [VOLL["projekt"]])

    assert [p.name for p in tmp_path.iterdir()] == ["bewerbung.sqlite"]


# Ohne das Paket
@pytest.mark.parametrize(("tabelle", "spalte", "wert"), [
    ("aussage", "status", "vielleicht"), ("aussage", "status", None),
    ("aussage", "typ", "x"), ("quelle", "typ", "x"), ("aussage", "umfang", "x"),
    ("aussage", "datum", "gestern"), ("quelle", "gefunden", "2026-13"),
    ("projekt", "date", "x"), ("projekt", "commit", "x"),
    ("aussage", "commit", "g" * 40), ("quelle", "commit", COMMIT + "a"),
    ("quelle", "id", "a b"), ("aussage", "id", None),
    ("aussage", "urteil_grund", None), ("aussage_quellen", "quelle", None),
])
def test_bedingungen_greifen_auch_mit_sqlite3(daten, tabelle, spalte, wert):
    with pytest.raises(sqlite3.IntegrityError, match="constraint failed"):
        mit_sqlite3(daten, f'UPDATE {tabelle} SET "{spalte}" = ?', wert)


def test_verweis_ins_leere_scheitert_mit_sqlite3_und_pragma(daten):
    with pytest.raises(sqlite3.IntegrityError, match="FOREIGN KEY"):
        mit_sqlite3(daten, "UPDATE quelle SET projekt = 'weg'", pruefe=True)


def _erlaubt(daten, spalte):
    ((sql,),) = mit_sqlite3(
        daten, "SELECT sql FROM sqlite_schema WHERE name = 'aussage'",
    )
    return re.findall(r"'(\w+)'", re.search(rf"{spalte} IN \((.*?)\)", sql)[1])


def test_woerter_in_python_sind_die_der_tabelle(daten):
    assert _erlaubt(daten, "status") == list(STATUS_LABELS)
    assert _erlaubt(daten, "umfang") == list(SCOPES)


@pytest.mark.parametrize("art", KINDS)
def test_das_paket_schreibt_jede_spalte(daten, art):
    """Eine Spalte, die es nicht kennt, ginge beim Lesen verloren."""
    tabellen = [name for (name,) in mit_sqlite3(
        daten, "SELECT name FROM sqlite_schema WHERE type = 'table' "
        "AND (name = ? OR name LIKE ? || '!_%' ESCAPE '!')", art, art,
    )]
    leer = [
        f"{tabelle}.{spalte[1]}" for tabelle in tabellen
        for spalte in mit_sqlite3(daten, f"PRAGMA table_info({tabelle})")
        if mit_sqlite3(
            daten, f'SELECT count("{spalte[1]}") FROM {tabelle}',
        ) == [(0,)]
    ]

    assert tabellen
    # VOLL hat jedes Merkmal; darum steht in jeder Spalte ein Wert.
    assert leer == []


@pytest.mark.parametrize(("text", "gueltig"), [
    ("projekt:kiesel", True), ("aussage:0001", True), ("firma:kiesel", False),
    ("stelle:kiesel", False), ("projekt:", False), ("projekt:a b", False),
    ("kiesel", False),
])
def test_form_eines_verweises(text, gueltig):
    assert is_reference(text) is gueltig


def test_heute_passt_zur_form_eines_tags(daten):
    write_objects(daten, [_objekt("quelle", gefunden=objects.today())])
