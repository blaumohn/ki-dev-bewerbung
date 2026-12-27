"""Aussagen im Lauf: Dateien, Anzeige, Vorschlag und Läufe von vor der Ablage."""

import json
import shutil
from types import SimpleNamespace

import pytest
from ablauf_beispiele import _aendere
from ablauf_hilfen import OHNE_BEFUND, ROLLENTEXT, SCHREIBER_TEXT, _antwort
from eingabe_hilfen import aussage
from test_confirmation import _message
from test_pre_questions import FRAGEN_TEXT, _halt, _schreiber
from test_resume_changes_flow import TITEL, _add_title, _with_change
from vorab_hilfen import _vorab_antwort

from bewerbung_ops import blocks
from bewerbung_ops.pre_questions import check_suggestions
from bewerbung_ops.run_claims import (
    open_claims_list,
    read_confirmed_claims,
    read_open_claims,
    write_run_claims,
)

OFFEN = "Er plant Schichten in drei Werkstätten."


def _offen(*texte):
    return [aussage(t, status="offen", id=f"o{n}") for n, t in enumerate(texte)]


# Dateien
def test_details_nennen_status_und_nur_die_erste_quelle(tmp_path):
    write_run_claims(tmp_path, [
        aussage("A.", projekt="kiesel", umfang="einzelbeispiel", quellen=[
            {"titel": "Gespräch", "fundstelle": "lauf.jsonl:2", "zitat": "So."},
            {"titel": "Zweite"},
        ]),
        aussage("B.", quellen=[{"titel": "Lob"}]), aussage("C.", quellen=[]),
    ], [])

    texte, details = read_confirmed_claims(tmp_path)

    assert texte == ["A.", "B.", "C."]
    assert details == {
        "A.": {
            "status": "bestaetigt", "projekt": "kiesel",
            "umfang": "einzelbeispiel", "quelle": "Gespräch (lauf.jsonl:2)",
            "zitat": "So.",
        },
        "B.": {"status": "bestaetigt", "quelle": "Lob"},
        "C.": {"status": "bestaetigt"},
    }
    assert open_claims_list(tmp_path) == []


@pytest.mark.parametrize(("belegt", "offen", "feldpfad"), [
    ([aussage(OFFEN, status="offen")], [], "aussagen.0.status: bestaetigt"),
    ([], [aussage(OFFEN)], "aussagen.0.status: offen"),
    ([], [aussage(OFFEN, status="abgelehnt")], "aussagen.0.status: offen"),
    ([aussage(OFFEN, quellen=[{"zitat": "x"}])], [],
     "aussagen.0.quellen.0.titel: fehlt"),
])
def test_ungueltiges_wird_nicht_geschrieben(tmp_path, belegt, offen, feldpfad):
    with pytest.raises(ValueError, match=feldpfad) as fehler:
        write_run_claims(tmp_path, belegt, offen)

    assert OFFEN not in str(fehler.value)
    assert not (tmp_path / "eingabe").exists()


def test_ungueltige_offene_datei_nennt_datei_und_feldpfad(tmp_path):
    write_run_claims(tmp_path, [], [])
    (tmp_path / "eingabe/aussagen/offen.yaml").write_text("- text: x\n", "utf-8")

    with pytest.raises(ValueError, match=r"offen\.yaml: aussagen\.0\.id: fehlt"):
        read_open_claims(tmp_path)


# Offene Aussagen im Ablauf
def test_offene_aussage_ist_vorschlag_mit_herkunft(fall):
    write_run_claims(fall.ordner, [], _offen(OFFEN))

    _halt(fall, _vorab_antwort(fall.ordner, OFFEN, "lebenslauf:kenntnisse"))

    (fragen,), auswahl = fall.uebergaben(FRAGEN_TEXT), fall.uebergaben()[0]
    for uebergabe in (fragen, auswahl):
        assert "## Offene Aussagen: nur Vorschlag" in uebergabe
        assert "- eingabe/aussagen/offen.yaml (Name: offen, " in uebergabe
        assert OFFEN not in uebergabe
    assert f"Fundstelle: offene Aussage\n\n        {OFFEN}" in _message(fall)
    fall.beantworte_vorab()
    assert OFFEN not in _schreiber(fall)


def test_offene_aussage_ist_kein_beleg_der_auswahl(fall):
    write_run_claims(fall.ordner, [], _offen(OFFEN))
    _add_title(fall)
    antwort = _with_change({"beleg": "bestaetigt", "wert": OFFEN}, TITEL, "Neu")

    status = fall.starte(antwort, antwort)

    assert status["state"] == "auswahl"
    assert "steht nicht wörtlich unter den bestätigten Angaben" in (
        fall.uebergaben(ROLLENTEXT)[1]
    )


# Läufe von vor der Ablage
def _auf_alten_stand(fall):
    """Arbeitsordner und Laufdaten, wie der Code vor der Ablage sie schrieb."""
    shutil.rmtree(fall.ordner / "eingabe" / "aussagen")
    datei = fall.laufordner / "record.json"
    record = json.loads(datei.read_text("utf-8"))
    del record["data"]["selection_files"]["claims"]
    for details in record["data"]["confirmed_details"].values():
        del details["status"]
    datei.write_text(json.dumps(record), "utf-8")


def test_vor_der_ablage_angehaltener_lauf_geht_weiter(fall):
    write_run_claims(fall.ordner, [aussage("Alt.")], [])
    fragen = _vorab_antwort(fall.ordner)
    status = fall.starte(
        _antwort(), _antwort("Zweite."), pruefer=(OHNE_BEFUND,) * 2,
        vorab=[fragen],
    )
    assert status["state"] == "pre_question"
    _auf_alten_stand(fall)

    assert fall.beantworte_vorab()["state"] == "freigabe"
    assert _aendere(fall, "Kürzer.")["state"] == "freigabe"

    assert "    Alt.\n      Quelle: Eigene Angabe" in (
        fall.uebergaben(SCHREIBER_TEXT)[0]
    )
    assert "## Offene Aussagen" not in fall.uebergaben()[1]


def test_ohne_ordner_aussagen_gibt_es_keine_offenen_vorschlaege(tmp_path):
    daten = {
        "proposal": {"motivation": {
            "text": "Warum?", "suggestions": [
                {"text": "Ich …", "source": OFFEN},
                {"text": "Ich …", "source": "Alt."},
            ],
        }},
        "confirmed_claims": ["Alt."], "earlier_answers": [],
        "lebenslauf_daten": {}, "projects": {}, "suggestion_rejections": 1,
    }

    ergebnis = check_suggestions(SimpleNamespace(inputs=daten, workdir=tmp_path))

    (frage,) = ergebnis["pre_questions"]
    assert [s["origin"] for s in frage["suggestions"]] == ["bestätigte Angabe"]


def test_bloecke_nehmen_laufdaten_ohne_die_neuen_felder():
    dateien = {"resumes": [], "letters": [], "projects": [], "schema": None}
    turn = SimpleNamespace(state="auswahl", data={
        "selection_files": dateien, "confirmed_claims": ["A."],
        "confirmed_details": {"A.": {"quelle": "notiz-7"}},
    })

    liste = "\n".join(blocks.BLOCKS["selection_files"](turn))
    angaben = "\n".join(blocks.BLOCKS["confirmed_claims"](turn))

    assert "Offene Aussagen" not in liste
    assert angaben.endswith("    A.\n      Quelle: notiz-7")
