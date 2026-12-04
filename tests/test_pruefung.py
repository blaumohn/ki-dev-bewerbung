import re
import shutil
from pathlib import Path

import pytest
import yaml

from bewerbung_ops.pruefung import befunde, eingaben_lesen, schreiben

BEISPIELE = Path(__file__).resolve().parent.parent / "beispiele"
FALL = BEISPIELE / "fall"
EINGABEDATEIEN = ["stelle.md", "lebenslauf.yaml", "vorlage.md"]
PLATZHALTER = [
    "{{kontakt.name}}",
    "{{kontakt.anschrift}}",
    "{{kontakt.telefon}}",
    "{{kontakt.email}}",
]


@pytest.fixture
def eingaben():
    return eingaben_lesen(FALL)


@pytest.fixture
def fall(tmp_path):
    return Path(shutil.copytree(FALL, tmp_path / "fall"))


def _vorschlag():
    return {
        "aussagen": [
            {
                "text": "Ich arbeite seit fünf Jahren mit Python.",
                "beleg": "lebenslauf:profil.jahre_python",
                "wert": 5,
            },
            {
                "text": "Zuletzt war ich bei der Nordlicht Software AG.",
                "beleg": "lebenslauf:stationen.0.firma",
                "wert": "Nordlicht Software AG",
            },
        ]
    }


def _anschreiben():
    return "\n".join(
        [*PLATZHALTER, "", "Guten Tag,", "ich bewerbe mich.", ""]
    )


def _befunde(eingaben, vorschlag=None, anschreiben=None):
    return befunde(
        vorschlag or _vorschlag(),
        _anschreiben() if anschreiben is None else anschreiben,
        {name: daten for name, _, daten in eingaben["lebenslauf"]},
        eingaben["vorlage"],
    )


def test_eingaben_lesen_liefert_die_drei_eingaben(eingaben):
    assert eingaben["stelle"] == (FALL / "stelle.md").read_text("utf-8")
    [(name, datei, daten)] = eingaben["lebenslauf"]
    assert (name, datei) == ("lebenslauf", "lebenslauf.yaml")
    assert daten["profil"]["jahre_python"] == 5
    assert eingaben["vorlage"] == (FALL / "vorlage.md").read_text("utf-8")


@pytest.mark.parametrize("name", EINGABEDATEIEN)
def test_fehlende_datei_nennt_den_dateinamen(fall, name):
    (fall / name).unlink()

    with pytest.raises(ValueError, match=re.escape(name)):
        eingaben_lesen(fall)


@pytest.mark.parametrize(
    "inhalt",
    [b"profil: [offen", b"von: 2020-13-01", b"- nur\n- Liste", b"", b"\xff"],
)
def test_ungueltiges_yaml_nennt_den_dateinamen(fall, inhalt):
    (fall / "lebenslauf.yaml").write_bytes(inhalt)

    with pytest.raises(ValueError, match=re.escape("lebenslauf.yaml")):
        eingaben_lesen(fall)


def test_richtiger_entwurf_hat_keine_befunde(eingaben):
    assert _befunde(eingaben) == []


@pytest.mark.parametrize(
    "beleg",
    ["lebenslauf:profil.jahre_java", "lebenslauf:stationen.9.firma",
     "lebenslauf:stationen.-1.firma", "lebenslauf:profil.jahre_python.mehr",
     "lebenslauf:"],
)
def test_fehlender_beleg_nennt_die_aussage(eingaben, beleg):
    vorschlag = _vorschlag()
    vorschlag["aussagen"][0]["beleg"] = beleg

    [befund] = _befunde(eingaben, vorschlag=vorschlag)

    assert vorschlag["aussagen"][0]["text"] in befund
    assert "fehlt" in befund


@pytest.mark.parametrize(
    "beleg", ["profil.jahre_python", "web:profil.jahre_python", ""]
)
def test_beleg_mit_unbekannter_datei_ist_ein_befund(eingaben, beleg):
    vorschlag = _vorschlag()
    vorschlag["aussagen"][0]["beleg"] = beleg

    [befund] = _befunde(eingaben, vorschlag=vorschlag)

    assert f"Beleg {beleg} nennt keine Datei" in befund


@pytest.mark.parametrize("wert", [7, "5", None])
def test_falscher_wert_nennt_die_aussage(eingaben, wert):
    vorschlag = _vorschlag()
    vorschlag["aussagen"][0]["wert"] = wert

    [befund] = _befunde(eingaben, vorschlag=vorschlag)

    assert vorschlag["aussagen"][0]["text"] in befund


def test_vorschlag_ohne_aussage_hat_einen_befund(eingaben):
    assert len(_befunde(eingaben, vorschlag={"aussagen": []})) == 1


def test_fehlender_platzhalter_wird_genannt(eingaben):
    anschreiben = _anschreiben().replace("{{kontakt.telefon}}", "")

    [befund] = _befunde(eingaben, anschreiben=anschreiben)

    assert "{{kontakt.telefon}}" in befund


def test_fremder_platzhalter_wird_genannt(eingaben):
    anschreiben = _anschreiben() + "{{kontakt.fax}}\n"

    [befund] = _befunde(eingaben, anschreiben=anschreiben)

    assert "{{kontakt.fax}}" in befund


def test_schreiben_legt_den_entwurf_ab(tmp_path, eingaben):
    vorlage = eingaben["vorlage"]
    entwurf = re.sub(r"<[^<>]+>", "Ausgefüllt.", vorlage)

    schreiben(tmp_path, _vorschlag(), entwurf, {})

    ausgabe = tmp_path / "ausgabe"
    vorschlag = (ausgabe / "vorschlag.yaml").read_text("utf-8")
    anschreiben = (ausgabe / "anschreiben.md").read_text("utf-8")
    assert yaml.safe_load(vorschlag) == _vorschlag()
    assert anschreiben == entwurf
    platzhalter = re.findall(r"\{\{[^{}]*\}\}", vorlage)
    assert set(platzhalter) == set(PLATZHALTER)
    assert all(name in anschreiben for name in platzhalter)
    assert _befunde(eingaben, anschreiben=anschreiben) == []


def test_schreiben_ersetzt_einen_frueheren_entwurf(tmp_path):
    schreiben(tmp_path, _vorschlag(), "alt\n", {"a": "alt"})
    schreiben(tmp_path, _vorschlag(), "neu\n", {"a": "neu"})

    anschreiben = tmp_path / "ausgabe" / "anschreiben.md"
    assert anschreiben.read_text("utf-8") == "neu\n"
    lebenslauf = tmp_path / "ausgabe" / "lebenslauf.yaml"
    assert lebenslauf.read_text("utf-8") == "a: neu\n"


def test_beispielkontakt_passt_zur_vorlage_und_bleibt_draussen(eingaben):
    daten = yaml.safe_load((BEISPIELE / "kontakt.yaml").read_text("utf-8"))
    kontakt = daten["kontakt"]

    assert {f"{{{{kontakt.{name}}}}}" for name in kontakt} == set(PLATZHALTER)
    for wert in kontakt.values():
        assert all(wert not in str(inhalt) for inhalt in eingaben.values())
