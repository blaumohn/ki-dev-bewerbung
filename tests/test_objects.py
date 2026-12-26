"""Objekte im Datenordner: Schema und Ort je Art, lesen, schreiben, Verweise."""

import re

import pytest
import yaml

from bewerbung_ops.objects import (
    KINDS,
    is_reference,
    object_files,
    read_object,
    references,
    write_object,
)

GEHEIM = "Streng vertraulicher Absatz"
COMMIT = "a" * 40
# Je Art ein Objekt mit allen Feldern (erfunden).
VOLL = {
    "bewerbung": {
        "titel": "Entwicklung bei Kiesel", "angelegt": "2026-12-01",
        "stelle": "stelle:kiesel-dev", "firma": "Kiesel GmbH",
        "sprache": "de", "vorher": "bewerbung:0001",
    },
    "stelle": {
        "text": "Wir suchen Python.", "firma": "Kiesel GmbH",
        "titel": "Entwicklung", "url": "https://example.org/stelle",
        "firmenseite": "https://example.org",
    },
    "quelle": {
        "typ": "empfehlung", "titel": "Empfehlung", "projekt": "projekt:kiesel",
        "fundstelle": "brief.md:3", "zitat": "Sehr gut.",
        "datum": "2026-11-03", "commit": COMMIT, "ordner": "kiesel",
        "frage": "Was lief gut?", "gefunden": "2026-12-01",
    },
    "aussage": {
        "text": "Baut Deploys.", "status": "offen", "typ": "tatsache",
        "umfang": "grundentwurf", "datum": "2026-11-03", "commit": COMMIT,
        "projekt": "projekt:kiesel",
        "quellen": ["quelle:empfehlung", "projekt:kiesel"],
        "frueher": ["Baut alles."],
        "urteil": {"grund": "Stimmt so.", "datum": "2026-12-01"},
    },
    "projekt": {
        "commit": COMMIT, "date": "2026-11-03",
        "passages": [{"source": "README.md:3", "section": None, "text": "Kiesel."}],
        "parts": [{"path": "build", "language": "Python", "files": 1,
                   "source": "build/deploy.py"}],
        "packages": ["build/requirements.txt"],
    },
}
PFLICHT = {
    "bewerbung": ["titel", "angelegt", "stelle"],
    "stelle": ["text"],
    "quelle": ["typ", "titel"],
    "aussage": ["text", "status"],
    "projekt": ["commit", "date", "passages", "parts", "packages"],
}
ORTE = {
    "bewerbung": "bewerbungen/x-1/akte.yaml", "stelle": "stellen/x-1.yaml",
    "quelle": "quellen/x-1.yaml", "aussage": "aussagen/x-1.yaml",
    "projekt": "projekte/x-1.yaml",
}


def _objekt(art, /, **felder):
    return {"art": art, "id": "x-1", **VOLL[art], **felder}


def _lesen(tmp_path, art, inhalt):
    """Den Inhalt an den Ort von ``x-1`` legen und lesen."""
    pfad = tmp_path / ORTE[art]
    pfad.parent.mkdir(parents=True, exist_ok=True)
    text = inhalt if isinstance(inhalt, str) else yaml.safe_dump(inhalt)
    pfad.write_text(text, "utf-8")
    return read_object(art, "x-1", pfad, ORTE[art])


@pytest.mark.parametrize("art", KINDS)
def test_schreiben_und_lesen_am_ort_der_art(tmp_path, art):
    objekt = _objekt(art)

    pfad = write_object(tmp_path, objekt)

    assert pfad == tmp_path / ORTE[art]
    ordner = tmp_path / KINDS[art].folder
    assert object_files(art, ordner, "x") == [("x-1", pfad)]
    assert read_object(art, "x-1", pfad, "x") == objekt


@pytest.mark.parametrize("art", KINDS)
def test_nur_pflichtfelder_genuegen_und_jedes_ist_noetig(tmp_path, art):
    knapp = {"art": art, "id": "x-1", **{n: VOLL[art][n] for n in PFLICHT[art]}}
    assert _lesen(tmp_path, art, knapp) == knapp

    for name in knapp:
        ohne = {n: w for n, w in knapp.items() if n != name}
        with pytest.raises(ValueError, match=rf"{ORTE[art]}: {name}: fehlt$"):
            _lesen(tmp_path, art, ohne)


@pytest.mark.parametrize("art", KINDS)
@pytest.mark.parametrize(("felder", "meldung"), [
    ({"rolle": GEHEIM}, "rolle: unbekanntes Feld"),
    ({"art": GEHEIM}, "art: {art} erwartet"),
    ({"id": "a b"}, "id: Name aus Buchstaben"),
    ({"id": "anders"}, "id: nicht der "),
])
def test_verstoss_gegen_die_gemeinsame_form(tmp_path, art, felder, meldung):
    erwartet = re.escape(f"{ORTE[art]}: {meldung.format(art=art)}")
    with pytest.raises(ValueError, match=f"^{erwartet}") as fehler:
        _lesen(tmp_path, art, _objekt(art, **felder))

    assert GEHEIM not in str(fehler.value)


@pytest.mark.parametrize(("art", "felder", "meldung"), [
    ("bewerbung", {"stelle": "projekt:kiesel"}, "stelle: Verweis stelle:ID"),
    ("bewerbung", {"vorher": "0001"}, "vorher: Verweis bewerbung:ID"),
    ("bewerbung", {"angelegt": "gestern"}, "angelegt: Tag als Text JJJJ-MM-TT"),
    ("bewerbung", {"sprache": "deutsch"}, "sprache: Sprache"),
    ("stelle", {"firma": ""}, "firma: nicht leerer Text"),
    ("stelle", {"url": None}, "url: nicht leerer Text"),
    ("quelle", {"typ": GEHEIM},
     "typ: einer von projekt, empfehlung, aeusserung, dokument"),
    ("quelle", {"gefunden": "gestern"}, "gefunden: Tag als Text JJJJ-MM-TT"),
    ("quelle", {"ordner": ""}, "ordner: nicht leerer Text"),
    ("quelle", {"frage": None}, "frage: nicht leerer Text"),
    ("aussage", {"frueher": ["Baut alles.", ""]}, "frueher.1: nicht leerer Text"),
    ("aussage", {"frueher": "Baut alles."}, "frueher: Liste erwartet"),
    ("aussage", {"urteil": {"datum": "2026-12-01"}}, "urteil.grund: fehlt"),
    ("aussage", {"urteil": {"grund": "Passt."}}, "urteil.datum: fehlt"),
    ("aussage", {"urteil": {"grund": "", "datum": "2026-12-01"}},
     "urteil.grund: nicht leerer Text"),
    ("quelle", {"commit": GEHEIM}, "commit: 40 Hexzeichen"),
    ("aussage", {"status": GEHEIM}, "status: einer von offen, bestaetigt, abgelehnt"),
    ("aussage", {"typ": GEHEIM}, "typ: einer von rolle, tatsache, zahl"),
    ("aussage", {"umfang": GEHEIM}, "umfang: einer von grundentwurf"),
    ("aussage", {"quellen": ["quelle:a", f"stelle:{GEHEIM}"]},
     "quellen.1: Verweis quelle:ID oder projekt:ID"),
    ("projekt", {"parts": [{"path": "a", "language": "Go", "files": 0}]},
     "parts.0.source: fehlt"),
])
def test_verstoss_gegen_ein_feld_der_art(tmp_path, art, felder, meldung):
    with pytest.raises(ValueError, match=re.escape(f": {meldung}")) as fehler:
        _lesen(tmp_path, art, _objekt(art, **felder))

    assert GEHEIM not in str(fehler.value)


def test_quelle_aus_einem_ordner_ohne_git(tmp_path):
    quelle = _objekt("quelle", typ="dokument")

    assert _lesen(tmp_path, "quelle", quelle) == quelle


@pytest.mark.parametrize(("inhalt", "meldung"), [
    ("", "stellen/x-1.yaml: Objekt erwartet"),
    (f"a: [{GEHEIM}", "stellen/x-1.yaml ist kein gültiges YAML"),
    ("angelegt: 2026-13-45", "stellen/x-1.yaml ist kein gültiges YAML"),
    ("{art: stelle, id: x-1, text: a, 1: b, c: d}",
     "stellen/x-1.yaml: 1: unbekanntes Feld; c: unbekanntes Feld"),
])
def test_unerwartetes_yaml_nennt_die_datei(tmp_path, inhalt, meldung):
    with pytest.raises(ValueError, match=f"^{re.escape(meldung)}$"):
        _lesen(tmp_path, "stelle", inhalt)


def test_ungueltiges_objekt_wird_nicht_geschrieben(tmp_path):
    with pytest.raises(ValueError, match="^text: nicht leerer Text erwartet$"):
        write_object(tmp_path, _objekt("stelle", text=""))

    assert not list(tmp_path.iterdir())


def test_nur_dateien_der_art_zaehlen(tmp_path):
    for name in ("stellen/a.md", "stellen/b.csv", "bewerbungen/0001/ausgabe/l.yaml",
                 "bewerbungen/liste.csv"):
        (tmp_path / name).parent.mkdir(parents=True, exist_ok=True)
        (tmp_path / name).write_text("a: 1\n", "utf-8")

    assert object_files("stelle", tmp_path / "stellen", "stellen") == []
    assert object_files("bewerbung", tmp_path / "bewerbungen", "bewerbungen") == []
    assert object_files("quelle", tmp_path / "quellen", "quellen") == []
    with pytest.raises(ValueError, match="^quellen ist kein Ordner$"):
        object_files("quelle", tmp_path / "stellen/a.md", "quellen")


def test_verweise_kommen_mit_feldpfad_aus_dem_schema():
    assert {art: references(art, _objekt(art)) for art in KINDS} == {
        "bewerbung": [("stelle", "stelle:kiesel-dev"), ("vorher", "bewerbung:0001")],
        "stelle": [],
        "quelle": [("projekt", "projekt:kiesel")],
        "aussage": [
            ("projekt", "projekt:kiesel"), ("quellen.0", "quelle:empfehlung"),
            ("quellen.1", "projekt:kiesel"),
        ],
        "projekt": [],
    }


@pytest.mark.parametrize(("text", "gueltig"), [
    ("projekt:kiesel", True), ("bewerbung:0001", True), ("firma:kiesel", False),
    ("projekt:", False), ("projekt:a b", False), ("kiesel", False),
])
def test_form_eines_verweises(text, gueltig):
    assert is_reference(text) is gueltig
