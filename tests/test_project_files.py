"""Projektdateien im Lauf: Vertrag, Einlesen und Übergabe an den Auswähler."""

import json
import re

import pytest
import yaml
from ablauf_hilfen import ROLLENTEXT, _antwort

from bewerbung_ops.entry_files import write_entries
from bewerbung_ops.project_files import project_list, read_project_dir

GEHEIM = "Streng vertraulicher Absatz"
PROJEKT = {
    "art": "projekt", "id": "kiesel", "commit": "a" * 40, "date": "2026-11-03",
    "passages": [{"source": "README.md:3", "section": None, "text": GEHEIM}],
    "parts": [{"path": "build", "language": "Python", "files": 1,
               "source": "build/deploy.py"}],
    "packages": ["build/requirements.txt"],
}


def _eingabe(ordner, inhalt, name="kiesel.yaml"):
    ziel = ordner / "eingabe" / "projekte"
    ziel.mkdir(parents=True, exist_ok=True)
    text = inhalt if isinstance(inhalt, str) else yaml.safe_dump(inhalt)
    (ziel / name).write_text(text, "utf-8")
    return ziel / name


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
