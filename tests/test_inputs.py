"""Einlesen der Eingabedateien des Laufs: ablauf, sprachen, bewerbung."""

import json
import re
import shutil
import tomllib
from pathlib import Path
from types import SimpleNamespace

import pytest
import yaml
from jsonschema import Draft202012Validator

from bewerbung_ops import inputs
from bewerbung_ops.decided import decided_points
from bewerbung_ops.inputs import lesen, runden_pruefen, sprachen_pruefen
from bewerbung_ops.run_claims import write_run_claims

BEISPIELE = Path(__file__).parent.parent / "beispiele"
CONFIRMED = "/daten/confirmed/0001.yaml"
ANSWERS = "/daten/antworten/0001.yaml"
SPRACHEN = tomllib.loads(
    (BEISPIELE.parent / "bewerbung" / "sprachen.toml").read_text("utf-8")
)["sprachen"]


@pytest.fixture
def ordner(tmp_path):
    """Arbeitsordner mit gültigen Eingabedateien, wie der Startbefehl."""
    ziel = tmp_path / "arbeit"
    shutil.copytree(BEISPIELE / "mehrere", ziel)
    eingabe = ziel / "eingabe"
    eingabe.mkdir(exist_ok=True)
    _schreiben(ziel, "ablauf.json", {
        "korrekturrunden": 2, "reader_rounds": 1, "confirmed_file": CONFIRMED,
        "answers_file": ANSWERS,
    })
    _schreiben(ziel, "sprachen.json", SPRACHEN)
    _schreiben(ziel, "bewerbung.json", {"titel": "Stelle für Größe"})
    write_run_claims(ziel, [], [])
    return ziel


def _schreiben(ordner, name, inhalt):
    text = inhalt if isinstance(inhalt, str) else json.dumps(inhalt, ensure_ascii=False)
    (ordner / "eingabe" / name).write_text(text, "utf-8")


def _lesen(ordner):
    return lesen(SimpleNamespace(workdir=ordner, inputs={}))


def _ablauf(feld):
    """ablauf.json mit gültigem ``confirmed_file`` und dem Feld ``feld``."""
    return (
        f'{{"confirmed_file": "{CONFIRMED}", "answers_file": "{ANSWERS}", '
        f'"reader_rounds": 1, {feld}}}'
    )


def _erwartete_laufdaten():
    """Die Laufdaten des Beispiels, aus den Quelldateien selbst gelesen."""
    quelle = BEISPIELE / "mehrere"
    return {
        "stelle": (quelle / "stelle.md").read_text("utf-8"),
        "vorlage": {
            f"{sprache}/web": (
                quelle / "anschreiben" / sprache / "web.md"
            ).read_text("utf-8")
            for sprache in ("de", "en")
        },
        "bausteine": {
            sprache: {
                p.stem: p.read_text("utf-8") for p in sorted(
                    (quelle / "anschreiben" / sprache / "bausteine")
                    .glob("*.md")
                )
            }
            for sprache in ("de", "en")
        },
        "floskeln": {"de": [], "en": []},
        "leitlinien": {
            rolle: {
                "paket": (
                    BEISPIELE.parent / "templates" / "bewerbung"
                    / f"leitlinien-{rolle}.txt"
                ).read_text("utf-8"),
                "sprachen": {"de": (
                    quelle / "anschreiben" / "de" / f"leitlinien-{rolle}.md"
                ).read_text("utf-8")},
            }
            for rolle in ("schreiber", "auswaehler")
        },
        "lebenslauf_daten": {
            p.stem: yaml.safe_load(p.read_text("utf-8"))
            for p in sorted((quelle / "lebenslauf").glob("*.yaml"))
        },
        "lebenslauf_schema": None,
        "selection_files": {
            "resumes": [
                {"path": f"lebenslauf/{n}.yaml", "name": n,
                 "chars": len(
                     (quelle / "lebenslauf" / f"{n}.yaml").read_text("utf-8")
                 )}
                for n in ("test", "web")
            ],
            "letters": [
                {"path": f"anschreiben/{s}/web.md", "name": f"{s}/web",
                 "chars": len(
                     (quelle / "anschreiben" / s / "web.md").read_text("utf-8")
                 )}
                for s in ("de", "en")
            ],
            "projects": [], "claims": [],
            "schema": None,
        },
        "projects": {},
        "sprachen": SPRACHEN,
        "bewerbung": {"titel": "Stelle für Größe"},
        "korrekturrunden": 2, "reader_rounds": 1,
        "decided_points": decided_points(),
        "confirmed_file": CONFIRMED,
        "confirmed_claims": [], "confirmed_details": {},
        "confirmed": None, "rejected": None, "struck_claims": [],
        "earlier_claims": [],
        "questions_asked": 0,
        "answered_questions": [],
        "letter_check_rounds": 0,
        "letter_notes": [],
        "blind_notes": [],
        "blind_findings": [], "blind_rejections": 0,
        "reader_rounds_used": 0, "reader_findings": [],
        "blind_objections": [], "kept_objections": [],
        "letter_alarms": [], "decided_objections": [],
        "sent_to_correction": [], "earlier_findings": [],
        "protected_findings": [], "after_letter_hint": False,
        "checker_findings": [], "letter_changes": [],
        "answers_file": ANSWERS, "earlier_answers": [], "pre_answers": [],
        "earlier_hints": [], "hint_after_answers": False, "reworded": [],
        "replaced_claims": [],
        "suggestion_findings": [], "suggestion_rejections": 0,
    }


def test_lesen_liefert_die_laufdaten_der_gueltigen_dateien(ordner):
    assert _lesen(ordner) == _erwartete_laufdaten()


def test_negative_korrekturrunden_nennen_datei_und_feld_ohne_wert(ordner):
    _schreiben(ordner, "ablauf.json", _ablauf('"korrekturrunden": -1'))

    with pytest.raises(ValueError, match="ablauf.json") as fehler:
        _lesen(ordner)

    meldung = str(fehler.value)
    assert "korrekturrunden: ganze Zahl ab 0 erwartet" in meldung
    assert "-1" not in meldung


@pytest.mark.parametrize(
    "wert", ["1.0", "1e2", "1.5", "true", '"geheim"', "null", "[]"],
    ids=["ganzer-float", "exponent", "bruch", "wahr", "text", "null", "liste"],
)
def test_ungueltige_korrekturrunden_zeigen_den_wert_nicht(ordner, wert):
    _schreiben(ordner, "ablauf.json", _ablauf(f'"korrekturrunden": {wert}'))

    with pytest.raises(ValueError, match="ablauf.json: korrekturrunden:") \
            as fehler:
        _lesen(ordner)

    assert wert.strip('"') not in str(fehler.value).partition("erwartet")[2]
    assert "geheim" not in str(fehler.value)


@pytest.mark.parametrize(
    ("inhalt", "genannt"),
    [
        ("{}", ("ablauf.json: korrekturrunden: fehlt; reader_rounds: fehlt; "
                "confirmed_file: fehlt; answers_file: fehlt")),
        (_ablauf('"korrekturrunden": 1, "x": 2'),
         "ablauf.json: x: unbekanntes Feld"),
        (_ablauf('"korrekturrunden": 1').replace(f'"{CONFIRMED}"', "5"),
         "ablauf.json: confirmed_file: absoluter Pfad erwartet"),
        (_ablauf('"korrekturrunden": 1').replace(CONFIRMED, "rel/1.yaml"),
         "ablauf.json: confirmed_file: absoluter Pfad erwartet"),
        ("[]", "ablauf.json: Objekt erwartet"),
        ("kein json", "ablauf.json ist kein gültiges JSON"),
    ],
)
def test_ungueltige_ablauf_json_nennt_den_feldpfad(ordner, inhalt, genannt):
    _schreiben(ordner, "ablauf.json", inhalt)

    with pytest.raises(ValueError, match=genannt):
        _lesen(ordner)


def test_fehlende_ablauf_json_haelt_den_lauf(ordner):
    (ordner / "eingabe" / "ablauf.json").unlink()

    with pytest.raises(ValueError, match="eingabe/ablauf.json fehlt"):
        _lesen(ordner)


def test_unbekanntes_feld_in_bewerbung_json_nennt_den_feldnamen(ordner):
    _schreiben(ordner, "bewerbung.json", {"titel": "T", "firma": "Geheim"})

    with pytest.raises(ValueError, match="firma") as fehler:
        _lesen(ordner)

    assert "bewerbung.json" in str(fehler.value)
    assert "Geheim" not in str(fehler.value)


def test_mehrere_fehler_stehen_je_mit_feldpfad_in_einer_meldung():
    with pytest.raises(ValueError) as fehler:
        sprachen_pruefen({"de": {"monate": ["a"], "datum": "{x}", "z": 1}})

    meldung = str(fehler.value)
    assert "sprachen.de.monate: " in meldung
    assert "sprachen.de.datum: " in meldung
    assert "sprachen.de.z: unbekanntes Feld" in meldung


def test_sprachen_pruefen_gilt_auch_fuer_daten_im_speicher():
    sprachen_pruefen(SPRACHEN)
    with pytest.raises(ValueError, match="sprachen: Tabelle erwartet"):
        sprachen_pruefen(["de"])
    with pytest.raises(ValueError, match="sprachen.deu: Sprache heißt"):
        sprachen_pruefen({"deu": SPRACHEN["de"]})


@pytest.mark.parametrize("wert", [0, 1, 7])
def test_runden_pruefen_laesst_ganze_zahlen_ab_null_zu(wert):
    assert runden_pruefen(wert) == wert


@pytest.mark.parametrize("wert", [-1, 1.0, 1.5, True, "1", None])
def test_runden_pruefen_weist_ab_ohne_den_wert_zu_nennen(wert):
    with pytest.raises(ValueError, match="^korrekturrunden: ganze Zahl") \
            as fehler:
        runden_pruefen(wert)

    assert str(fehler.value) == "korrekturrunden: ganze Zahl ab 0 erwartet"


@pytest.mark.parametrize(
    "schema",
    [inputs.ABLAUF_SCHEMA, inputs.SPRACHEN_SCHEMA, inputs.BEWERBUNG_SCHEMA],
    ids=["ablauf", "sprachen", "bewerbung"],
)
def test_die_schemata_sind_gueltig(schema):
    Draft202012Validator.check_schema(schema)


@pytest.mark.parametrize(
    ("inhalt", "genannt"),
    [
        ('{"de": {"monate": [], "datum": "{tag}"}}', "sprachen.de.monate"),
        ("kein json", "eingabe/sprachen.json ist kein gültiges JSON"),
    ],
)
def test_ungueltige_sprachen_json_wird_abgewiesen(ordner, inhalt, genannt):
    _schreiben(ordner, "sprachen.json", inhalt)

    with pytest.raises(ValueError, match=re.escape(genannt)):
        _lesen(ordner)


@pytest.mark.parametrize(
    ("inhalt", "genannt"),
    [
        ("kein json", "eingabe/bewerbung.json ist kein gültiges JSON"),
        ("[]", "eingabe/bewerbung.json: Objekt erwartet"),
        ("{}", "eingabe/bewerbung.json: titel: fehlt"),
        ('{"titel": 1}', "eingabe/bewerbung.json: titel: kein Text"),
        ('{"titel": " "}', "eingabe/bewerbung.json: titel: kein Text"),
        ('{"titel": "a {{b"}', "eingabe/bewerbung.json: titel: doppelte"),
        ('{"titel": "a }}"}', "eingabe/bewerbung.json: titel: doppelte"),
    ],
)
def test_ungueltige_bewerbung_json_wird_abgewiesen(ordner, inhalt, genannt):
    _schreiben(ordner, "bewerbung.json", inhalt)

    with pytest.raises(ValueError, match=re.escape(genannt)):
        _lesen(ordner)
