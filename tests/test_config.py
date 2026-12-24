"""``orte_lesen`` prüft ``config.toml`` mit einem JSON Schema."""

import tomllib
from pathlib import Path

import pytest

from bewerbung import sprachen
from bewerbung.daten import Orte, StartFehler, orte_lesen

WURZEL = Path(__file__).resolve().parent.parent
FALL = WURZEL / "beispiele" / "fall"
BEISPIELCONFIG = (WURZEL / "beispiele" / "config.toml").read_text("utf-8")
SPRACHEN = tomllib.loads(
    (WURZEL / "bewerbung" / "sprachen.toml").read_text("utf-8")
)["sprachen"]


def _config_lesen(tmp_path, monkeypatch, text):
    """``orte_lesen`` mit einer config.toml in einem temporären Ordner."""
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path))
    config = tmp_path / "ki-dev-bewerbung" / "config.toml"
    config.parent.mkdir()
    config.write_text(text, "utf-8")
    return config


def test_gueltige_config_ergibt_ihre_orte(tmp_path, monkeypatch):
    daten = tmp_path / "daten"
    daten.mkdir()
    schema = tmp_path / "lebenslauf.schema.json"
    schema.write_text("{}", "utf-8")
    config = _config_lesen(
        tmp_path, monkeypatch,
        f'daten = "{daten}"\nschema = "{schema}"\nkorrekturrunden = 2\n'
        "max_zeichen = 9\n"
        f"{BEISPIELCONFIG}".replace("\nkorrekturrunden = 1\n", "\n"),
    )

    orte = orte_lesen()

    assert orte == Orte(
        config, daten, False, schema, SPRACHEN, korrekturrunden=2,
        max_zeichen=9,
    )


def test_fehlt_config_ganz_gilt_die_beispielkonfiguration(
    tmp_path, monkeypatch
):
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path))

    orte = orte_lesen()

    assert orte.config_fehlt
    assert orte.daten == FALL
    assert orte.schema == WURZEL / "beispiele" / "schemas" / (
        "lebenslauf.schema.json"
    )
    assert orte.sprachen == SPRACHEN
    assert orte.korrekturrunden == 1


def test_negative_korrekturrunden_nennen_feld_ohne_wert(
    tmp_path, monkeypatch
):
    config = _config_lesen(
        tmp_path, monkeypatch, f'daten = "{tmp_path}"\nkorrekturrunden = -1\n'
    )

    with pytest.raises(StartFehler) as fehler:
        orte_lesen()

    meldung = str(fehler.value)
    assert meldung.startswith(f"{config}: ")
    # Der Pfad des Testordners darf "-1" enthalten, der Rest nicht.
    assert meldung.removeprefix(f"{config}: ") == (
        "korrekturrunden: ganze Zahl ab 0 erwartet"
    )


def test_unbekanntes_feld_in_config_wird_genannt(tmp_path, monkeypatch):
    _config_lesen(
        tmp_path, monkeypatch, f'daten = "{tmp_path}"\ndateien = "/x"\n'
    )

    with pytest.raises(StartFehler, match="dateien: unbekanntes Feld"):
        orte_lesen()


def test_relativer_pfad_in_daten_wird_genannt(tmp_path, monkeypatch):
    _config_lesen(tmp_path, monkeypatch, 'daten = "relativ/geheim"\n')

    with pytest.raises(StartFehler, match="daten braucht") as fehler:
        orte_lesen()

    assert "geheim" not in str(fehler.value)


@pytest.mark.parametrize("zeile", ["daten = 5", 'daten = ""', "schema = true"])
def test_pfadfeld_ohne_nicht_leeren_text_ist_ein_fehler(
    tmp_path, monkeypatch, zeile
):
    _config_lesen(tmp_path, monkeypatch, f"{zeile}\n")

    with pytest.raises(StartFehler, match="nicht leerer Text erwartet"):
        orte_lesen()


def test_ungueltiger_inhalt_wird_nicht_durch_das_beispiel_ersetzt(
    tmp_path, monkeypatch
):
    _config_lesen(
        tmp_path, monkeypatch, f'daten = "{tmp_path}"\nsprachen = 3\n'
    )

    with pytest.raises(StartFehler, match="sprachen: Tabelle erwartet"):
        orte_lesen()


@pytest.mark.parametrize(
    "text", ["", "korrekturrunden = 1\n"], ids=["leer", "ohne_daten"]
)
def test_config_ohne_daten_ist_ein_sichtbarer_fehler(
    tmp_path, monkeypatch, text
):
    config = _config_lesen(tmp_path, monkeypatch, text)

    with pytest.raises(StartFehler) as fehler:
        orte_lesen()

    assert str(fehler.value) == f"{config}: daten: fehlt"


def test_ohne_sprachen_in_config_gelten_die_mitgelieferten_formen(
    tmp_path, monkeypatch
):
    _config_lesen(tmp_path, monkeypatch, f'daten = "{tmp_path}"\n')

    assert orte_lesen().sprachen == SPRACHEN
    assert set(SPRACHEN) == {"de", "en"}
    assert SPRACHEN["en"]["datum"] == "{tag} {monat} {jahr}"


def test_eintrag_der_config_ersetzt_die_mitgelieferte_sprache_ganz(
    tmp_path, monkeypatch
):
    monate = ", ".join(f'"m{n}"' for n in range(12))
    _config_lesen(
        tmp_path, monkeypatch,
        f'daten = "{tmp_path}"\n[sprachen.en]\nmonate = [{monate}]\n'
        'datum = "{monat}/{jahr}"\n[sprachen.fr]\nmonate = '
        f'[{monate}]\ndatum = "{{tag}} {{monat}}"\n',
    )

    orte = orte_lesen()

    assert orte.sprachen["de"] == SPRACHEN["de"]
    assert orte.sprachen["en"] == {
        "monate": [f"m{n}" for n in range(12)], "datum": "{monat}/{jahr}",
    }
    assert set(orte.sprachen) == {"de", "en", "fr"}


def test_fehlerhafte_mitgelieferte_datei_nennt_datei_und_feldpfad(
    tmp_path, monkeypatch
):
    _config_lesen(tmp_path, monkeypatch, f'daten = "{tmp_path}"\n')
    kaputt = tmp_path / "sprachen.toml"
    kaputt.write_text(
        '[sprachen.de]\nmonate = ["a"]\ndatum = "{tag}"\n', "utf-8"
    )
    monkeypatch.setattr(sprachen, "DATEI", kaputt)

    with pytest.raises(StartFehler) as fehler:
        orte_lesen()

    assert str(fehler.value).startswith(f"{kaputt}: ")
    assert "sprachen.de.monate" in str(fehler.value)


@pytest.mark.parametrize("wert", ["-1", "1.5", '"1"'])
def test_invalid_reader_rounds_name_file_and_field(tmp_path, monkeypatch, wert):
    config = _config_lesen(
        tmp_path, monkeypatch,
        f'daten = "{tmp_path}"\nreader_rounds = {wert}\n',
    )

    with pytest.raises(StartFehler) as fehler:
        orte_lesen()

    assert str(fehler.value) == (
        f"{config}: reader_rounds: ganze Zahl ab 0 erwartet"
    )


@pytest.mark.parametrize(("zeile", "erwartet"), [
    ("", 1), ("reader_rounds = 0\n", 0), ("reader_rounds = 3\n", 3),
])
def test_reader_rounds_from_config_default_one(
    tmp_path, monkeypatch, zeile, erwartet,
):
    _config_lesen(tmp_path, monkeypatch, f'daten = "{tmp_path}"\n{zeile}')

    assert orte_lesen().reader_rounds == erwartet


def test_quellen_nennen_ordner_ohne_pruefung_ihres_daseins(
    tmp_path, monkeypatch,
):
    # Ob der Ordner da ist, prüft erst untersuchen; start braucht ihn nicht.
    _config_lesen(
        tmp_path, monkeypatch,
        f'daten = "{tmp_path}"\n[quellen]\nprojekt = "/nicht/da"\n',
    )

    assert orte_lesen().quellen == {"projekt": Path("/nicht/da")}


def test_relativer_quellordner_nennt_feldpfad_ohne_wert(tmp_path, monkeypatch):
    _config_lesen(
        tmp_path, monkeypatch,
        f'daten = "{tmp_path}"\n[quellen]\nprojekt = "geheim/ordner"\n',
    )

    with pytest.raises(
        StartFehler, match="quellen.projekt: absoluter Pfad erwartet",
    ) as fehler:
        orte_lesen()

    assert "geheim" not in str(fehler.value)
