"""``--sprache`` bei start: Sprache der Bewerbung in eingabe/bewerbung.json."""

import json

import pytest
from test_start import Anwender


def _bewerbung(anwender, nummer="0001"):
    pfad = anwender.daten / "bewerbungen" / nummer / "eingabe"
    return json.loads((pfad / "bewerbung.json").read_text("utf-8"))


def test_mit_sprache_steht_sie_in_der_bewerbung(tmp_path):
    anwender = Anwender(tmp_path)

    ergebnis = anwender.starte("--titel", "Mit", "--sprache", "en")

    assert ergebnis.returncode == 0, ergebnis.stderr
    assert _bewerbung(anwender) == {"titel": "Mit", "sprache": "en"}


def test_ohne_sprache_fehlt_das_feld(tmp_path):
    anwender = Anwender(tmp_path)

    ergebnis = anwender.starte("--titel", "Ohne")

    assert ergebnis.returncode == 0, ergebnis.stderr
    assert _bewerbung(anwender) == {"titel": "Ohne"}


def test_sprache_mit_eigener_datumsform_aus_der_config(tmp_path):
    anwender = Anwender(tmp_path)
    monate = ", ".join(f'"m{n}"' for n in range(12))
    config = (anwender.config / "config.toml").read_text("utf-8")
    anwender.schreibe(
        "config.toml",
        f'{config}\n[sprachen.fr]\nmonate = [{monate}]\ndatum = "{{tag}}"\n',
    )

    ergebnis = anwender.starte("--sprache", "fr")

    assert ergebnis.returncode == 0, ergebnis.stderr
    assert _bewerbung(anwender)["sprache"] == "fr"


def test_sprache_ohne_datumsform_bricht_vor_dem_anlegen_ab(tmp_path):
    anwender = Anwender(tmp_path)
    vorher = anwender.stand(anwender.wurzel)

    ergebnis = anwender.starte("--sprache", "fr")

    assert ergebnis.returncode == 1
    assert "--sprache fr: keine Datumsform" in ergebnis.stderr
    assert "[sprachen.fr]" in ergebnis.stderr
    assert "Traceback" not in ergebnis.stderr
    assert anwender.stand(anwender.wurzel) == vorher


@pytest.mark.parametrize("sprache", ["DE", "deu", "d", "d1", ""])
def test_sprache_aus_falscher_form_bricht_vor_dem_anlegen_ab(
    tmp_path, sprache
):
    anwender = Anwender(tmp_path)
    vorher = anwender.stand(anwender.wurzel)

    ergebnis = anwender.starte("--sprache", sprache)

    assert ergebnis.returncode == 1
    assert "--sprache" in ergebnis.stderr
    assert "zwei Kleinbuchstaben" in ergebnis.stderr
    assert "Traceback" not in ergebnis.stderr
    assert anwender.stand(anwender.wurzel) == vorher
