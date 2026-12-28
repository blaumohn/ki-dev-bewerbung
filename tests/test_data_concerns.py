"""Einwand gegen eine Angabe: Einordnung, Fundstellen und der Halt dazu."""

from types import SimpleNamespace

import pytest
from ablauf_hilfen import WURZEL
from eingabe_hilfen import aussage
from jsonschema import Draft202012Validator
from projekt_hilfen import ANDERE_FUNDSTELLE, ANDERER_TEXT, projekt, verweis
from wording_hilfen import (
    BEDENKEN,
    BEMAENGELT,
    EINORDNUNG_TEXT,
    SUCHFRAGE,
    _entwurf,
    _sort,
    _zustand,
)

from bewerbung_ops.blocks import BLOCKS
from bewerbung_ops.data_concerns import (
    OMIT_PROPOSED,
    SEARCH_NOTES,
    check_concern_sorts,
)
from bewerbung_ops.lang_map import resolved
from bewerbung_ops.run_claims import write_run_claims

ALT = "Webdienste entwickelt"
ORT = "cv:punkte.0"
BESTAETIGT = "Ich betreibe den Dienst allein."
OFFEN = "Ich plane Schichten."
CV = {
    "punkte": [{"de": ALT, "en": "Built web services"}],
    "jahre": 5, "aktiv": False, "leer": "", "nichts": [],
    "tags": ["SQL", {"en": "Testing", "de": "Tests"}],
    "karte": {"fr": "Bonjour", "en": "Hello"},
}


def _vorschlag(source=ORT, origin=None, value=None):
    return {
        "text": "Ich habe Webdienste entwickelt.", "source": source,
        "origin": origin or source, "value": value or CV["punkte"][0],
    }


def _pruefe(workdir, *sorts, rejections=0, suggestion=None, **daten):
    """Frage 1 ohne, Frage 2 mit Einwand gegen ihren zweiten Vorschlag."""
    gewaehlt = suggestion or _vorschlag()
    frage = {"kind": "evidence", "text": "?", "suggestions": [
        _vorschlag("cv:jahre", value=5), gewaehlt,
    ]}
    return check_concern_sorts(SimpleNamespace(workdir=workdir, inputs={
        "concern_sorts": list(sorts), "concern_sort_rejections": rejections,
        "pre_drafts": [
            _entwurf(), _entwurf(concern=BEDENKEN, suggestion=2),
        ],
        "pre_questions": [frage, frage], "lebenslauf_daten": {"cv": CV},
        "confirmed_claims": [BESTAETIGT], "confirmed_details": {},
        "projects": {"kiesel": projekt("kiesel")}, "sprache": "de", **daten,
    }))


def _mit_kandidat(*sources, **weitere):
    return _sort(2, "replace", candidates=[
        {"text": "Neu.", "source": source} for source in sources
    ], **weitere)


def _beleg(workdir, source, **daten):
    (vorschlag,) = _pruefe(
        workdir, _mit_kandidat(source), **daten,
    )["data_proposals"]
    (kandidat,) = vorschlag["candidates"]
    return kandidat["evidence"]


def test_proposal_has_every_field_of_the_seam(tmp_path):
    ergebnis = _pruefe(tmp_path, _mit_kandidat(
        "cv:jahre", rest="  Ich entwickle. ", missing="Zugang zum Zeugnis",
    ))

    assert ergebnis == {
        "event": "propose", "concern_sort_findings": [],
        "concern_sort_rejections": 0,
        "data_proposals": [{
            "number": 2, "kind": "replace", "fault": BEMAENGELT,
            "missing": "Zugang zum Zeugnis", "place": ORT, "before": ALT,
            "candidates": [{
                "text": "Neu.",
                "evidence": {"quelle": "cv:jahre", "zitat": "5"},
            }],
            "rest": "Ich entwickle.", "search_question": SUCHFRAGE,
            "search_note": None,
        }],
    }


@pytest.mark.parametrize(("source", "zitat"), [
    ("cv:jahre", "5"), ("cv:aktiv", "false"), ("cv:tags", '["SQL", "Tests"]'),
    ("cv:tags.1", "Tests"), ("cv:karte", "Bonjour"),
])
def test_quote_is_always_text(tmp_path, source, zitat):
    assert _beleg(tmp_path, source) == {"quelle": source, "zitat": zitat}


def test_language_card_falls_back_to_default_then_first():
    assert resolved({"a1": {"default": "x", "en": "y"}}, "de") == {"a1": "x"}
    assert resolved([{"fr": "x", "en": "y"}, 3, None], "de") == ["x", 3, None]


def test_evidence_of_a_claim_keeps_its_source(tmp_path):
    write_run_claims(tmp_path, [], [aussage(OFFEN, "offen", quellen=[
        {"titel": "Gespräch", "fundstelle": "mai.md:1", "zitat": "Erst planen."},
    ], projekt="Kiesel", umfang="einzelbeispiel")])

    # Eine gleichlautende frühere Antwort verdeckt die offene Aussage nicht.
    assert _beleg(tmp_path, OFFEN, earlier_answers=[
        {"answer": OFFEN, "title": None},
    ]) == {
        "projekt": "Kiesel", "umfang": "einzelbeispiel",
        "quelle": "Gespräch (mai.md:1)", "zitat": "Erst planen.",
    }
    assert _beleg(tmp_path, BESTAETIGT) == {
        "quelle": "bestätigte Angabe", "zitat": BESTAETIGT,
    }
    # Ohne bekanntes Zitat gilt der Text der Aussage nicht als Zitat.
    assert _beleg(tmp_path, BESTAETIGT, confirmed_details={
        BESTAETIGT: {"status": "bestaetigt", "quelle": "Zeugnis"},
    }) == {"quelle": "Zeugnis"}


def test_evidence_of_a_project_names_the_commit(tmp_path):
    beleg = _beleg(tmp_path, verweis(fundstelle=ANDERE_FUNDSTELLE))

    assert beleg["zitat"] == ANDERER_TEXT
    assert beleg["quelle"].startswith(f"Projekt kiesel, {ANDERE_FUNDSTELLE} (")


@pytest.mark.parametrize("source", [
    "cv:fehlt", "cv:leer", "cv:nichts", "cv:", ORT, "Erfunden.",
])
def test_candidate_without_valid_place_is_returned_once_then_dropped(
    tmp_path, source,
):
    sort = _mit_kandidat("cv:jahre", source)

    erste = _pruefe(tmp_path, sort)
    zweite = _pruefe(tmp_path, sort, rejections=1)

    assert (erste["event"], erste["data_proposals"]) == ("rejected", [])
    (befund,) = erste["concern_sort_findings"]
    assert befund.startswith(f"Frage 2, Kandidat 2: Die source „{source}“ ")
    assert erste["concern_sort_rejections"] == 1
    assert zweite["event"] == "propose"
    (vorschlag,) = zweite["data_proposals"]
    assert [k["evidence"]["quelle"] for k in vorschlag["candidates"]] == [
        "cv:jahre",
    ]


def test_criticized_wording_is_no_candidate_and_names_its_origin(tmp_path):
    ergebnis = _pruefe(
        tmp_path, _mit_kandidat(f" {BESTAETIGT}"), rejections=1,
        suggestion=_vorschlag(BESTAETIGT, "bestätigte Angabe", BESTAETIGT),
    )

    (vorschlag,) = ergebnis["data_proposals"]
    assert (vorschlag["place"], vorschlag["before"]) == (
        "bestätigte Angabe", BESTAETIGT,
    )
    assert vorschlag["candidates"] == []
    # Ohne Kandidaten sucht der Lauf erst in den Quellen.
    assert ergebnis["event"] == "search"
    assert vorschlag["search_note"] is None


def test_one_proposal_without_candidate_is_enough_to_search(tmp_path):
    frage = {"kind": "evidence", "text": "?", "suggestions": [_vorschlag()]}
    entwurf = _entwurf(concern=BEDENKEN, suggestion=1)

    ergebnis = _pruefe(
        tmp_path, {**_mit_kandidat("cv:jahre"), "number": 1},
        _sort(2, "correct"), pre_questions=[frage, frage],
        pre_drafts=[entwurf, entwurf],
    )

    assert ergebnis["event"] == "search"
    assert [len(v["candidates"]) for v in ergebnis["data_proposals"]] == [1, 0]


def test_rephrase_goes_on_without_a_proposal(tmp_path):
    ergebnis = _pruefe(tmp_path, _sort(2))

    assert (ergebnis["event"], ergebnis["data_proposals"]) == ("done", [])


@pytest.mark.parametrize(("sorts", "befund"), [
    ([], "Zu Frage 2 fehlt die Antwort."),
    ([_sort(1), _sort(2)], "Zu Frage 1 gibt es keinen Einwand."),
    ([_sort(2), _sort(2)], "2"),
    ([_sort(3)], "3"),
    ([_sort(2, rest="")], "Frage 2: rest gehört nicht zu rephrase."),
    ([{k: v for k, v in _sort(2, "correct").items() if k != "candidates"}],
     "Frage 2: candidates fehlt bei correct."),
], ids=["fehlt", "ohne-einwand", "doppelt", "unbekannt", "zu-viel", "zu-wenig"])
def test_unusable_sorting_is_returned_once_then_stops(tmp_path, sorts, befund):
    ergebnis = _pruefe(tmp_path, *sorts)

    assert ergebnis["event"] == "rejected"
    assert befund in " ".join(ergebnis["concern_sort_findings"])
    with pytest.raises(ValueError, match="Einordnung zweimal unbrauchbar"):
        _pruefe(tmp_path, *sorts, rejections=1)


def _halt(fassung, **felder):
    vorschlag = {
        "number": 1, "kind": "correct", "fault": BEMAENGELT, "missing": "",
        "place": ORT, "before": ALT, "candidates": [], "rest": "",
        "search_question": SUCHFRAGE, "search_note": "no_hits", **felder,
    }
    return "\n".join(BLOCKS["data_proposals"](SimpleNamespace(
        state="data_question", data={
            "data_proposals": [vorschlag], "fassung": fassung,
            "pre_drafts": [_entwurf(concern="Erste\n## Zeile", suggestion=1)],
        },
    )))


def test_halt_shows_objection_omission_and_search_without_hits():
    text = _halt({"a": "Anderes"}, missing="Zugang zum Zeugnis")

    assert "Dein Einwand:\n\n    Erste\n    ## Zeile\n" in text
    assert "Art: berichtigen: Die Angabe ist falsch oder unklar." in text
    assert f"Stelle: {ORT}\n\nVorher:\n\n    {ALT}\n" in text
    assert OMIT_PROPOSED in text
    assert "Weglassen (omit), nachher: nichts" in text
    assert "Dem Auswähler fehlt: Zugang zum Zeugnis" in text
    assert f"{SEARCH_NOTES['no_hits']}\n\n    {SUCHFRAGE}" in text
    assert "python -m bewerbung untersuchen" not in text


def test_halt_without_sources_names_the_command_to_search():
    text = _halt({}, search_note="no_sources")

    assert OMIT_PROPOSED in text
    assert "wurde nicht gesucht: config.toml nennt keine [quellen]" in text
    assert f"python -m bewerbung untersuchen '{SUCHFRAGE}'" in text


def test_halt_shows_candidates_with_source_and_the_rest():
    text = _halt({}, search_note=None, rest="Ich entwickle.", candidates=[{
        "text": "Neu.", "evidence": {
            "projekt": "Kiesel", "umfang": "einzelbeispiel",
            "quelle": "Zeugnis", "zitat": "Wortlaut\ndort",
        },
    }, {"text": "Auch neu.", "evidence": {"quelle": "Gespräch"}}])

    assert (
        "Kandidat 1 (candidate), nachher:\n\n    Neu.\n\nQuelle: Zeugnis\n"
        "Projekt: Kiesel\nUmfang: einzelbeispiel (ein einzelnes Beispiel, "
        "nicht verallgemeinern)\nZitat:\n\n        Wortlaut\n        dort\n"
    ) in text
    assert "Kandidat 2 (candidate), nachher:\n\n    Auch neu." in text
    assert "Weglassen (omit), nachher bleibt:\n\n    Ich entwickle.\n" in text
    assert "Dem Auswähler fehlt: nichts" in text
    assert OMIT_PROPOSED not in text
    assert "untersuchen" not in text


@pytest.mark.parametrize(("before", "fassung", "ort", "auch_im_lebenslauf"), [
    (ALT, {"a": [f"{ALT}, in Python"]}, "und im gebauten Lebenslauf.", True),
    (ALT, {"a": f"{ALT}er"}, "im gebauten Lebenslauf steht sie nicht.", False),
    (["A", "B"], {"a": ["A"]}, "steht sie als Ganzes nicht.", False),
])
def test_halt_says_where_the_claim_stands_and_what_changes(
    before, fassung, ort, auch_im_lebenslauf,
):
    text = _halt(fassung, before=before)

    assert "Wo sie steht: für den Brief vorgesehen (Antwort auf Frage 1)" in text
    assert ort in text
    assert "Was sich ändert: Der Brief nutzt nur noch" in text
    assert ("auch im Lebenslauf dieser Bewerbung" in text) is auch_im_lebenslauf


@pytest.mark.parametrize("wahl", [
    {}, {"omit": False}, {"keep": True, "omit": True}, {"text": " "},
    {"candidate": 0},
])
def test_answer_names_exactly_one_choice(wahl):
    pruefer = Draft202012Validator(_zustand("data_question")["answer_schema"])

    def gueltig(eintrag):
        return pruefer.is_valid({"answers": [{"number": 1, **eintrag}]})

    for gut in ({"candidate": 1}, {"text": "Neu."}, {"omit": True}, {"keep": True}):
        assert gueltig(gut)
    assert not gueltig(wahl)


def test_role_text_and_manual_describe_the_way_to_the_new_claim():
    auftrag = " ".join(EINORDNUNG_TEXT.split())
    assert "Ein Kandidat, der das Bemängelte behält, ist keiner" in auftrag
    assert "Erfinde nichts." in auftrag
    bedienung, rollen, daten = (
        " ".join((WURZEL / "docs" / name).read_text("utf-8").split())
        for name in ("bedienung.md", "rollen.md", "daten.md")
    )
    for wort in ("data_question", '"candidate": 1', '"keep": true'):
        assert wort in bedienung
    for wort in ("source_search", "ausgabe/untersuchung-N.json"):
        assert wort in bedienung
    assert "Einordnung der Einwände: 1" in rollen
    assert "die Suche in den Quellen: 0 in diesem Lauf" in rollen
    assert "zugestimmte Angabe" in daten
