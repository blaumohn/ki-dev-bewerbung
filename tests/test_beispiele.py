"""Die Beispiele haben den Aufbau der Karriere-Vorlage."""

import json
import tomllib
from pathlib import Path

import pytest
import yaml

from bewerbung.daten import BEISPIELSCHEMA
from bewerbung_ops.schema import pruefer

BEISPIELE = Path(__file__).resolve().parent.parent / "beispiele"
SCHEMAS = BEISPIELE / "schemas"
FASSUNGEN = sorted(
    [
        *(BEISPIELE / "fall").glob("*.yaml"),
        *(BEISPIELE / "mehrere" / "lebenslauf").glob("*.yaml"),
    ]
)


def _pruefer(datei):
    dateien = {
        p.name: json.loads(p.read_text("utf-8"))
        for p in SCHEMAS.glob("*.json")
    }
    return pruefer({"datei": datei, "dateien": dateien})


def _fehler(datei, pfad):
    daten = yaml.safe_load(pfad.read_text("utf-8"))
    return [f.message for f in _pruefer(datei).iter_errors(daten)]


def test_beide_beispielordner_haben_fassungen():
    namen = [str(p.relative_to(BEISPIELE)) for p in FASSUNGEN]
    assert namen == [
        "fall/lebenslauf.yaml",
        "mehrere/lebenslauf/test.yaml",
        "mehrere/lebenslauf/web.yaml",
    ]


@pytest.mark.parametrize("pfad", FASSUNGEN, ids=lambda p: p.parent.name)
def test_fassung_gilt_nach_lebenslauf_schema(pfad):
    assert _fehler("lebenslauf.schema.json", pfad) == []


def test_kontaktdatei_gilt_nach_kontaktdaten_schema():
    pfad = BEISPIELE / "kontakt.yaml"
    assert _fehler("kontaktdaten.schema.json", pfad) == []
    assert set(yaml.safe_load(pfad.read_text("utf-8"))) == {
        "name", "ort", "email", "telefon", "linkedin",
    }


def _schluessel(wert):
    if isinstance(wert, dict):
        for schluessel, inhalt in wert.items():
            yield schluessel
            yield from _schluessel(inhalt)
    elif isinstance(wert, list):
        for inhalt in wert:
            yield from _schluessel(inhalt)


@pytest.mark.parametrize(
    "pfad", sorted(BEISPIELE.rglob("*.yaml")),
    ids=lambda p: str(p.relative_to(BEISPIELE)),
)
def test_keine_beispieldatei_hat_den_schluessel_kontakt(pfad):
    daten = yaml.safe_load(pfad.read_text("utf-8"))
    assert "kontakt" not in set(_schluessel(daten))


def test_lebenslauf_der_beispiele_ohne_kontaktplatzhalter():
    for pfad in FASSUNGEN:
        assert "{{" not in pfad.read_text("utf-8")


def test_beispielschema_ist_das_der_karriere_vorlage():
    assert BEISPIELSCHEMA == SCHEMAS / "lebenslauf.schema.json"
    assert BEISPIELSCHEMA.is_file()


def test_muster_profil_hat_sieben_rollen_mit_kommentar(tmp_path):
    from ki_dev.runner.profile import load_profile

    from bewerbung import start

    text = (BEISPIELE / "profil.toml").read_text("utf-8")
    rollen = (
        "auswaehler", "schreiber", "pruefer", "korrektor", "letter_checker",
        "blind_reader", "uebersetzer",
    )
    for rolle in rollen:
        davor = text.partition(f"\n[{rolle}]\n")[0].rpartition("\n\n")[2]
        assert davor.startswith("# "), rolle
        assert "sieht" in davor, rolle
    assert "teuer" in text
    assert "günstig" in text
    ziel = tmp_path / "profil.toml"
    ziel.write_text(start._profil(text, tmp_path, tmp_path, "0001"), "utf-8")
    profil = load_profile(ziel)
    assert set(rollen) <= set(tomllib.loads(text))
    assert profil.container == {}
    # Eine Runde ohne Befund (5), die Vorabfragen (1), eine Korrekturrunde
    # (2), eine des Lesers (4), ein Hinweis (5) und zwei Fehlschläge (je 1).
    limit = tomllib.loads(text)["limits"]["max_agent_calls"]
    assert limit == 5 + 1 + 2 + 4 + 5 + 2
    assert "17 + 2 = 19" in text
