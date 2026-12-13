"""Der Befehl revise: eine frühere Bewerbung mit Hinweis überarbeiten."""

import json
import shutil
import subprocess
import sys

import pytest
import yaml
from test_start import WURZEL, Anwender

HINWEIS = "Anschreiben kürzer, drei Absätze."


@pytest.fixture
def frueher(tmp_path):
    """Anwender mit Bewerbung 0001, die an der Freigabe wartet."""
    anwender = Anwender(tmp_path)
    erster = anwender.starte("--titel", "Erste")
    assert erster.returncode == 0, erster.stderr
    return anwender


def _stand_alt(anwender):
    return anwender.stand(
        anwender.daten / "bewerbungen" / "0001",
        anwender.daten / "laeufe" / "0001",
    )


def _status(ergebnis):
    return json.loads(ergebnis.stdout[ergebnis.stdout.index("\n{"):])


def _zeile(text, name):
    return next(
        z for z in text.splitlines() if z.startswith(f"{name}: ")
    )


def _eingabe(anwender, nummer):
    return anwender.daten / "bewerbungen" / nummer / "eingabe"


def _record(anwender, nummer):
    pfad = anwender.daten / "laeufe" / nummer / "record.json"
    return json.loads(pfad.read_text("utf-8"))


def _revise(anwender, nummer="0001", hinweis=HINWEIS, *argumente):
    return anwender.rufe("revise", nummer, "--hinweis", hinweis, *argumente)


def test_revise_legt_neue_nummer_an_und_haelt_an_der_freigabe(frueher):
    ergebnis = _revise(frueher)

    assert ergebnis.returncode == 0, ergebnis.stderr
    assert _zeile(ergebnis.stdout, "Überarbeitet") == "Überarbeitet: 0001"
    assert _zeile(ergebnis.stdout, "Bewerbung") == "Bewerbung: 0002 Erste"
    status = _status(ergebnis)
    assert (status["status"], status["state"]) == (
        "awaiting_input", "freigabe",
    )
    neu = _eingabe(frueher, "0002")
    previous = json.loads((neu / "previous.json").read_text("utf-8"))
    assert previous["hinweis"] == HINWEIS
    assert previous["bogen"] == "anschreiben"
    alt = _record(frueher, "0001")["data"]
    assert {n: previous[n] for n in previous if n != "hinweis"} == {
        n: alt[n] for n in ("vorschlag", "bogen", "lebenslauf", "plaetze",
                            "email")
    }
    arbeit = frueher.daten / "bewerbungen" / "0002"
    assert (arbeit / "stelle.md").read_bytes() == frueher.stelle.read_bytes()
    hinweise = yaml.safe_load(
        (arbeit / "ausgabe" / "hinweise.yaml").read_text("utf-8")
    )
    assert hinweise == [HINWEIS]


def test_revise_laesst_die_fruehere_bewerbung_unveraendert(frueher):
    vorher = _stand_alt(frueher)

    ergebnis = _revise(frueher, hinweis="Noch kürzer.")

    assert ergebnis.returncode == 0, ergebnis.stderr
    assert _stand_alt(frueher) == vorher
    assert vorher


def _kopie_des_pakets(ziel):
    """Das Paket ohne Tests und Git, mit eigener Ablaufdatei."""
    shutil.copytree(
        WURZEL, ziel, ignore=shutil.ignore_patterns(
            ".git", "tests", "__pycache__", ".ruff_cache", ".pytest_cache",
        ),
    )


def test_revise_geht_auch_nach_geaenderter_ablaufdatei(tmp_path):
    paket = tmp_path / "paket"
    _kopie_des_pakets(paket)
    (tmp_path / "anwender").mkdir()
    anwender = Anwender(tmp_path / "anwender")
    assert anwender.starte().returncode == 0
    vorher = _stand_alt(anwender)
    ablauf = paket / "bewerbung.toml"
    ablauf.write_text(
        ablauf.read_text("utf-8").replace(
            "maxItems = 5", "maxItems = 6", 1,
        ),
        "utf-8",
    )
    assert ablauf.read_bytes() != (WURZEL / "bewerbung.toml").read_bytes()

    ergebnis = subprocess.run(
        [sys.executable, "-m", "bewerbung", "revise", "0001",
         "--hinweis", HINWEIS],
        cwd=paket, env=anwender.env, capture_output=True, text=True,
        check=False, timeout=180,
    )

    assert ergebnis.returncode == 0, ergebnis.stderr
    assert _status(ergebnis)["state"] == "freigabe"
    assert _stand_alt(anwender) == vorher
    assert (
        _record(anwender, "0002")["digest"]
        != _record(anwender, "0001")["digest"]
    )


def test_seither_geaenderte_daten_gelten_im_neuen_lauf(tmp_path):
    anwender = Anwender(tmp_path)
    assert anwender.starte().returncode == 0
    lebenslauf = anwender.daten / "lebenslauf.yaml"
    lebenslauf.write_text(
        lebenslauf.read_text("utf-8").replace("Radfahren", "Schach"), "utf-8"
    )
    confirmed = anwender.daten / "confirmed"
    confirmed.mkdir()
    (confirmed / "0007.yaml").write_text(
        yaml.safe_dump([{"text": "Alt."}]), "utf-8"
    )

    ergebnis = _revise(anwender)

    assert ergebnis.returncode == 0, ergebnis.stderr
    neu = anwender.daten / "bewerbungen" / "0002"
    assert "Schach" in (neu / "lebenslauf.yaml").read_text("utf-8")
    assert "Schach" in (neu / "ausgabe" / "lebenslauf.yaml").read_text("utf-8")
    assert (neu / "eingabe" / "confirmed" / "0007.yaml").is_file()
    alt = anwender.daten / "bewerbungen" / "0001"
    assert "Radfahren" in (alt / "lebenslauf.yaml").read_text("utf-8")
    assert not (alt / "eingabe" / "confirmed").exists()


def _ohne_record(anwender):
    (anwender.daten / "laeufe" / "0001" / "record.json").unlink()


def _record_aendern(aendern):
    def tun(anwender):
        pfad = anwender.daten / "laeufe" / "0001" / "record.json"
        record = json.loads(pfad.read_text("utf-8"))
        aendern(record)
        pfad.write_text(json.dumps(record), "utf-8")
    return tun


def _ohne_feld(name):
    return _record_aendern(lambda record: record["data"].pop(name))


def _ohne_data(anwender):
    _record_aendern(lambda record: record.pop("data"))(anwender)


def _ohne_anschreiben(anwender):
    _record_aendern(lambda record: record["data"].update(bogen=None))(anwender)


def _kein_json(anwender):
    pfad = anwender.daten / "laeufe" / "0001" / "record.json"
    pfad.write_text("{", "utf-8")


def _ohne_stelle(anwender):
    (anwender.daten / "bewerbungen" / "0001" / "stelle.md").unlink()


FEHLER = [
    ("0009", HINWEIS, None, "Bewerbung 0009 gibt es nicht"),
    ("1", HINWEIS, None, "erwartet wie 0001"),
    ("0001", HINWEIS, _ohne_record, "record.json fehlt"),
    ("0001", HINWEIS, _kein_json, "kein gültiges JSON"),
    ("0001", HINWEIS, _ohne_data, "data: fehlt"),
    ("0001", HINWEIS, _ohne_feld("plaetze"), "data.plaetze: fehlt"),
    ("0001", HINWEIS, _ohne_anschreiben, "bogen: Bogen erwartet"),
    ("0001", HINWEIS, _ohne_stelle, "stelle.md"),
    ("0001", "  ", None, "--hinweis ist leer"),
    ("0001", "x" * 2001, None, "hinweis: nicht leerer Text"),
]


@pytest.mark.parametrize(
    ("nummer", "hinweis", "aendern", "genannt"), FEHLER,
    ids=[f[3] for f in FEHLER],
)
def test_fehler_vor_dem_anlegen(tmp_path, nummer, hinweis, aendern, genannt):
    anwender = Anwender(tmp_path)
    assert anwender.starte().returncode == 0
    if aendern is not None:
        aendern(anwender)
    vorher = anwender.stand(anwender.wurzel)

    ergebnis = _revise(anwender, nummer, hinweis)

    assert ergebnis.returncode == 1
    assert genannt in ergebnis.stderr
    assert "Traceback" not in ergebnis.stderr
    assert "x" * 50 not in ergebnis.stderr
    assert anwender.stand(anwender.wurzel) == vorher


def test_hinweis_ist_pflicht(frueher):
    ergebnis = frueher.rufe("revise", "0001")

    assert ergebnis.returncode == 2
    assert "--hinweis" in ergebnis.stderr
