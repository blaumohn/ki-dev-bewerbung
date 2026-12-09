"""Bestätigte Angaben früherer Bewerbungen: kopieren, einlesen, als belegt zeigen."""

import json
import shutil

import pytest
import yaml
from ablauf_beispiele import ERSTER_BRIEF, _ersetzung
from ablauf_hilfen import (
    KORREKTUR_TEXT,
    OHNE_BEFUND,
    PRUEFER_TEXT,
    SCHREIBER_TEXT,
    _brief,
    _unsupported,
)
from test_confirmation import BLOCK, GEHEIM, UNBELEGT, _answer, _ask, _entries
from test_start import FALL, anwender  # noqa: F401  (Fixture)

from bewerbung.daten import StartFehler, eingaben_kopieren, eingaben_pruefen


# Lauf mit fall.starte
def _eingelesen(fall, name="0007.yaml", inhalt=None):
    """Eine Datei früherer Bewerbungen, wie der Startbefehl sie kopiert."""
    ordner = fall.ordner / "eingabe" / "confirmed"
    ordner.mkdir(parents=True, exist_ok=True)
    inhalt = [{"text": "Alt."}] if inhalt is None else inhalt
    (ordner / name).write_text(yaml.safe_dump(inhalt), "utf-8")


def test_eingelesene_angaben_sehen_alle_rollen(fall):
    _eingelesen(fall)
    angabe = f"{BLOCK}\n\n    Alt."
    zusatz = {"ziel": "brief", "befund": "Satz zwei ist zu lang."}

    status = _ask(
        fall, OHNE_BEFUND, aussagen=[], befunde=(zusatz,),
        schreiber=(_brief(ERSTER_BRIEF),
                   _ersetzung(("Ich mag Python.", "Ich mag Dienste."))),
    )

    assert status["state"] == "freigabe"
    assert all(
        angabe in text
        for rolle in (PRUEFER_TEXT, SCHREIBER_TEXT, KORREKTUR_TEXT)
        for text in fall.uebergaben(rolle)
    )
    assert angabe in fall.uebergaben()[0]
    assert not fall.confirmed_file.exists()


def test_ohne_ordner_confirmed_laeuft_wie_bisher(fall):
    assert not (fall.ordner / "eingabe" / "confirmed").exists()

    status = _ask(fall, aussagen=[])

    assert status["state"] == "freigabe"
    assert all(BLOCK not in t for t in fall.uebergaben(PRUEFER_TEXT))


def test_eingelesene_und_neue_angaben_zusammen(fall):
    _eingelesen(fall, "0002.yaml", [{"text": "Zweit."}, {"text": "Alt."}])
    _eingelesen(fall, "0001.yaml", [{"text": "Alt."}])
    zusatz = {"ziel": "brief", "befund": "Satz zwei ist zu lang."}
    _ask(
        fall, OHNE_BEFUND, aussagen=[_unsupported("brief", UNBELEGT)],
        befunde=(zusatz,),
        schreiber=(_brief(ERSTER_BRIEF),
                   _ersetzung(("Ich mag Python.", "Ich mag Dienste."))),
    )

    assert _answer(fall, [1])["state"] == "freigabe"

    # Nach Dateinamen sortiert, jeder Text einmal, dann die neue Angabe.
    angaben = f"{BLOCK}\n\n    Alt.\n\n    Zweit.\n\n    {UNBELEGT}"
    assert angaben in fall.uebergaben(PRUEFER_TEXT)[1]
    assert angaben in fall.uebergaben(KORREKTUR_TEXT)[0]
    assert _entries(fall) == [{"text": UNBELEGT}]


@pytest.mark.parametrize(
    ("inhalt", "feldpfad"),
    [
        ([{"text": ""}], "confirmed.0.text"),
        ([{"txt": GEHEIM}], "confirmed.0.text: fehlt"),
        ([{"text": GEHEIM, "extra": 1}], "confirmed.0.extra: unbekanntes Feld"),
        ({"text": GEHEIM}, "confirmed: Liste erwartet"),
    ],
)
def test_ungueltige_eingelesene_datei_haelt_vor_der_ki(fall, inhalt, feldpfad):
    _eingelesen(fall, "0003.yaml", inhalt)

    status = _ask(fall)

    meldung = json.dumps(status, ensure_ascii=False)
    assert status["status"] != "awaiting_input"
    assert status["usage"]["calls"] == 0
    assert "eingabe/confirmed/0003.yaml" in meldung
    assert feldpfad in meldung
    assert GEHEIM not in meldung


def test_eingelesene_datei_ohne_yaml_haelt_vor_der_ki(fall):
    ordner = fall.ordner / "eingabe" / "confirmed"
    ordner.mkdir(parents=True)
    (ordner / "0003.yaml").write_text(f"text: [{GEHEIM}\n", "utf-8")

    status = _ask(fall)

    meldung = json.dumps(status, ensure_ascii=False)
    assert status["usage"]["calls"] == 0
    assert "eingabe/confirmed/0003.yaml ist kein gültiges YAML" in meldung
    assert GEHEIM not in meldung


# Startbefehl
def _fall_ohne_confirmed(tmp_path):
    daten, ziel = tmp_path / "daten", tmp_path / "ziel"
    daten.mkdir()
    ziel.mkdir()
    for name in ("lebenslauf.yaml", "anschreiben.md"):
        shutil.copyfile(FALL / name, daten / name)
    stelle = tmp_path / "s.txt"
    stelle.write_text("S", "utf-8")
    return daten, ziel, stelle


def test_confirmed_dateien_werden_unter_eingabe_kopiert(tmp_path):
    daten, ziel, stelle = _fall_ohne_confirmed(tmp_path)
    (daten / "confirmed").mkdir()
    (daten / "confirmed" / "0002.yaml").write_bytes(b"- text:  B # x\n")
    (daten / "confirmed" / "0001.yaml").write_bytes(b"- text: A\n")
    (daten / "confirmed" / "notiz.txt").write_text("keine", "utf-8")

    eingaben_kopieren(eingaben_pruefen(stelle, daten), ziel)

    kopiert = ziel / "eingabe" / "confirmed"
    assert sorted(p.name for p in kopiert.iterdir()) == [
        "0001.yaml", "0002.yaml",
    ]
    assert (kopiert / "0002.yaml").read_bytes() == b"- text:  B # x\n"


def test_ohne_confirmed_wird_nichts_kopiert(tmp_path):
    daten, ziel, stelle = _fall_ohne_confirmed(tmp_path)

    eingaben_kopieren(eingaben_pruefen(stelle, daten), ziel)

    assert not (ziel / "eingabe").exists()


def test_confirmed_link_bricht_ab(tmp_path):
    daten, _, stelle = _fall_ohne_confirmed(tmp_path)
    (daten / "confirmed").mkdir()
    echt = tmp_path / "echt.yaml"
    echt.write_text("- text: A\n", "utf-8")
    (daten / "confirmed" / "0001.yaml").symlink_to(echt)

    with pytest.raises(StartFehler, match="0001.yaml ist ein symbolischer"):
        eingaben_pruefen(stelle, daten)


def test_confirmed_ordner_als_link_bricht_ab(tmp_path):
    daten, _, stelle = _fall_ohne_confirmed(tmp_path)
    (tmp_path / "echt").mkdir()
    (daten / "confirmed").symlink_to(tmp_path / "echt")

    with pytest.raises(StartFehler, match="confirmed ist ein symbolischer"):
        eingaben_pruefen(stelle, daten)


def test_start_kopiert_confirmed_in_den_arbeitsordner(anwender):  # noqa: F811
    (anwender.daten / "confirmed").mkdir()
    (anwender.daten / "confirmed" / "0007.yaml").write_text(
        "- text: Alt.\n", "utf-8"
    )

    ergebnis = anwender.starte()

    assert ergebnis.returncode == 0, ergebnis.stderr
    kopie = anwender.daten / "bewerbungen/0001/eingabe/confirmed/0007.yaml"
    assert kopie.read_text("utf-8") == "- text: Alt.\n"


def test_start_mit_confirmed_link_legt_nichts_an(anwender):  # noqa: F811
    (anwender.daten / "confirmed").mkdir()
    echt = anwender.wurzel / "echt.yaml"
    echt.write_text("- text: Alt.\n", "utf-8")
    (anwender.daten / "confirmed" / "0007.yaml").symlink_to(echt)
    vorher = anwender.stand()

    ergebnis = anwender.starte()

    assert ergebnis.returncode == 1
    assert "0007.yaml ist ein symbolischer Link" in ergebnis.stderr
    assert "Traceback" not in ergebnis.stderr
    for ordner in ("bewerbungen", "basis", "profile", "laeufe"):
        assert not (anwender.daten / ordner).exists(), ordner
    assert anwender.stand() == vorher
