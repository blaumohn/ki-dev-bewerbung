"""Der Befehl revise: eine frühere Bewerbung mit Hinweis überarbeiten."""

import json
import shutil
import subprocess
import sys

import pytest
import yaml
from test_start import WURZEL, Anwender
from vorab_hilfen import mit_vorab

HINWEIS = "Anschreiben kürzer, drei Absätze."


@pytest.fixture
def frueher(tmp_path):
    """Anwender mit Bewerbung 0001, die an der Freigabe wartet."""
    anwender = Anwender(tmp_path)
    erster = anwender.starte("--titel", "Erste", "--sprache", "de")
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
    assert previous["sprache"] == "de"
    assert {
        n: previous[n] for n in previous if n not in ("hinweis", "sprache")
    } == {
        n: alt[n] for n in ("vorschlag", "bogen", "lebenslauf", "plaetze",
                            "email", "pre_answers")
    }
    arbeit = frueher.daten / "bewerbungen" / "0002"
    assert (arbeit / "stelle.md").read_bytes() == frueher.stelle.read_bytes()
    hinweise = yaml.safe_load(
        (arbeit / "ausgabe" / "hinweise.yaml").read_text("utf-8")
    )
    assert hinweise == [HINWEIS]


def test_revise_mit_lebenslauf_ruft_zuerst_den_auswaehler(frueher):
    ergebnis = _revise(frueher, "0001", HINWEIS, "--lebenslauf")

    assert ergebnis.returncode == 0, ergebnis.stderr
    assert _status(ergebnis)["state"] == "freigabe"
    mit = _status(ergebnis)["usage"]["calls"]
    ohne = _status(_revise(frueher))["usage"]["calls"]
    assert mit == ohne + 1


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
    assert anwender.starte("--sprache", "de").returncode == 0
    vorher = _stand_alt(anwender)
    ablauf = paket / "bewerbung.toml"
    ablauf.write_text(
        ablauf.read_text("utf-8").replace(
            "maxItems = 5", "maxItems = 6", 1,
        ),
        "utf-8",
    )
    assert ablauf.read_bytes() != (WURZEL / "bewerbung.toml").read_bytes()

    befehl = ("revise", "0001", "--hinweis", HINWEIS)
    ergebnis = mit_vorab(anwender, befehl, lambda: subprocess.run(
        [sys.executable, "-m", "bewerbung", *befehl],
        cwd=paket, env=anwender.env, capture_output=True, text=True,
        check=False, timeout=180,
    ))

    assert ergebnis.returncode == 0, ergebnis.stderr
    assert _status(ergebnis)["state"] == "freigabe"
    assert _stand_alt(anwender) == vorher
    assert (
        _record(anwender, "0002")["digest"]
        != _record(anwender, "0001")["digest"]
    )


def test_seither_geaenderte_daten_gelten_im_neuen_lauf(tmp_path):
    anwender = Anwender(tmp_path)
    assert anwender.starte("--sprache", "de").returncode == 0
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
    assert "text: Alt." in (
        neu / "eingabe" / "aussagen" / "belegt.yaml"
    ).read_text("utf-8")
    assert not (neu / "eingabe" / "confirmed").exists()
    alt = anwender.daten / "bewerbungen" / "0001"
    assert "Radfahren" in (alt / "lebenslauf.yaml").read_text("utf-8")
    assert "Alt." not in (
        alt / "eingabe" / "aussagen" / "belegt.yaml"
    ).read_text("utf-8")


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


def _ohne_sprache(anwender):
    """Eine Bewerbung aus der Zeit vor der Sprache: weder Eingabe noch
    Datensatz nennen eine."""
    pfad = _eingabe(anwender, "0001") / "bewerbung.json"
    pfad.write_text(json.dumps({"titel": "Erste"}), "utf-8")
    _record_aendern(lambda record: record["data"].pop("sprache"))(anwender)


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
    ("0001", HINWEIS, _ohne_sprache, "gib sie mit --sprache XX an"),
]


@pytest.mark.parametrize(
    ("nummer", "hinweis", "aendern", "genannt"), FEHLER,
    ids=[f[3] for f in FEHLER],
)
def test_fehler_vor_dem_anlegen(tmp_path, nummer, hinweis, aendern, genannt):
    anwender = Anwender(tmp_path)
    assert anwender.starte("--sprache", "de").returncode == 0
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


def _previous_sprache(anwender, nummer):
    pfad = _eingabe(anwender, nummer) / "previous.json"
    return json.loads(pfad.read_text("utf-8"))["sprache"]


def _bewerbung_sprache(anwender, nummer):
    pfad = _eingabe(anwender, nummer) / "bewerbung.json"
    return json.loads(pfad.read_text("utf-8")).get("sprache")


def test_revise_uebernimmt_die_sprache_der_fruehen_bewerbung(tmp_path):
    anwender = Anwender(tmp_path)
    assert anwender.starte("--sprache", "en").returncode == 0

    ergebnis = _revise(anwender)

    assert ergebnis.returncode == 0, ergebnis.stderr
    assert _previous_sprache(anwender, "0002") == "en"
    assert _bewerbung_sprache(anwender, "0002") == "en"


def test_sprache_von_revise_geht_der_fruehen_bewerbung_vor(tmp_path):
    anwender = Anwender(tmp_path)
    assert anwender.starte("--sprache", "en").returncode == 0

    ergebnis = _revise(anwender, "0001", HINWEIS, "--sprache", "de")

    assert ergebnis.returncode == 0, ergebnis.stderr
    assert _previous_sprache(anwender, "0002") == "de"
    assert _bewerbung_sprache(anwender, "0002") == "de"


def test_revise_mit_sprache_laeuft_auch_ohne_fruehe_sprache(tmp_path):
    anwender = Anwender(tmp_path)
    assert anwender.starte().returncode == 0
    assert _bewerbung_sprache(anwender, "0001") is None

    ergebnis = _revise(anwender, "0001", HINWEIS, "--sprache", "en")

    assert ergebnis.returncode == 0, ergebnis.stderr
    assert _previous_sprache(anwender, "0002") == "en"


def test_revise_nimmt_die_sprache_aus_dem_datensatz_zuletzt(tmp_path):
    anwender = Anwender(tmp_path)
    assert anwender.starte().returncode == 0
    _record_aendern(lambda r: r["data"].update(sprache="en"))(anwender)

    ergebnis = _revise(anwender)

    assert ergebnis.returncode == 0, ergebnis.stderr
    assert _previous_sprache(anwender, "0002") == "en"


@pytest.mark.parametrize("sprache", ["fr", "EN"])
def test_revise_mit_ungueltiger_sprache_bricht_vor_dem_anlegen_ab(
    frueher, sprache
):
    vorher = frueher.stand(frueher.wurzel)

    ergebnis = _revise(frueher, "0001", HINWEIS, "--sprache", sprache)

    assert ergebnis.returncode == 1
    assert "--sprache" in ergebnis.stderr
    assert frueher.stand(frueher.wurzel) == vorher
