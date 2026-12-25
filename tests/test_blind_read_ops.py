"""Leser ohne Vorwissen: Fragenliste, Op und Blöcke direkt, ohne ki-dev-Lauf."""

from types import SimpleNamespace

import pytest
import yaml

from bewerbung_ops import evaluate_blind_read
from bewerbung_ops.blind_blocks import (
    blind_findings,
    blind_notes,
    blind_notice,
)
from bewerbung_ops.blind_read import QUESTIONS_FILE, read_blind_questions

IDS = ["first_paragraph", "stumbles", "invite", "resume_gap"]
BRIEF = "Guten Tag,\n\nich leite seit 2019   mehrere Teams.\nMit freundlichen Grüßen"
FASSUNG = {
    "titel": "Softwareentwicklung",
    "stellen": [{"punkte": ["Webdienste in Python entwickelt"]}],
    "jahr": 2021,
}
STELLE = "Wir suchen Verstärkung für das Planungsteam."


# Eine abgewiesene Antwort leitet nichts und zählt keine Runde.
_OHNE_RUNDE = {
    "blind_objections": [], "brief_befunde": [], "reader_findings": [],
    "runde": 0, "reader_rounds_used": 0, "decided_objections": [],
    "sent_to_correction": [], "earlier_findings": [],
}


def _antworten(**zitate):
    return [
        {"id": i, "text": f"Text {i}.", "quotes": zitate.get(i, [])}
        for i in IDS
    ]


def _lauf(tmp_path, antworten, rejections=0, **eingaben):
    ausgabe = tmp_path / "ausgabe"
    ausgabe.mkdir(exist_ok=True)
    (ausgabe / "anschreiben.md").write_text(BRIEF, "utf-8")
    return evaluate_blind_read(SimpleNamespace(
        workdir=tmp_path,
        inputs={
            "blind_answers": antworten, "stelle": STELLE, "fassung": FASSUNG,
            "blind_rejections": rejections, "objections": [],
            "decided_points": [], "bogen": "anschreiben", "runde": 0,
            "korrekturrunden": 1, "reader_rounds": 1, "reader_rounds_used": 0,
            "sent_to_correction": [], "blind_notes": [],
            "decided_objections": [], "earlier_findings": [],
            "hinweise": [], "earlier_hints": [], "plaetze": {},
            "pre_answers": [], "after_letter_hint": False, **eingaben,
        },
    ))


def _liste(tmp_path, daten):
    datei = tmp_path / "fragen.yaml"
    datei.write_text(yaml.safe_dump(daten, allow_unicode=True), "utf-8")
    return datei


def test_package_list_has_the_four_questions():
    fragen = read_blind_questions(QUESTIONS_FILE)

    assert [f["id"] for f in fragen] == IDS
    assert all(f["question"].endswith("?") for f in fragen)


@pytest.mark.parametrize("daten", [
    [], {"id": "a"}, [{"id": "a"}], [{"id": "a", "question": ""}],
    [{"id": "a", "question": "?", "extra": 1}],
    [{"id": "a", "question": "?"}, {"id": "a", "question": "?"}],
])
def test_ungueltige_liste_wird_mit_dateiname_und_feldpfad_abgelehnt(
    tmp_path, daten,
):
    with pytest.raises(ValueError, match=r"fragen\.yaml: blind_questions"):
        read_blind_questions(_liste(tmp_path, daten))


def test_fuenf_fragen_werden_mit_dateiname_feldpfad_und_obergrenze_abgewiesen(
    tmp_path,
):
    fragen = [{"id": f"f{n}", "question": f"Wert {n}?"} for n in range(5)]

    with pytest.raises(ValueError) as fehler:
        read_blind_questions(_liste(tmp_path, fragen))

    assert str(fehler.value) == "fragen.yaml: blind_questions: höchstens 4 Fragen"


def test_alle_fragen_genau_einmal_ergeben_done_mit_eindruecken(tmp_path):
    ergebnis = _lauf(tmp_path, _antworten())

    assert ergebnis["event"] == "done"
    assert ergebnis["blind_findings"] == []
    assert ergebnis["blind_rejections"] == 0
    assert [n["id"] for n in ergebnis["blind_notes"]] == IDS
    assert ergebnis["blind_notes"][0]["question"] == (
        read_blind_questions()[0]["question"]
    )
    assert ergebnis["blind_notes"][0]["text"] == "Text first_paragraph."


@pytest.mark.parametrize("zitat", [
    "ich leite seit 2019 mehrere Teams.",
    "mehrere   Teams.\nMit freundlichen",
    "Webdienste in Python entwickelt",
    "2021",
    "Verstärkung für das Planungsteam",
    "titel: Softwareentwicklung",
])
def test_zitat_in_brief_lebenslauf_oder_stelle_gilt_als_gefunden(
    tmp_path, zitat,
):
    ergebnis = _lauf(tmp_path, _antworten(invite=[zitat]))

    assert ergebnis["blind_notes"][2]["quotes"] == [
        {"quote": zitat, "found": True},
    ]


@pytest.mark.parametrize("zitat", [
    "Ich leite seit 2019 mehrere Teams.", "Mehrere Teams seit 2018",
    "Webdienste in Java", "Jahr 2022",
])
def test_zitat_ohne_fundstelle_ist_nicht_gefunden_und_hat_kein_urteil(
    tmp_path, zitat,
):
    ergebnis = _lauf(tmp_path, _antworten(invite=[zitat, "Guten Tag"]))

    assert ergebnis["event"] == "done"
    assert ergebnis["blind_notes"][2]["quotes"] == [
        {"quote": zitat, "found": False},
        {"quote": "Guten Tag", "found": True},
    ]


@pytest.mark.parametrize(("antworten", "meldung"), [
    (_antworten()[:3],
     "Frage resume_gap: 0-mal beantwortet statt genau einmal."),
    ([*_antworten(), _antworten()[1]],
     "Frage stumbles: 2-mal beantwortet statt genau einmal."),
    ([*_antworten(), {"id": "x", "text": "t", "quotes": []}],
     "blind_answers.4.id: unbekannte id"),
])
def test_fehlende_doppelte_oder_unbekannte_antwort_wird_abgewiesen(
    tmp_path, antworten, meldung,
):
    ergebnis = _lauf(tmp_path, antworten)

    assert ergebnis == {
        "event": "rejected", "blind_findings": [meldung], "blind_notes": [],
        "blind_rejections": 1, **_OHNE_RUNDE,
    }


def test_zweite_abgewiesene_antwort_gibt_auf_ohne_eindruecke(tmp_path):
    ergebnis = _lauf(tmp_path, _antworten()[:3], rejections=1)

    assert ergebnis == {
        "event": "gave_up", "blind_notes": [], "blind_rejections": 2,
        "blind_findings": [
            "Frage resume_gap: 0-mal beantwortet statt genau einmal."
        ],
        **_OHNE_RUNDE,
    }


@pytest.mark.parametrize("zitat", [" ", "\n\t ", "   \n"])
def test_zitat_aus_leerraum_ist_nie_gefunden(tmp_path, zitat):
    ergebnis = _lauf(tmp_path, _antworten(invite=[zitat, "Guten Tag"]))

    assert ergebnis["event"] == "done"
    assert ergebnis["blind_notes"][2]["quotes"] == [
        {"quote": zitat, "found": False},
        {"quote": "Guten Tag", "found": True},
    ]


def test_unbekannte_id_nennt_nur_den_feldpfad_nicht_die_id(tmp_path):
    antworten = [*_antworten(), {"id": "GEHEIM-42", "text": "t", "quotes": []}]

    ergebnis = _lauf(tmp_path, antworten)

    assert "GEHEIM-42" not in " ".join(ergebnis["blind_findings"])


def test_fehlt_das_anschreiben_bricht_die_op_ab(tmp_path):
    with pytest.raises(FileNotFoundError):
        evaluate_blind_read(SimpleNamespace(
            workdir=tmp_path,
            inputs={
                "blind_answers": _antworten(), "stelle": STELLE,
                "fassung": FASSUNG, "objections": [], "decided_points": [],
            },
        ))


def _turn(**daten):
    return SimpleNamespace(data=daten)


def test_freigabeblock_zeigt_text_zitat_und_vermerk_eingerueckt():
    notes = [{
        "id": "invite", "question": "Würdest du einladen?",
        "text": "Ja.\n# Keine Überschrift\nWeil gut.",
        "quotes": [
            {"quote": "ein Satz", "found": True},
            {"quote": "zwei\nZeilen", "found": False},
        ],
    }]

    zeilen = blind_notes(_turn(blind_notes=notes))

    assert zeilen[1] == "## Eindruck eines Lesers ohne Vorwissen"
    assert "keine Befunde" in zeilen[3]
    assert "- invite: Würdest du einladen?" in zeilen
    assert "    # Keine Überschrift" in zeilen
    assert "    Zitat: ein Satz" in zeilen
    assert zeilen[-3:] == ["    Zitat: zwei", "    Zeilen", "    (Zitat nicht gefunden)"]
    assert not any(z.startswith("#") for z in zeilen[2:])


@pytest.mark.parametrize("wert", [None, []])
def test_ohne_eindruecke_zeigt_die_freigabe_nichts(wert):
    assert blind_notes(_turn(blind_notes=wert)) == []
    assert blind_notes(_turn()) == []


def test_meldung_zur_abgewiesenen_antwort_steht_nur_mit_befund():
    assert blind_findings(_turn()) == []
    assert blind_findings(_turn(blind_findings=[])) == []
    assert blind_findings(_turn(blind_findings=["x"]))[-1] == "- x"


def test_meldung_der_freigabe_steht_nur_ohne_eindruecke_mit_befund():
    meldung = "Frage invite: 0-mal beantwortet statt genau einmal."
    zeilen = blind_notice(_turn(blind_notes=[], blind_findings=[meldung]))

    assert "## Eindruck eines Lesers ohne Vorwissen: keine Eindrücke" in zeilen
    assert f"- {meldung}" in zeilen
    notes = [{"id": "invite", "question": "?", "text": "t", "quotes": []}]
    assert blind_notice(_turn(blind_notes=notes, blind_findings=[meldung])) == []
    assert blind_notice(_turn(blind_notes=[], blind_findings=[])) == []
    assert blind_notice(_turn()) == []


def test_a_new_answer_archives_the_notes_and_decided_of_the_last_one(tmp_path):
    erste = _lauf(tmp_path, _antworten(stumbles=["Zitat S."]))
    entschieden = [{
        "text": "E.", "quotes": ["Zitat E."], "kind": "doubt",
        "decided": "kontakt_platzhalter",
    }]

    zweite = _lauf(
        tmp_path, _antworten(), blind_notes=erste["blind_notes"],
        decided_objections=entschieden,
    )

    assert [f["kind"] for f in zweite["earlier_findings"]] == [
        "stumbles", "decided",
    ]
    assert zweite["earlier_findings"][0]["quotes"] == ["Zitat S."]


def test_objection_after_correction_rounds_goes_to_the_writer(tmp_path):
    einwand = {"text": "Unklar.", "quote": "", "kind": "doubt", "decided": None}

    ergebnis = _lauf(tmp_path, _antworten(), objections=[einwand], runde=3)

    assert (ergebnis["event"], ergebnis["runde"]) == ("ueberarbeiten", 4)
    assert ergebnis["brief_befunde"] == ["Einwand 1 eines HR-Lesers: Unklar."]
