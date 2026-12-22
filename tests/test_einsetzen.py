"""Das Kontakt-Skript als eigener Prozess, nur mit erfundenen Daten."""

import os
import re
import shutil
import stat
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path

import pytest
import yaml

WURZEL = Path(__file__).resolve().parent.parent
SKRIPT = WURZEL / "kontakt" / "einsetzen.py"
BEISPIELE = WURZEL / "beispiele"
SCHEMA = BEISPIELE / "schemas" / "kontaktdaten.schema.json"
KONTAKT = yaml.safe_load((BEISPIELE / "kontakt.yaml").read_text("utf-8"))
# Kopfzeilen der Vorlage: name, ort, email, telefon.
KOPF = [KONTAKT[f] for f in ("name", "ort", "email", "telefon")]
EINGAENGE = ["anschreiben.md", "lebenslauf.yaml"]
DATEIEN = ["anschreiben.md", "kontaktdaten.yaml", "lebenslauf.yaml"]
BESONDERE_WERTE = [
    "O'B",
    "a # b",
    "+49 000 1234567",
    'Text mit "Anführungszeichen"',
    r"Rückstrich \1 \g<0>",
    "{{kontakt.email}}",
    "2020-01-01",
]

YAML_TAGS = [
    "!!bool GEHEIM",
    "!!int ''",
    "!!int GEHEIM",
    "!!float GEHEIM",
    "!!timestamp GEHEIM",
    "!!binary GEHEIM",
    "!!python/name:os.GEHEIM x",
]


@dataclass
class Fall:
    """Bewerbungsordner und eigene XDG-Ordner unter ``wurzel``."""

    wurzel: Path

    @property
    def ausgabe(self):
        return self.wurzel / "fall" / "ausgabe"

    @property
    def kontaktdatei(self):
        return self.wurzel / "config" / "ki-dev-bewerbung" / "kontakt.yaml"

    @property
    def ziel(self):
        return self.wurzel / "data" / "ki-dev-bewerbung" / "fall"

    def kontakt_schreiben(self, inhalt, rechte=0o600):
        self.kontaktdatei.parent.mkdir(parents=True, exist_ok=True)
        if not isinstance(inhalt, str):
            inhalt = yaml.safe_dump(inhalt, allow_unicode=True, sort_keys=False)
        self.kontaktdatei.write_text(inhalt, "utf-8")
        self.kontaktdatei.chmod(rechte)

    def lauf(self, *argumente, skript=SKRIPT, ordner=None, **umgebung):
        env = {
            "PATH": os.environ["PATH"],
            "HOME": str(self.wurzel / "heim"),
            "XDG_CONFIG_HOME": str(self.wurzel / "config"),
            "XDG_DATA_HOME": str(self.wurzel / "data"),
            **umgebung,
        }
        ergebnis = subprocess.run(
            [sys.executable, str(skript), *(argumente or [self.ausgabe])],
            cwd=ordner or self.wurzel,
            env=env,
            capture_output=True,
            text=True,
            check=False,
            timeout=60,
        )
        ergebnis.alles = ergebnis.stdout + ergebnis.stderr
        assert "Traceback" not in ergebnis.alles
        return ergebnis

    def lebenslauf(self):
        return yaml.safe_load(
            (self.ziel / "lebenslauf.yaml").read_text("utf-8")
        )

    def kontaktdaten(self):
        return yaml.safe_load(
            (self.ziel / "kontaktdaten.yaml").read_text("utf-8")
        )

    def abbruch(self, *meldung, argumente=()):
        """Exitcode 1, Meldung ohne Kontaktwert, nichts geschrieben."""
        vorher = _stand(self.wurzel)
        ergebnis = self.lauf(*argumente)
        assert ergebnis.returncode == 1
        for teil in meldung:
            assert teil in ergebnis.stderr
        _ohne_kontaktwert(ergebnis)
        assert _stand(self.wurzel) == vorher


def _stand(wurzel):
    """Alles unter ``wurzel`` mit Rechten und Inhalt."""
    stand = {}
    for pfad in sorted(wurzel.rglob("*")):
        modus = pfad.lstat().st_mode
        inhalt = None
        if stat.S_ISREG(modus):
            inhalt = pfad.read_bytes()
        elif stat.S_ISLNK(modus):
            inhalt = os.readlink(pfad)
        stand[pfad] = (modus, inhalt)
    return stand


def _ohne_kontaktwert(ergebnis, werte=None):
    werte = KONTAKT.values() if werte is None else werte
    assert [w for w in werte if w in ergebnis.alles] == []


def _rechte(pfad):
    return stat.S_IMODE(pfad.stat().st_mode)


@pytest.fixture
def fall(tmp_path):
    fall = Fall(tmp_path)
    fall.ausgabe.mkdir(parents=True)
    # Ein gebautes Anschreiben: der Bogen mit gefüllten Plätzen.
    bogen = (BEISPIELE / "fall" / "anschreiben.md").read_text("utf-8")
    (fall.ausgabe / "anschreiben.md").write_text(
        re.sub(r"\{\{frei\.\w+\}\}", "Text.", bogen), "utf-8"
    )
    shutil.copy(BEISPIELE / "fall" / "lebenslauf.yaml", fall.ausgabe)
    (fall.ausgabe / "vorschlag.yaml").write_text("aussagen: []\n", "utf-8")
    fall.kontakt_schreiben(KONTAKT)
    return fall


def test_lauf_schreibt_beide_dateien_ohne_platzhalter(fall):
    vorher = _stand(fall.wurzel / "fall")
    ergebnis = fall.lauf()
    assert ergebnis.returncode == 0, ergebnis.stderr
    assert sorted(p.name for p in fall.ziel.iterdir()) == DATEIEN
    for name in DATEIEN:
        assert "{{" not in (fall.ziel / name).read_text("utf-8")
    anschreiben = (fall.ziel / "anschreiben.md").read_text("utf-8")
    assert anschreiben.splitlines()[:4] == KOPF
    quelle = yaml.safe_load((fall.ausgabe / "lebenslauf.yaml").read_text())
    assert fall.lebenslauf() == quelle
    assert "kontakt" not in fall.lebenslauf()
    assert fall.kontaktdaten() == KONTAKT
    assert list(fall.kontaktdaten()) == list(KONTAKT)
    assert "ACHTUNG" not in ergebnis.alles
    _ohne_kontaktwert(ergebnis)
    assert _stand(fall.wurzel / "fall") == vorher


@pytest.mark.parametrize("name", EINGAENGE)
def test_eine_datei_reicht(fall, name):
    (fall.ausgabe / name).unlink()
    assert fall.lauf().returncode == 0
    assert sorted(p.name for p in fall.ziel.iterdir()) == [
        d for d in DATEIEN if d != name
    ]


def test_kopie_laeuft_ohne_paket(fall):
    ordner = fall.wurzel / "fremd"
    ordner.mkdir()
    kopie = shutil.copy(SKRIPT, ordner)
    ergebnis = fall.lauf(skript=kopie, ordner=ordner)
    assert ergebnis.returncode == 0, ergebnis.stderr
    assert (fall.ziel / "anschreiben.md").exists()
    quelltext = SKRIPT.read_text("utf-8")
    assert "bewerbung_ops" not in quelltext
    assert "ki_dev" not in quelltext
    assert "mehr als 400 Zeilen" in quelltext.split('"""')[1]


def test_ohne_pyyaml_sagt_das_skript_wie_man_es_installiert(fall):
    ordner = fall.wurzel / "fremd"
    ordner.mkdir()
    kopie = shutil.copy(SKRIPT, ordner)
    (ordner / "yaml.py").write_text("raise ImportError\n", "utf-8")
    ergebnis = fall.lauf(skript=kopie)
    assert ergebnis.returncode == 1
    assert "pip install pyyaml" in ergebnis.stderr


def test_ohne_kontaktdatei_gelten_demo_daten(fall):
    fall.kontaktdatei.unlink()
    ergebnis = fall.lauf()
    assert ergebnis.returncode == 0
    assert "DEMO-DATEN" in ergebnis.stderr
    demo = fall.kontaktdaten()
    assert set(demo) == set(KONTAKT)
    assert "{{" not in (fall.ziel / "anschreiben.md").read_text("utf-8")
    _ohne_kontaktwert(ergebnis, demo.values())


def test_leerer_xdg_pfad_nutzt_das_heimverzeichnis(fall):
    heim = fall.wurzel / "heim"
    heim.mkdir()
    (fall.wurzel / "config").rename(heim / ".config")
    ergebnis = fall.lauf(XDG_CONFIG_HOME="", XDG_DATA_HOME="")
    assert ergebnis.returncode == 0
    ziel = heim / ".local" / "share" / "ki-dev-bewerbung" / "fall"
    anschreiben = (ziel / "anschreiben.md").read_text("utf-8")
    assert anschreiben.splitlines()[0] == KONTAKT["name"]


@pytest.mark.parametrize("variable", ["XDG_CONFIG_HOME", "XDG_DATA_HOME"])
def test_relativer_xdg_pfad_bricht_ab(fall, variable):
    ergebnis = fall.lauf(**{variable: "relativ"})
    assert ergebnis.returncode == 1
    assert f"{variable} ist kein absoluter Pfad" in ergebnis.stderr


@pytest.mark.parametrize("wert", BESONDERE_WERTE)
def test_wert_steht_unveraendert_als_text_da(fall, wert):
    fall.kontakt_schreiben({**KONTAKT, "name": wert})
    ergebnis = fall.lauf()
    assert ergebnis.returncode == 0
    assert fall.kontaktdaten() == {**KONTAKT, "name": wert}
    anschreiben = (fall.ziel / "anschreiben.md").read_text("utf-8")
    assert anschreiben.splitlines()[0] == wert
    _ohne_kontaktwert(ergebnis, [wert])


def test_platzhalter_mitten_im_text_und_schluessel_bleiben(fall):
    (fall.ausgabe / "lebenslauf.yaml").write_text(
        '"{{kontakt.name}}": ["Tel. {{kontakt.telefon}}!", 5, 2020-01-01]\n',
        "utf-8",
    )
    assert fall.lauf().returncode == 0
    werte = fall.lebenslauf()["{{kontakt.name}}"]
    assert werte[0] == f"Tel. {KONTAKT['telefon']}!"
    assert werte[1] == 5
    assert str(werte[2]) == "2020-01-01"


def test_rechte_auch_bei_offener_umask(fall):
    eigenes = fall.wurzel / "a" / "b"
    bestehend = fall.wurzel / "bestehend"
    (bestehend / "fall").mkdir(parents=True)
    for pfad in (bestehend, bestehend / "fall"):
        pfad.chmod(0o755)
    umask = os.umask(0)
    try:
        assert fall.lauf().returncode == 0
        for ziel in (eigenes, bestehend):
            lauf = fall.lauf(fall.ausgabe, "--ziel", ziel)
            assert lauf.returncode == 0
    finally:
        os.umask(umask)
    ordner = [fall.ziel, fall.ziel.parent, fall.ziel.parent.parent]
    ordner += [eigenes / "fall", eigenes, eigenes.parent, bestehend / "fall"]
    assert [_rechte(p) for p in ordner] == [0o700] * len(ordner)
    assert _rechte(bestehend) == 0o755
    for ziel in (fall.ziel, eigenes / "fall", bestehend / "fall"):
        assert sorted(p.name for p in ziel.iterdir()) == DATEIEN
        assert {_rechte(p) for p in ziel.iterdir()} == {0o600}


@pytest.mark.parametrize("name", EINGAENGE)
def test_platzhalter_ohne_wert_bricht_ab(fall, name):
    pfad = fall.ausgabe / name
    pfad.write_text("a: 'Fax {{kontakt.fax}}'\n", "utf-8")
    fall.abbruch("{{kontakt.fax}}")


@pytest.mark.parametrize(
    "text",
    [
        "{{kontakt.name}",
        "{kontakt.name}}",
        "{{kontakt.{name}}",
        "{{kontakt.name}} und {{kontakt.email",
        "}}{{kontakt.name}}",
    ],
)
@pytest.mark.parametrize("stelle", ["anschreiben", "wert", "liste", "schluessel"])
def test_kaputter_platzhalter_bricht_ab(fall, text, stelle):
    daten = {"wert": text, "liste": {"a": [text]}, "schluessel": {text: 1}}
    name = "lebenslauf.yaml"
    if stelle == "anschreiben":
        name = "anschreiben.md"
        (fall.ausgabe / name).write_text(f"Hallo\n{text}\n", "utf-8")
    else:
        inhalt = yaml.safe_dump({"x": daten[stelle]})
        (fall.ausgabe / name).write_text(inhalt, "utf-8")
    fall.abbruch(name, "kaputten Platzhalter")


def test_klammern_der_yaml_schreibweise_sind_kein_platzhalter(fall):
    (fall.ausgabe / "lebenslauf.yaml").write_text(
        "{a: {b: {c: '{{kontakt.name}}'}}}\n", "utf-8"
    )
    assert fall.lauf().returncode == 0
    assert fall.lebenslauf() == {"a": {"b": {"c": KONTAKT["name"]}}}


def test_kaputter_platzhalter_als_kontaktwert_bleibt_text(fall):
    fall.kontakt_schreiben({**KONTAKT, "name": "a {{ b"})
    assert fall.lauf().returncode == 0
    assert fall.kontaktdaten()["name"] == "a {{ b"


def test_fehlender_kontaktwert_bricht_ab(fall):
    kontakt = {k: v for k, v in KONTAKT.items() if k != "telefon"}
    fall.kontakt_schreiben(kontakt)
    fall.abbruch("{{kontakt.telefon}}")


def test_fehlender_ausgabeordner(fall):
    pfad = fall.wurzel / "fehlt"
    fall.abbruch(str(pfad), argumente=[pfad])


@pytest.mark.parametrize(
    "inhalt",
    [b"a: [1\n", b"a: 2020-13-01\n", b"\xff\n", b"- a\n", b"", b"a: &a [*a]"],
)
def test_unlesbarer_lebenslauf(fall, inhalt):
    (fall.ausgabe / "lebenslauf.yaml").write_bytes(inhalt)
    fall.abbruch("lebenslauf.yaml")


@pytest.mark.parametrize(
    "inhalt",
    [
        f'name: "{KONTAKT["name"]}\n',
        f"telefon: *{KONTAKT['email']}\n",
        f"name: !<{KONTAKT['email']}> x\n",
        KONTAKT["name"],
        f"- {KONTAKT['name']}\n",
        "ort: {}\n",
        f"ort: {{de: {{x: '{KONTAKT['ort']}'}}}}\n",
        f"name: {{de: '{KONTAKT['name']}'}}\n",
    ],
)
def test_unlesbare_kontaktdatei(fall, inhalt):
    fall.kontakt_schreiben(inhalt)
    fall.abbruch(str(fall.kontaktdatei))


@pytest.mark.parametrize("wert", YAML_TAGS)
def test_yaml_tag_bricht_mit_pfad_ab(fall, wert):
    lebenslauf = fall.ausgabe / "lebenslauf.yaml"
    heil = lebenslauf.read_text("utf-8")
    lebenslauf.write_text(f"a: {wert}\n", "utf-8")
    fall.abbruch(str(lebenslauf))
    lebenslauf.write_text(heil, "utf-8")
    fall.kontakt_schreiben(f"telefon: {wert}\n")
    fall.abbruch(str(fall.kontaktdatei))
    assert "geheim" not in fall.lauf().alles.lower()


@pytest.mark.parametrize("rechte", [0o640, 0o604, 0o620, 0o610, 0o601])
def test_offene_rechte_der_kontaktdatei(fall, rechte):
    fall.kontaktdatei.chmod(rechte)
    fall.abbruch(str(fall.kontaktdatei))


@pytest.mark.parametrize("wert", [49000123, None, True, ["x"], {"a": "x"}])
def test_kontaktwert_ist_kein_text(fall, wert):
    fall.kontakt_schreiben({**KONTAKT, "telefon": wert})
    fall.abbruch("Wert von telefon")
    assert "49000123" not in fall.lauf().alles


@pytest.mark.parametrize("name", EINGAENGE)
@pytest.mark.parametrize("vorhanden", [True, False])
def test_datei_als_symbolischer_link(fall, name, vorhanden):
    pfad = fall.ausgabe / name
    fremd = fall.wurzel / "fremd"
    pfad.rename(fremd)
    if not vorhanden:
        fremd.unlink()
    pfad.symlink_to(fremd)
    fall.abbruch(str(pfad), "symbolischer Link")


def test_ausgabeordner_als_symbolischer_link(fall):
    link = fall.wurzel / "link"
    link.symlink_to(fall.ausgabe)
    fall.abbruch(str(link), "symbolischer Link", argumente=[f"{link}/"])


@pytest.mark.parametrize("vorhanden", [True, False])
def test_kontaktdatei_als_symbolischer_link(fall, vorhanden):
    fremd = fall.wurzel / "fremd"
    fall.kontaktdatei.rename(fremd)
    if not vorhanden:
        fremd.unlink()
    fall.kontaktdatei.symlink_to(fremd)
    fall.abbruch(str(fall.kontaktdatei), "symbolischer Link")


def test_benannte_pipe_als_eingang(fall):
    pfad = fall.ausgabe / "anschreiben.md"
    pfad.unlink()
    os.mkfifo(pfad)
    fall.abbruch(str(pfad))


@pytest.mark.parametrize("ziel", [".", "fall", "fall/ausgabe", "fall/x/y", "link/x"])
def test_ziel_im_bewerbungsordner(fall, ziel):
    (fall.wurzel / "link").symlink_to(fall.wurzel / "fall")
    fall.abbruch(
        str(fall.wurzel / "fall"),
        "Bewerbungsordner",
        argumente=[fall.ausgabe, "--ziel", ziel, "--ueberschreiben"],
    )


def test_unterordner_im_ziel_als_symbolischer_link(fall):
    fremd = fall.wurzel / "fremd"
    fremd.mkdir()
    fremd.chmod(0o755)
    ziel = fall.wurzel / "ziel"
    ziel.mkdir()
    (ziel / "fall").symlink_to(fremd)
    fall.abbruch(
        str(ziel / "fall"),
        "symbolischer Link",
        argumente=[fall.ausgabe, "--ziel", ziel],
    )


def test_fehlendes_argument_ist_ein_aufruffehler(fall):
    vorher = _stand(fall.wurzel)
    assert fall.lauf("--ueberschreiben").returncode == 2
    assert _stand(fall.wurzel) == vorher


def test_bewerbungsordner_als_datenordner(fall):
    vorher = _stand(fall.wurzel)
    ergebnis = fall.lauf(XDG_DATA_HOME=str(fall.wurzel / "fall"))
    assert ergebnis.returncode == 1
    assert str(fall.wurzel / "fall") in ergebnis.stderr
    assert _stand(fall.wurzel) == vorher


def test_relativer_ausgabeordner(fall):
    ergebnis = fall.lauf(".", ordner=fall.ausgabe)
    assert ergebnis.returncode == 0
    assert sorted(p.name for p in fall.ziel.iterdir()) == DATEIEN


@pytest.mark.parametrize("name", DATEIEN)
def test_bestehende_datei_nur_mit_ueberschreiben(fall, name):
    fall.ziel.mkdir(parents=True)
    (fall.ziel / name).write_text("alt", "utf-8")
    fall.abbruch(str(fall.ziel / name), "--ueberschreiben")
    ergebnis = fall.lauf(fall.ausgabe, "--ueberschreiben")
    assert ergebnis.returncode == 0
    assert (fall.ziel / name).read_text("utf-8") != "alt"
    assert sorted(p.name for p in fall.ziel.iterdir()) == DATEIEN
    assert _rechte(fall.ziel / name) == 0o600


def test_ueberschreiben_folgt_keinem_link_im_ziel(fall):
    fremd = fall.wurzel / "fremd"
    fremd.write_text("alt", "utf-8")
    fall.ziel.mkdir(parents=True)
    (fall.ziel / "anschreiben.md").symlink_to(fremd)
    fall.abbruch("anschreiben.md")
    assert fall.lauf(fall.ausgabe, "--ueberschreiben").returncode == 0
    assert fremd.read_text("utf-8") == "alt"
    assert not (fall.ziel / "anschreiben.md").is_symlink()


def test_readme_beschreibt_das_einsetzen():
    readme = (WURZEL / "docs" / "kontaktdaten.md").read_text("utf-8")
    abschnitt = readme.split("## Kontaktdaten einsetzen\n")[1].split("\n## ")[0]
    for teil in (
        "cp kontakt/einsetzen.py",
        "less ",
        "ki-dev-bewerbung/kontakt.yaml",
        "chmod 600",
        "einsetzen.py DATENORDNER/bewerbungen/0001/ausgabe",
        "--ziel ORDNER",
        "--ueberschreiben",
        "Demo-Lauf",
        "Ist der Ordner `0001` im Ziel ein symbolischer Link",
        "Ein leerer Kontaktwert",
    ):
        assert teil in abschnitt


@pytest.mark.parametrize("wert", ["", " ", "\t \n"])
def test_leerer_kontaktwert_bricht_ab(fall, wert):
    fall.kontakt_schreiben({**KONTAKT, "telefon": wert})
    fall.abbruch("{{kontakt.telefon}}", "leer")


@pytest.mark.parametrize("zahl", ["0x" + "f" * 5000, "0b" + "1" * 20000])
def test_fehler_beim_schreiben_der_yaml_nennt_den_pfad(fall, zahl):
    lebenslauf = fall.ausgabe / "lebenslauf.yaml"
    lebenslauf.write_text(
        f"name: '{{{{kontakt.name}}}}'\nzahl: {zahl}\n", "utf-8"
    )
    fall.abbruch(str(lebenslauf), "nicht schreiben")


def test_platzhalter_im_yaml_set_wird_ersetzt(fall):
    (fall.ausgabe / "lebenslauf.yaml").write_text(
        "a: !!set {'{{kontakt.name}}': null, x: null,\n"
        "  'Tel. {{kontakt.telefon}}': null}\n"
        "b: [!!set {'{{kontakt.email}}': null}]\n",
        "utf-8",
    )
    assert fall.lauf().returncode == 0
    assert fall.lebenslauf() == {
        "a": {KONTAKT["name"], f"Tel. {KONTAKT['telefon']}", "x"},
        "b": [{KONTAKT["email"]}],
    }


def test_platzhalter_ohne_wert_im_yaml_set_bricht_ab(fall):
    (fall.ausgabe / "lebenslauf.yaml").write_text(
        "a: !!set {'{{kontakt.fax}}': null}\n", "utf-8"
    )
    fall.abbruch("{{kontakt.fax}}")


@pytest.mark.parametrize(
    ("ort", "erwartet"),
    [
        ({"en": "Sample Town", "default": "Musterstadt"}, "Musterstadt"),
        ({"en": "Sample Town"}, "Sample Town"),
    ],
)
def test_ort_als_sprachkarte_und_kontaktdaten_im_ziel(fall, ort, erwartet):
    kontakt = {**KONTAKT, "ort": ort}
    fall.kontakt_schreiben(kontakt)
    ergebnis = fall.lauf()
    assert ergebnis.returncode == 0, ergebnis.stderr
    anschreiben = (fall.ziel / "anschreiben.md").read_text("utf-8")
    assert anschreiben.splitlines()[:4] == [
        KONTAKT["name"], erwartet, KONTAKT["email"], KONTAKT["telefon"]
    ]
    assert "{{" not in anschreiben
    assert fall.kontaktdaten() == kontakt
    assert _rechte(fall.ziel / "kontaktdaten.yaml") == 0o600
    _ohne_kontaktwert(ergebnis, [*KONTAKT.values(), *ort.values()])


def test_sprachkarte_ohne_default_mit_mehreren_werten(fall):
    fall.kontakt_schreiben({**KONTAKT, "ort": {"de": "Ort", "en": "Town"}})
    fall.abbruch("{{kontakt.ort}}", "default")


def test_mit_schema_und_gueltiger_kontaktdatei(fall):
    ergebnis = fall.lauf(fall.ausgabe, "--schema", SCHEMA)
    assert ergebnis.returncode == 0, ergebnis.stderr
    assert fall.kontaktdaten() == KONTAKT


def test_mit_schema_ohne_email_schreibt_nichts(fall):
    fall.kontakt_schreiben(
        {k: v for k, v in KONTAKT.items() if k != "email"}
    )
    fall.abbruch(
        "verletzen das Schema", "required", "email",
        argumente=[fall.ausgabe, "--schema", SCHEMA],
    )


def test_mit_schema_nennt_die_meldung_keinen_wert(fall):
    fall.kontakt_schreiben({**KONTAKT, "ort": {"de": KONTAKT["name"]}, "x": "y"})
    fall.abbruch(
        "verletzen das Schema", "additionalProperties",
        argumente=[fall.ausgabe, "--schema", SCHEMA],
    )


def test_ohne_schema_option_reicht_pyyaml(fall):
    ordner = fall.wurzel / "fremd"
    ordner.mkdir()
    kopie = shutil.copy(SKRIPT, ordner)
    (ordner / "jsonschema.py").write_text("raise ImportError\n", "utf-8")
    ergebnis = fall.lauf(fall.ausgabe, "--schema", SCHEMA, skript=kopie)
    assert ergebnis.returncode == 1
    assert "pip install jsonschema" in ergebnis.stderr
    assert not fall.ziel.exists()
    assert fall.lauf(skript=kopie).returncode == 0


def test_fehlende_schemadatei(fall):
    pfad = fall.wurzel / "fehlt.json"
    fall.abbruch(str(pfad), argumente=[fall.ausgabe, "--schema", pfad])


# Link-Platzhalter aus dem Vermerk

VERMERK = "Gebaut mit {{link.ablauf}} und {{link.geruest}}.\n"
ABLAUF_URL = "https://example.org/ablauf?a=1&b=2"


@pytest.fixture
def mit_vermerk(fall):
    datei = fall.ausgabe / "anschreiben.md"
    text = datei.read_text("utf-8").rstrip("\n")
    datei.write_text(f"{text}\n\n{VERMERK}", "utf-8")
    return fall


def test_link_ohne_wert_bleibt_stehen_und_wird_genannt(mit_vermerk):
    fall = mit_vermerk
    ergebnis = fall.lauf()
    assert ergebnis.returncode == 0, ergebnis.stderr
    anschreiben = (fall.ziel / "anschreiben.md").read_text("utf-8")
    assert anschreiben.endswith(f"\n\n{VERMERK}")
    assert "{{kontakt." not in anschreiben
    assert "{{link.ablauf}}, {{link.geruest}}" in ergebnis.stdout
    _ohne_kontaktwert(ergebnis)


def test_link_wird_ersetzt(mit_vermerk):
    fall = mit_vermerk
    ergebnis = fall.lauf(
        fall.ausgabe, "--link", f"ablauf={ABLAUF_URL}",
        "--link", "geruest=https://example.org/geruest",
    )
    assert ergebnis.returncode == 0, ergebnis.stderr
    anschreiben = (fall.ziel / "anschreiben.md").read_text("utf-8")
    assert anschreiben.endswith(
        f"Gebaut mit {ABLAUF_URL} und https://example.org/geruest.\n"
    )
    assert "{{" not in anschreiben
    assert "{{link." not in ergebnis.stdout


def test_spaeter_ersetzen_mit_ueberschreiben(mit_vermerk):
    fall = mit_vermerk
    assert fall.lauf().returncode == 0
    assert "{{link.ablauf}}" in (fall.ziel / "anschreiben.md").read_text()
    quelle = _stand(fall.wurzel / "fall")

    ergebnis = fall.lauf(
        fall.ausgabe, "--link", f"ablauf={ABLAUF_URL}", "--ueberschreiben"
    )

    assert ergebnis.returncode == 0, ergebnis.stderr
    anschreiben = (fall.ziel / "anschreiben.md").read_text("utf-8")
    assert f"Gebaut mit {ABLAUF_URL} und {{{{link.geruest}}}}." in anschreiben
    assert "{{link.geruest}}" in ergebnis.stdout
    assert _rechte(fall.ziel / "anschreiben.md") == 0o600
    assert _stand(fall.wurzel / "fall") == quelle


def test_link_im_lebenslauf_wird_ersetzt(fall):
    (fall.ausgabe / "anschreiben.md").unlink()
    (fall.ausgabe / "lebenslauf.yaml").write_text(
        "quelle: 'Siehe {{link.ablauf}}'\n", "utf-8"
    )
    ergebnis = fall.lauf(fall.ausgabe, "--link", f"ablauf={ABLAUF_URL}")
    assert ergebnis.returncode == 0, ergebnis.stderr
    assert fall.lebenslauf() == {"quelle": f"Siehe {ABLAUF_URL}"}


@pytest.mark.parametrize(
    ("links", "meldung"),
    [
        (["Ablauf=https://example.org"], "NAME=URL"),
        (["ab-lauf=https://example.org"], "NAME=URL"),
        (["=https://example.org"], "NAME=URL"),
        (["ablauf"], "NAME=URL"),
        (["ablauf="], "Die URL ist leer"),
        (["ablauf=  "], "Die URL ist leer"),
        (["ablauf=https://example.org/\nx"], "Zeilenende"),
        (["ablauf=https://example.org/\rx"], "Zeilenende"),
        (["ablauf=https://example.org/{{kontakt.name}}"],
         "geschweifte Klammern"),
        (["ablauf=https://example.org/a", "ablauf=https://example.org/b"],
         "doppelt"),
        (["fehlt=https://example.org"], "{{link.fehlt}}"),
    ],
)
@pytest.mark.parametrize("ziel_da", [False, True], ids=["neu", "bestehend"])
def test_fehlerhafter_link_schreibt_nichts(mit_vermerk, links, meldung, ziel_da):
    fall = mit_vermerk
    argumente = [fall.ausgabe, "--ueberschreiben"]
    for link in links:
        argumente += ["--link", link]
    if ziel_da:
        assert fall.lauf().returncode == 0
    fall.abbruch(meldung, argumente=argumente)


def test_kaputter_link_platzhalter_bricht_weiter_ab(fall):
    (fall.ausgabe / "anschreiben.md").write_text(
        "Siehe {{link.Ablauf}}.\n", "utf-8"
    )
    fall.abbruch("{{link.Ablauf}}")


def test_readme_beschreibt_link_platzhalter():
    readme = (WURZEL / "docs" / "kontaktdaten.md").read_text("utf-8")
    abschnitt = readme.split("## Kontaktdaten einsetzen\n")[1].split("\n## ")[0]
    for teil in ("{{link.NAME}}", "--link NAME=URL", "--ueberschreiben"):
        assert teil in abschnitt, teil


EMAIL = (
    "An: jobs@beispielwerk.example\n"
    "Betreff: Bewerbung als Fachkraft für Lagerlogistik (m/w/d)\n"
    "\n"
    "Sehr geehrte Damen und Herren,\n\n"
    "anbei meine Bewerbung.\n\n"
    "Mit freundlichen Grüßen\n{{kontakt.name}}\n{{kontakt.telefon}}\n"
)


def test_kontaktdaten_in_email(fall):
    (fall.ausgabe / "email.md").write_text(EMAIL, "utf-8")
    ergebnis = fall.lauf()
    assert ergebnis.returncode == 0, ergebnis.stderr
    assert sorted(p.name for p in fall.ziel.iterdir()) == sorted(
        [*DATEIEN, "email.md"]
    )
    email = (fall.ziel / "email.md").read_text("utf-8")
    assert email == EMAIL.replace(
        "{{kontakt.name}}", KONTAKT["name"]
    ).replace("{{kontakt.telefon}}", KONTAKT["telefon"])
    _ohne_kontaktwert(ergebnis)


def test_email_allein_reicht(fall):
    for name in EINGAENGE:
        (fall.ausgabe / name).unlink()
    (fall.ausgabe / "email.md").write_text(EMAIL, "utf-8")
    assert fall.lauf().returncode == 0
    assert sorted(p.name for p in fall.ziel.iterdir()) == [
        "email.md",
        "kontaktdaten.yaml",
    ]
    assert "{{" not in (fall.ziel / "email.md").read_text("utf-8")


def test_email_ohne_wert_fuer_platzhalter_bricht_ab(fall):
    (fall.ausgabe / "email.md").write_text(
        EMAIL + "{{kontakt.fehlt}}\n", "utf-8"
    )
    fall.abbruch("{{kontakt.fehlt}}")


def test_fehlende_eingaenge_nennen_alle_drei(fall):
    for name in EINGAENGE:
        (fall.ausgabe / name).unlink()
    fall.abbruch(str(fall.ausgabe), "anschreiben.md", "lebenslauf.yaml", "email.md")


def test_hilfe_nennt_email(fall):
    ergebnis = fall.lauf("--help")
    assert ergebnis.returncode == 0
    assert "email.md" in ergebnis.stdout
    assert "email.md" in SKRIPT.read_text("utf-8").split('"""')[1]
