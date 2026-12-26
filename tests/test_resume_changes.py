"""Lebenslauf-Änderungen: Ziele, Belege, Bericht, Sprache der Fassung."""

import copy

import pytest
from projekt_hilfen import ANDERE_FUNDSTELLE, BAU, projekt, verweis

from bewerbung_ops.anschreiben import bogen_sprache_befunde
from bewerbung_ops.auswahl import bauen_mit_werten
from bewerbung_ops.resume_changes import check_changes, report_lines

CLAIM = "Ich habe 2021 ein Ticketsystem\neingeführt."
DATA = {
    "web": {
        "titel": {"de": "Entwickler", "en": "Developer"},
        "motivation": {"de": "Ich baue Webseiten.", "en": "I build sites."},
        "stationen": [{
            "firma": "Muster GmbH", "stelle": "Admin", "zeitraum": "2020",
            "punkte": [
                {"text": {"de": "Server betreut", "en": "Ran servers"},
                 "tags": ["Linux"]},
            ],
        }],
    },
    "test": {"kenntnisse": ["Python"], "punkte": []},
}
POINT = "web:stationen.0.punkte.0"
PROJECTS = {"kiesel": projekt("kiesel")}
PYTHON = {"beleg": "test:kenntnisse.0", "wert": "Python"}
CONFIRMED = {
    "beleg": "bestaetigt",
    "wert": "Ich habe 2021 ein Ticketsystem eingeführt.",
}


def _change(target, text="Neuer Text", evidence=PYTHON, **more):
    return {"ziel": target, "neu": text, "belege": [evidence], **more}


def _check(*changes, language="de"):
    resume = {
        "basis": "web", "auswahl": {}, "frei": {}, "aenderungen": [*changes],
    }
    return check_changes(DATA, resume, language, [CLAIM], PROJECTS)


def _built(*changes, language="de"):
    findings, accepted, report = _check(*changes, language=language)
    assert findings == []
    built, _ = bauen_mit_werten(DATA, "web", {}, {}, language, accepted)
    return built, report


def test_ohne_aenderungen_bleibt_die_fassung():
    assert check_changes(
        DATA, {"basis": "web", "auswahl": {}, "frei": {}}, "de", [], {}
    ) == ([], None, [])


@pytest.mark.parametrize("target", ["web:titel", "web:titel.de"])
def test_titel_wird_ersetzt_und_mit_vorher_gemeldet(target):
    before = copy.deepcopy(DATA)

    built, report = _built(_change(target, "Python-Entwickler"))

    assert "Python-Entwickler" in str(built["titel"])
    assert "Entwickler'" not in str(built["titel"]).replace(
        "Python-Entwickler", ""
    )
    assert report == [{
        "ziel": "web:titel.de", "vorher": "Entwickler",
        "nachher": "Python-Entwickler", "belege": [PYTHON],
    }]
    assert DATA == before


def test_bestaetigte_angabe_ergaenzt_einen_punkt_an_der_position():
    built, report = _built(_change(
        "web:stationen.0.punkte", "Ticketsystem eingeführt", CONFIRMED,
        position=0,
    ))

    punkte = built["stationen"][0]["punkte"]
    assert punkte[0] == {"text": "Ticketsystem eingeführt"}
    assert len(punkte) == 2
    lines = "\n".join(report_lines(report))
    assert "vorher: (neuer Eintrag)" in lines
    assert "nachher: Ticketsystem eingeführt" in lines
    assert "Beleg bestätigte Angabe: Ich habe 2021" in lines


def test_projektdatei_belegt_eine_aenderung():
    evidence = {"beleg": verweis(), "wert": BAU}

    built, report = _built(_change(f"{POINT}.tags", "Python", evidence))

    assert "Python" in built["stationen"][0]["punkte"][0]["tags"]
    assert f"    Beleg {verweis()}: {BAU}" in report_lines(report)


def test_tag_bekommt_die_form_der_liste():
    built, _ = _built(_change(f"{POINT}.tags", "Python"))

    assert built["stationen"][0]["punkte"][0]["tags"] == ["Linux", "Python"]


def test_text_eines_punkts_in_der_sprache_der_bewerbung():
    built, report = _built(
        _change(f"{POINT}.text", "Ran Python servers"), language="en",
    )

    assert report[0]["ziel"] == f"{POINT}.text.en"
    assert "Ran Python servers" in str(built)
    assert "Server betreut" not in str(built)


@pytest.mark.parametrize("target", [
    "web:stationen.0.firma", "web:stationen.0.stelle",
    "web:stationen.0.zeitraum", "web:stationen", "web:gibtesnicht",
    "ohne-doppelpunkt", "test:kenntnisse.0",
])
def test_feste_felder_sind_nicht_aenderbar(target):
    [finding] = _check(_change(target))[0]

    assert "nicht änderbar" in finding


@pytest.mark.parametrize("target", [
    "web:titel.en", "web:motivation.fr", f"{POINT}.tags.7", "test:punkte",
    "web:stationen.4.punkte",
])
def test_ziel_ausserhalb_der_gebauten_fassung_ist_ein_befund(target):
    [finding] = _check(_change(target))[0]

    assert "gebauten Fassung" in finding


@pytest.mark.parametrize(("evidence", "expected"), [
    ({"beleg": "test:kenntnisse.0", "wert": "Java"}, "hat den Wert"),
    ({"beleg": "test:kenntnisse.9", "wert": "x"}, "fehlt"),
    ({"beleg": "web:titel", "wert": "x"}, "kein einzelner Wert"),
    ({"beleg": "bestaetigt", "wert": "Ich kann alles."}, "nicht wörtlich"),
    ({"beleg": verweis(fundstelle=ANDERE_FUNDSTELLE), "wert": BAU},
     "nicht wörtlich"),
    ({"beleg": verweis("moos"), "wert": BAU}, "ohne Projektdatei"),
])
def test_beleg_muss_stimmen(evidence, expected):
    [finding] = _check(_change("web:titel", evidence=evidence))[0]

    assert expected in finding


def test_dasselbe_ziel_zweimal_und_leerer_text_sind_befunde():
    findings = _check(
        _change("web:titel"), _change("web:titel.de"),
        _change("web:motivation", " "),
    )[0]

    assert len(findings) == 2
    assert "schon geändert" in findings[0]


def test_fehlt_die_sprache_und_default_nennt_der_bau_jeden_weg():
    with pytest.raises(ValueError, match="web:titel") as error:
        bauen_mit_werten(DATA, "web", {}, {}, "fr")

    assert "web:motivation" in str(error.value)


def test_bogen_anderer_sprache_geht_an_den_auswaehler_zurueck():
    sheets = {"de/web": "", "en/web": "", "neutral": ""}

    for name in ("de/web", "neutral", None):
        assert bogen_sprache_befunde(sheets, name, "de") == []
    [finding] = bogen_sprache_befunde(sheets, "en/web", "de")
    assert "möglich: de/web." in finding


def test_ohne_bogen_der_sprache_ist_der_fremde_bogen_kein_befund():
    """Er wird übersetzt (tests/test_uebersetzung.py)."""
    assert bogen_sprache_befunde({"de/web": ""}, "de/web", "fr") == []
