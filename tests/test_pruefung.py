import re
import shutil
from pathlib import Path

import pytest
import yaml

from bewerbung_ops.anschreiben import plaetze, zusammensetzen
from bewerbung_ops.evidence import befunde
from bewerbung_ops.reading import eingaben_lesen
from bewerbung_ops.store import schreiben

BEISPIELE = Path(__file__).resolve().parent.parent / "beispiele"
FALL = BEISPIELE / "fall"
EINGABEDATEIEN = ["stelle.md", "lebenslauf.yaml", "anschreiben.md"]
PLATZHALTER = [
    "{{kontakt.name}}",
    "{{kontakt.ort}}",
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
                "beleg": "lebenslauf:kenntnisse.0.wert",
                "wert": 5,
            },
            {
                "text": "Zuletzt war ich bei der Nordlicht Software AG.",
                "beleg": "lebenslauf:berufserfahrung.0.unternehmen",
                "wert": "Nordlicht Software AG",
            },
        ]
    }


def _befunde(eingaben, vorschlag=None):
    return befunde(
        vorschlag or _vorschlag(),
        {name: daten for name, _, daten in eingaben["lebenslauf"]}, {},
    )


def test_eingaben_lesen_liefert_die_drei_eingaben(eingaben):
    assert eingaben["stelle"] == (FALL / "stelle.md").read_text("utf-8")
    [(name, datei, daten)] = eingaben["lebenslauf"]
    assert (name, datei) == ("lebenslauf", "lebenslauf.yaml")
    assert daten["kenntnisse"][0]["wert"] == 5
    assert eingaben["vorlage"] == {
        "anschreiben": (FALL / "anschreiben.md").read_text("utf-8"),
    }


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
    ["lebenslauf:kenntnisse.0.jahre_java", "lebenslauf:berufserfahrung.9.unternehmen",
     "lebenslauf:berufserfahrung.-1.unternehmen", "lebenslauf:kenntnisse.0.wert.mehr",
     "lebenslauf:"],
)
def test_fehlender_beleg_nennt_die_aussage(eingaben, beleg):
    vorschlag = _vorschlag()
    vorschlag["aussagen"][0]["beleg"] = beleg

    [befund] = _befunde(eingaben, vorschlag=vorschlag)

    assert vorschlag["aussagen"][0]["text"] in befund
    assert "fehlt" in befund


@pytest.mark.parametrize(
    "beleg", ["kenntnisse.0.wert", "web:kenntnisse.0.wert", ""]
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


def test_schreiben_legt_den_entwurf_ab(tmp_path, eingaben):
    bogen = eingaben["vorlage"]["anschreiben"]
    gefuellt = dict.fromkeys(plaetze(bogen), "Ausgefüllt.")
    entwurf = zusammensetzen(
        eingaben["vorlage"], {"bogen": "anschreiben", "plaetze": gefuellt}
    )

    schreiben(tmp_path, _vorschlag(), entwurf, {})

    ausgabe = tmp_path / "ausgabe"
    vorschlag = (ausgabe / "vorschlag.yaml").read_text("utf-8")
    anschreiben = (ausgabe / "anschreiben.md").read_text("utf-8")
    assert yaml.safe_load(vorschlag) == _vorschlag()
    assert anschreiben == entwurf
    assert "{{frei." not in anschreiben
    platzhalter = re.findall(r"\{\{[^{}]*\}\}", anschreiben)
    assert set(platzhalter) == set(PLATZHALTER)


def test_schreiben_ohne_anschreiben_entfernt_das_alte(tmp_path):
    schreiben(tmp_path, _vorschlag(), "alt\n", {})
    schreiben(tmp_path, _vorschlag(), None, {})

    namen = sorted(p.name for p in (tmp_path / "ausgabe").iterdir())
    assert namen == ["lebenslauf.yaml", "vorschlag.yaml"]


def test_schreiben_ersetzt_einen_frueheren_entwurf(tmp_path):
    schreiben(tmp_path, _vorschlag(), "alt\n", {"a": "alt"})
    schreiben(tmp_path, _vorschlag(), "neu\n", {"a": "neu"})

    anschreiben = tmp_path / "ausgabe" / "anschreiben.md"
    assert anschreiben.read_text("utf-8") == "neu\n"
    lebenslauf = tmp_path / "ausgabe" / "lebenslauf.yaml"
    assert lebenslauf.read_text("utf-8") == "a: neu\n"


def test_beispielkontakt_passt_zur_vorlage_und_bleibt_draussen(eingaben):
    kontakt = yaml.safe_load((BEISPIELE / "kontakt.yaml").read_text("utf-8"))

    # Die Vorlage nutzt nur Felder der Kontaktdatei; linkedin ist frei.
    felder = {f"{{{{kontakt.{name}}}}}" for name in kontakt}
    assert set(PLATZHALTER) == felder - {"{{kontakt.linkedin}}"}
    for wert in kontakt.values():
        assert all(wert not in str(inhalt) for inhalt in eingaben.values())


def _boegen_ordner(fall, **boegen):
    (fall / "anschreiben.md").unlink()
    ordner = fall / "anschreiben"
    ordner.mkdir()
    for name, text in boegen.items():
        (ordner / name).write_text(text, "utf-8")
    return ordner


def test_ordner_anschreiben_liefert_boegen_je_name(fall):
    _boegen_ordner(fall, **{"web.md": "W {{frei.a}}", "test.md": "T"})

    assert eingaben_lesen(fall)["vorlage"] == {
        "test": "T", "web": "W {{frei.a}}",
    }


@pytest.mark.parametrize(
    ("aendern", "genannt"),
    [
        (lambda f: (f / "anschreiben").mkdir(), "anschreiben.md und"),
        (lambda f: _boegen_ordner(f, **{"a.txt": "x"}), "keine Markdown"),
        (lambda f: _boegen_ordner(f, **{"a.b.md": "x"}), "a.b.md"),
        (lambda f: _boegen_ordner(f, **{"a.md": "{{frei.Name}}"}),
         "{{frei.Name}}"),
        (lambda f: (f / "anschreiben.md").write_text("{{frei.}}", "utf-8"),
         "anschreiben.md"),
        (lambda f: (_boegen_ordner(f, **{"a.md": "x"}) / "b.md")
         .symlink_to(f / "anschreiben" / "a.md"), "b.md"),
    ],
    ids=["datei-und-ordner", "leer", "name", "platzname", "platz-leer",
         "link"],
)
def test_falsche_boegen_nennen_die_datei(fall, aendern, genannt):
    aendern(fall)

    with pytest.raises(ValueError, match=re.escape(genannt)):
        eingaben_lesen(fall)


def test_fremder_unterordner_im_flachen_ordner_wird_uebergangen(fall):
    ordner = _boegen_ordner(fall, **{"web.md": "W"})
    (ordner / "alt").mkdir()
    (ordner / "alt" / "x.md").write_text("{{baustein.kopf}}", "utf-8")

    eingaben = eingaben_lesen(fall)

    assert eingaben["vorlage"] == {"web": "W"}
    assert eingaben["bausteine"] == {}


SPRACHBOEGEN = BEISPIELE / "mehrere" / "anschreiben"


def _sprachen(fall):
    (fall / "anschreiben.md").unlink()
    return Path(shutil.copytree(SPRACHBOEGEN, fall / "anschreiben"))


def test_sprachordner_liefern_boegen_und_bausteine(fall):
    _sprachen(fall)

    eingaben = eingaben_lesen(fall)

    assert sorted(eingaben["vorlage"]) == ["de/web", "en/web"]
    assert eingaben["vorlage"]["de/web"] == (
        SPRACHBOEGEN / "de" / "web.md"
    ).read_text("utf-8")
    assert {s: sorted(b) for s, b in eingaben["bausteine"].items()} == {
        "de": ["gruss", "kopf", "vermerk"],
        "en": ["gruss", "kopf", "vermerk"],
    }


def _baustein(name, text, sprache="de"):
    def tun(f):
        datei = _sprachen(f) / sprache / "bausteine" / name
        datei.write_text(text, "utf-8")
    return tun


def _bogen(name, text, sprache="de"):
    def tun(f):
        (_sprachen(f) / sprache / name).write_text(text, "utf-8")
    return tun


def _anlegen(*teile, datei=None):
    def tun(f):
        ordner = _sprachen(f).joinpath(*teile)
        if datei is None:
            ordner.mkdir()
        else:
            ordner.write_text(datei, "utf-8")
    return tun


def _ohne_boegen(f):
    for pfad in (_sprachen(f) / "en").glob("*.md"):
        pfad.unlink()


@pytest.mark.parametrize(
    ("aendern", "genannt"),
    [
        (lambda f: (_sprachen(f) / "de" / "bausteine" / "kopf.md").unlink(),
         "anschreiben/de/web.md: Baustein kopf fehlt"),
        (_baustein("gruss.md", "Grüße {{frei.name}}"),
         "anschreiben/de/bausteine/gruss.md: Platzhalter {{frei.name}}"),
        (_baustein("gruss.md", "{{baustein.kopf}}"),
         "anschreiben/de/bausteine/gruss.md: Platzhalter {{baustein.kopf}}"),
        (_baustein("gruss.md", "Grüße {{foo}}"),
         "anschreiben/de/bausteine/gruss.md: Platzhalter {{foo}}"),
        (_baustein("gruss.md", "Grüße {{kontakt.name}"),
         "anschreiben/de/bausteine/gruss.md: Der Baustein enthält doppelte"),
        (_baustein("gruss.md", "Grüße kontakt.name}}"),
         "anschreiben/de/bausteine/gruss.md: Der Baustein enthält doppelte"),
        (_baustein("gruss.md", " \n\n"),
         "anschreiben/de/bausteine/gruss.md: Der Baustein ist leer"),
        (_baustein("Kopf.md", "x"), "anschreiben/de/bausteine/Kopf.md"),
        (_baustein("kopf-2.md", "x"), "anschreiben/de/bausteine/kopf-2.md"),
        (_bogen("web.md", "{{baustein.Kopf}}"),
         "anschreiben/de/web.md: Baustein {{baustein.Kopf}} ist ungültig"),
        (_bogen("web.md", "{{ baustein.kopf }}"),
         "anschreiben/de/web.md: Baustein {{ baustein.kopf }}"),
        (_anlegen("web.md", datei="W"),
         "anschreiben/web.md: Neben Sprachordnern"),
        (_anlegen("vorlagen"), "anschreiben/vorlagen/ ist kein Sprachordner"),
        (_anlegen("deu"), "anschreiben/deu/ ist kein Sprachordner"),
        (_ohne_boegen, "anschreiben/en/ enthält keinen Bogen"),
        (_anlegen("de", "entwuerfe"),
         "anschreiben/de/entwuerfe/: Hier ist kein Unterordner erlaubt"),
        (_anlegen("de", "web.txt", datei="W"),
         "anschreiben/de/web.txt: Hier sind nur Markdown-Dateien"),
        (_anlegen("de", "bausteine", "alt"),
         "anschreiben/de/bausteine/alt/: Hier ist kein Unterordner"),
        (_baustein("kopf.txt", "x"),
         "anschreiben/de/bausteine/kopf.txt: Hier sind nur Markdown"),
    ],
    ids=["baustein-fehlt", "frei", "baustein-im-baustein", "fremd",
         "klammer-offen", "klammer-zu", "leer", "name-gross", "name-strich",
         "bogen-name", "bogen-leerraum", "md-daneben", "anderer-ordner",
         "drei-buchstaben", "ohne-bogen", "ordner-in-sprache",
         "datei-in-sprache", "ordner-in-bausteinen", "datei-in-bausteinen"],
)
def test_falsche_sprachordner_nennen_die_datei(fall, aendern, genannt):
    aendern(fall)

    with pytest.raises(ValueError, match=re.escape(genannt)):
        eingaben_lesen(fall)


@pytest.mark.parametrize("flach", [True, False], ids=["datei", "ordner"])
def test_flacher_bogen_mit_baustein_wird_abgewiesen(fall, flach):
    text = "{{baustein.kopf}}\n{{frei.a}}"
    if flach:
        (fall / "anschreiben.md").write_text(text, "utf-8")
        genannt = "anschreiben.md: Baustein {{baustein.kopf}} geht nur"
    else:
        _boegen_ordner(fall, **{"web.md": text})
        genannt = "anschreiben/web.md: Baustein {{baustein.kopf}} geht nur"

    with pytest.raises(ValueError, match=re.escape(genannt)):
        eingaben_lesen(fall)


def test_ungenannte_bausteine_sind_erlaubt(fall):
    ordner = _sprachen(fall)
    (ordner / "en" / "bausteine" / "frei_nutzbar.md").write_text(
        "Nur {{link.x}}.", "utf-8"
    )

    eingaben = eingaben_lesen(fall)

    assert "frei_nutzbar" in eingaben["bausteine"]["en"]
    assert "{{baustein.vermerk}}" not in eingaben["vorlage"]["en/web"]
