"""Projektdateien im Lauf: Vertrag, Einlesen und Übergabe an den Auswähler."""

import json
import re

import pytest
from ablauf_hilfen import ROLLENTEXT, _antwort
from projekt_hilfen import (
    ANDERE_FUNDSTELLE,
    ANDERER_TEXT,
    BAU,
    FUNDSTELLE,
    NUTZUNG,
    projekt,
    verweis,
)
from projekt_hilfen import projekt_schreiben as _eingabe

from bewerbung_ops.entry_files import write_entries
from bewerbung_ops.project_files import (
    evidence_problem,
    locate,
    project_list,
    read_project_dir,
)

GEHEIM = "Streng vertraulicher Absatz"
PROJEKT = {
    "art": "projekt", "id": "kiesel", "commit": "a" * 40, "date": "2026-11-03",
    "passages": [{"source": "README.md:3", "section": None, "text": GEHEIM}],
    "parts": [{"path": "build", "language": "Python", "files": 1,
               "source": "build/deploy.py"}],
    "packages": ["build/requirements.txt"],
}


def test_auswaehler_bekommt_pfad_name_und_zeichenzahl(fall):
    datei = _eingabe(fall.ordner, PROJEKT)

    fall.starte(_antwort())

    erste = fall.uebergaben(ROLLENTEXT)[0]
    _, abschnitt, rest = erste.partition("## Projektdateien\n\n")
    assert abschnitt
    zeichen = len(datei.read_text("utf-8"))
    assert rest.splitlines()[0] == (
        f"- eingabe/projekte/kiesel.yaml (Name: kiesel, {zeichen} Zeichen)"
    )
    assert GEHEIM not in erste


def test_ohne_projektdateien_kein_abschnitt(fall):
    fall.starte(_antwort())

    assert "## Projektdateien" not in fall.uebergaben(ROLLENTEXT)[0]


def test_ungueltige_projektdatei_haelt_vor_der_ersten_ki(fall):
    _eingabe(fall.ordner, {**PROJEKT, "commit": GEHEIM})

    status = fall.starte(_antwort())

    meldung = json.dumps(status, ensure_ascii=False)
    assert status["usage"]["calls"] == 0
    assert (
        "eingabe/projekte/kiesel.yaml: project.commit: 40 Hexzeichen erwartet"
        in meldung
    )
    assert GEHEIM not in meldung


@pytest.mark.parametrize(("aendern", "meldung"), [
    ({"rolle": GEHEIM}, "project.rolle: unbekanntes Feld"),
    ({"id": "moos"}, "project.id: nicht der Dateiname"),
    ({"art": "stelle"}, "project.art: projekt erwartet"),
    ({"name": "kiesel"}, "project.name: unbekanntes Feld"),
    ({"date": "gestern"}, "project.date: Tag als Text"),
    ({"passages": [{"source": "README.md", "section": "", "text": GEHEIM}]},
     ("project.passages.0.section: nicht leerer Text oder null erwartet; "
      "project.passages.0.source: PFAD:ZEILE")),
    ({"parts": [{"path": "a", "language": "Go", "files": 0}]},
     "project.parts.0.source: fehlt"),
])
def test_verstoss_nennt_datei_und_feldpfad_ohne_wert(tmp_path, aendern, meldung):
    datei = _eingabe(tmp_path, {**PROJEKT, **aendern})

    with pytest.raises(ValueError, match=re.escape(meldung)) as fehler:
        read_project_dir(datei.parent, "projekte")

    assert str(fehler.value).startswith("projekte/kiesel.yaml: ")
    assert GEHEIM not in str(fehler.value)


def test_leere_datei_und_kaputtes_yaml_sind_ungueltig(tmp_path):
    datei = _eingabe(tmp_path, "")
    with pytest.raises(ValueError, match="kiesel.yaml: project: Objekt erwartet"):
        read_project_dir(datei.parent, "projekte")
    _eingabe(tmp_path, f"a: [{GEHEIM}")
    with pytest.raises(ValueError, match="kiesel.yaml ist kein gültiges YAML$"):
        read_project_dir(datei.parent, "projekte")


@pytest.mark.parametrize("zeichen", ["\x85", "\u2028", "\u2029"])
def test_zeilentrenner_ueberstehen_schreiben_und_lesen(tmp_path, zeichen):
    stelle = {**PROJEKT["passages"][0], "text": f"{zeichen}a\n{zeichen}b{zeichen}"}
    projekt = {**PROJEKT, "passages": [stelle]}

    write_entries(tmp_path / "kiesel.yaml", projekt)

    assert read_project_dir(tmp_path, "projekte") == {"kiesel": projekt}


def test_liste_ist_nach_namen_sortiert_und_ohne_ordner_leer(tmp_path):
    assert project_list(tmp_path) == []
    assert read_project_dir(tmp_path / "fehlt", "projekte") == {}
    for name in ("moos", "kiesel"):
        _eingabe(tmp_path, {**PROJEKT, "id": name}, f"{name}.yaml")

    assert [(p["path"], p["name"]) for p in project_list(tmp_path)] == [
        ("eingabe/projekte/kiesel.yaml", "kiesel"),
        ("eingabe/projekte/moos.yaml", "moos"),
    ]


def test_locate_nennt_projekt_fundstelle_commit_und_wortlaut():
    assert locate({"moos": projekt("moos")}, verweis("moos")) == {
        "origin": f"Projekt moos, {FUNDSTELLE} (Commit 1a2b3c4)",
        "text": f"{NUTZUNG}\n{BAU}",
    }


@pytest.mark.parametrize("reference", [
    verweis("moos"), verweis(fundstelle="README.md:3"),
    verweis(fundstelle="build/deploy.py"), "projekt:kiesel", "projekt:",
    f"kiesel:{FUNDSTELLE}",
])
def test_locate_findet_nur_den_genauen_verweis(reference):
    assert locate({"kiesel": projekt("kiesel")}, reference) is None


@pytest.mark.parametrize("wert", [
    f"{NUTZUNG}\n{BAU}", BAU, f"Werkstätten.  {BAU}",
], ids=["ganz", "teil", "leerraum"])
def test_zitat_aus_der_stelle_ist_ein_beleg(wert):
    projekte = {"kiesel": projekt("kiesel")}

    assert evidence_problem(projekte, verweis(), wert) is None


@pytest.mark.parametrize(("reference", "wert", "meldung"), [
    (verweis("moos"), BAU, "Projekt ohne Projektdatei"),
    (verweis(fundstelle="README.md:9"), BAU, "keine Fundstelle"),
    (verweis(fundstelle="build/deploy.py"), "Python", "keine Fundstelle"),
    ("projekt:kiesel", BAU, "keine Fundstelle"),
    (verweis(fundstelle=ANDERE_FUNDSTELLE), BAU, "nicht wörtlich"),
    (verweis(), ANDERER_TEXT, "nicht wörtlich"),
    (verweis(), "Build läuft in Python.", "nicht wörtlich"),
    (verweis(), " ", "nicht wörtlich"),
    (verweis(), None, "nicht wörtlich"),
    (verweis(), 3, "nicht wörtlich"),
])
def test_ungueltiger_projektbeleg_nennt_den_verweis(reference, wert, meldung):
    problem = evidence_problem({"kiesel": projekt("kiesel")}, reference, wert)

    assert f"Beleg {reference} " in problem
    assert meldung in problem
