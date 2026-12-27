"""``bestaetigen``: Aussagen aus angaben/ nach Nummer bestätigen, ohne KI."""

import pytest
import yaml
from test_start import Anwender

ERSTE = {
    "text": "Er entwarf den Ablauf selbst.", "projekt": "Kiesel",
    "quelle": "/references/quellen/a.md Zeilen 3-4",
    "zitat": "Ich will den Ablauf als Daten.", "umfang": "grundentwurf",
}
# Erfundene Aussage; ihr Text darf nie in einer Meldung stehen.
GEHEIM = "Er nannte die Kontonummer 4711."
ZWEITE = {
    "text": GEHEIM, "projekt": "bewerbung", "quelle": "b.md Zeile 7",
    "zitat": "Prüf die Tests nochmal.", "umfang": "einzelbeispiel",
}


@pytest.fixture
def anwender(tmp_path):
    """Anwender mit einer erfundenen Untersuchung ``angaben/0001.yaml``."""
    anwender = Anwender(tmp_path)
    angaben = anwender.daten / "angaben"
    angaben.mkdir()
    (angaben / "0001.yaml").write_text(
        yaml.safe_dump([ERSTE, ZWEITE], allow_unicode=True), "utf-8",
    )
    return anwender


def _bestaetige(anwender, *argumente):
    return anwender.rufe("bestaetigen", "0001", *argumente)


def test_bestaetigte_aussage_gilt_in_der_naechsten_bewerbung(anwender):
    ergebnis = _bestaetige(anwender, "--confirmed", "1", "--rejected", "2")

    assert ergebnis.returncode == 0, ergebnis.stderr
    ziel = anwender.daten / "confirmed" / "untersuchung-0001.yaml"
    assert yaml.safe_load(ziel.read_text("utf-8")) == [ERSTE]
    antwort = anwender.daten / "angaben" / "0001-antwort.yaml"
    assert yaml.safe_load(antwort.read_text("utf-8")) == {
        "confirmed": [1], "rejected": [2],
    }
    assert str(ziel) in ergebnis.stdout
    assert GEHEIM not in ergebnis.stdout + ergebnis.stderr

    start = anwender.starte()

    assert start.returncode == 0, start.stderr
    aussagen = anwender.daten / "bewerbungen" / "0001" / "eingabe" / "aussagen"
    (belegt,) = yaml.safe_load((aussagen / "belegt.yaml").read_text("utf-8"))
    assert (belegt["text"], belegt["status"]) == (ERSTE["text"], "bestaetigt")
    # Die zweite ist abgelehnt.
    assert yaml.safe_load((aussagen / "offen.yaml").read_text("utf-8")) == []


def test_nichts_bestaetigt_schreibt_nur_die_antwort(anwender):
    ergebnis = _bestaetige(anwender, "--rejected", "1,2")

    assert ergebnis.returncode == 0, ergebnis.stderr
    assert not (anwender.daten / "confirmed").exists()
    antwort = anwender.daten / "angaben" / "0001-antwort.yaml"
    assert yaml.safe_load(antwort.read_text("utf-8")) == {
        "confirmed": [], "rejected": [1, 2],
    }


@pytest.mark.parametrize(("argumente", "meldung"), [
    (("--confirmed", "1"), "Die Nummer 2 fehlt"),
    (("--confirmed", "1,1", "--rejected", "2"), "Die Nummer 1 steht mehrfach"),
    (("--confirmed", "1,2", "--rejected", "2"),
     "Die Nummer 2 steht in --confirmed und in --rejected"),
    (("--confirmed", "1", "--rejected", "2,3"), "Die Nummer 3 gibt es nicht"),
])
def test_ungueltige_nummern_schreiben_nichts(anwender, argumente, meldung):
    vorher = anwender.stand()

    ergebnis = _bestaetige(anwender, *argumente)

    assert ergebnis.returncode == 1
    assert meldung in ergebnis.stderr
    assert GEHEIM not in ergebnis.stdout + ergebnis.stderr
    assert anwender.stand() == vorher


def test_zweiter_aufruf_nennt_die_antwortdatei(anwender):
    erster = _bestaetige(anwender, "--confirmed", "1", "--rejected", "2")
    assert erster.returncode == 0, erster.stderr
    vorher = anwender.stand()

    zweiter = _bestaetige(anwender, "--confirmed", "1,2")

    assert zweiter.returncode == 1
    antwort = anwender.daten / "angaben" / "0001-antwort.yaml"
    assert str(antwort) in zweiter.stderr
    assert anwender.stand() == vorher


def test_ohne_untersuchung_haelt_mit_dem_pfad(anwender):
    vorher = anwender.stand()

    ergebnis = anwender.rufe("bestaetigen", "0002", "--confirmed", "1")

    assert ergebnis.returncode == 1
    assert str(anwender.daten / "angaben" / "0002.yaml") in ergebnis.stderr
    assert anwender.stand() == vorher


def test_ungueltige_untersuchung_nennt_den_feldpfad(anwender):
    datei = anwender.daten / "angaben" / "0001.yaml"
    datei.write_text(
        yaml.safe_dump([{**ZWEITE, "umfang": "riesig"}], allow_unicode=True),
        "utf-8",
    )
    vorher = anwender.stand()

    ergebnis = _bestaetige(anwender, "--confirmed", "1")

    assert ergebnis.returncode == 1
    assert "angaben.0.umfang" in ergebnis.stderr
    assert GEHEIM not in ergebnis.stderr
    assert anwender.stand() == vorher


def test_nnnn_ohne_vier_ziffern_haelt(anwender):
    vorher = anwender.stand()

    ergebnis = anwender.rufe("bestaetigen", "../x", "--confirmed", "1")

    assert ergebnis.returncode == 1
    assert "keine vierstellige Nummer" in ergebnis.stderr
    assert anwender.stand() == vorher


def test_gleicher_text_wird_je_nummer_gemeldet_und_nicht_abgelegt(anwender):
    (anwender.daten / "angaben" / "0001.yaml").write_text(yaml.safe_dump(
        [ERSTE, {**ERSTE, "projekt": "anderes"}, ZWEITE], allow_unicode=True,
    ), "utf-8")
    frueher = anwender.daten / "confirmed" / "0003.yaml"
    frueher.parent.mkdir()
    frueher.write_text(yaml.safe_dump([{"text": GEHEIM}], allow_unicode=True))

    ergebnis = _bestaetige(anwender, "--confirmed", "1,2,3")

    assert ergebnis.returncode == 0, ergebnis.stderr
    ziel = anwender.daten / "confirmed" / "untersuchung-0001.yaml"
    assert yaml.safe_load(ziel.read_text("utf-8")) == [ERSTE]
    for nummer in (2, 3):
        assert (f"Nummer {nummer}: gleicher Text schon bestätigt, nicht "
                "abgelegt") in ergebnis.stdout
    assert f"Bestätigt und abgelegt (1): {ziel}" in ergebnis.stdout
    assert "Bestätigt, nicht abgelegt (2)" in ergebnis.stdout
    assert GEHEIM not in ergebnis.stdout + ergebnis.stderr
    antwort = anwender.daten / "angaben" / "0001-antwort.yaml"
    assert yaml.safe_load(antwort.read_text("utf-8")) == {
        "confirmed": [1, 2, 3], "rejected": [],
    }


def test_ungueltige_frueher_bestaetigte_schreiben_nichts(anwender):
    frueher = anwender.daten / "confirmed" / "0003.yaml"
    frueher.parent.mkdir()
    frueher.write_text("- {text: ''}\n")
    vorher = anwender.stand()

    ergebnis = _bestaetige(anwender, "--confirmed", "1", "--rejected", "2")

    assert ergebnis.returncode == 1
    assert f"{frueher}: confirmed.0.text" in ergebnis.stderr
    assert anwender.stand() == vorher
