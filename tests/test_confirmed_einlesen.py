"""Bestätigte Aussagen der Ablage: in den Lauf legen, einlesen, als belegt zeigen."""

import json
import tomllib
from pathlib import Path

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
from blind_hilfen import BLIND_TEXT
from eingabe_hilfen import aussage
from test_confirmation import BLOCK, GEHEIM, UNBELEGT, _answer, _ask, _entries
from test_start import anwender  # noqa: F401  (Fixture)

ABLAUF = Path(__file__).resolve().parent.parent / "bewerbung.toml"


# Lauf mit fall.starte
def _eingelesen(fall, inhalt):
    """``belegt.yaml``, wie der Startbefehl sie aus der Ablage schreibt."""
    datei = fall.ordner / "eingabe" / "aussagen" / "belegt.yaml"
    datei.write_text(yaml.safe_dump(inhalt), "utf-8")


def _datei(fall):
    """Der Inhalt von ``belegt.yaml``, auf den die Übergaben verweisen."""
    datei = fall.ordner / "eingabe" / "aussagen" / "belegt.yaml"
    return yaml.safe_load(datei.read_text("utf-8"))


def _verweis(anzahl):
    """Anfang der Verweiszeile; dahinter steht die Zeichenzahl."""
    return f"- eingabe/aussagen/belegt.yaml ({anzahl} Angaben, "


def test_eingelesene_angaben_sehen_alle_rollen(fall):
    _eingelesen(fall, [aussage("Alt.")])
    verweis = _verweis(1)
    zusatz = {"ziel": "brief", "befund": "Satz zwei ist zu lang."}

    status = _ask(
        fall, OHNE_BEFUND, aussagen=[], befunde=(zusatz,),
        schreiber=(_brief(ERSTER_BRIEF),
                   _ersetzung(("Ich mag Python.", "Ich mag Dienste."))),
    )

    assert status["state"] == "freigabe"
    assert all(
        BLOCK in text and verweis in text and "Alt." not in text
        for rolle in (PRUEFER_TEXT, SCHREIBER_TEXT, KORREKTUR_TEXT)
        for text in fall.uebergaben(rolle)
    )
    assert verweis in fall.uebergaben()[0]
    assert _datei(fall) == [aussage("Alt.")]
    assert not fall.confirmed_file.exists()


MIT_FELDERN = {
    **aussage("Ich habe den Ablauf Kiesel entworfen."), "projekt": "Kiesel",
    "quellen": [
        {"titel": "Gespräch", "fundstelle": "transkript-0042",
         "zitat": "Wir nehmen einen Automaten."},
        {"titel": "Zweite Quelle"},
    ],
    "umfang": "grundentwurf",
}


def test_zusatzfelder_sehen_schreiber_und_pruefer_nicht_der_leser(fall):
    _eingelesen(fall, [MIT_FELDERN])

    status = _ask(fall, aussagen=[])

    assert status["state"] == "freigabe"
    assert _datei(fall) == [MIT_FELDERN]
    for rolle in (SCHREIBER_TEXT, PRUEFER_TEXT):
        uebergabe = fall.uebergaben(rolle)[0]
        assert _verweis(1) in uebergabe
        assert "- grundentwurf: eigener Grundentwurf" in uebergabe
        assert MIT_FELDERN["text"] not in uebergabe
        assert "transkript-0042" not in uebergabe
    leser = fall.uebergaben(BLIND_TEXT)
    assert leser
    for uebergabe in leser:
        assert "transkript-0042" not in uebergabe
        assert "eingabe/aussagen" not in uebergabe
        assert "grundentwurf" not in uebergabe


def test_ohne_bestaetigte_aussagen_fehlt_der_abschnitt(fall):
    status = _ask(fall, aussagen=[])

    assert status["state"] == "freigabe"
    assert all(BLOCK not in t for t in fall.uebergaben(PRUEFER_TEXT))


def test_eingelesene_und_neue_angaben_zusammen(fall):
    _eingelesen(fall, [aussage("Alt."), aussage("Zweit.", id="a2")])
    _ask(
        fall, OHNE_BEFUND, aussagen=[
            _unsupported("brief", UNBELEGT),
            _unsupported("brief", "Ich mag Python."),
        ],
        schreiber=(_brief(ERSTER_BRIEF),
                   _ersetzung(("Ich mag Python.", "Ich mag Dienste."))),
    )

    assert _answer(fall, [1], rejected=[2])["state"] == "freigabe"

    # Der Bestand als Verweis, die neue Angabe im Wortlaut.
    for uebergabe in (
        fall.uebergaben(PRUEFER_TEXT)[1], fall.uebergaben(KORREKTUR_TEXT)[0],
    ):
        _, _, angaben = uebergabe.partition(_verweis(2))
        assert angaben.partition("\n")[2].startswith(f"\n    {UNBELEGT}")
        assert "Zweit." not in uebergabe
    assert [a["text"] for a in _datei(fall)] == ["Alt.", "Zweit."]
    assert _entries(fall) == [{"text": UNBELEGT}]


@pytest.mark.parametrize(
    ("inhalt", "feldpfad"),
    [
        ([aussage("")], "aussagen.0.text"),
        ([{**aussage("A."), "extra": GEHEIM}],
         "aussagen.0.extra: unbekanntes Feld"),
        (aussage(GEHEIM), "aussagen: Liste erwartet"),
        ([aussage("A.", umfang=GEHEIM)], (
            "aussagen.0.umfang: einer von grundentwurf, "
            "wiederkehrende_rolle, einzelbeispiel erwartet"
        )),
        ([aussage(GEHEIM, status="offen")],
         "aussagen.0.status: bestaetigt erwartet"),
        ([aussage(GEHEIM, status="abgelehnt")],
         "aussagen.0.status: bestaetigt erwartet"),
    ],
)
def test_ungueltige_eingelesene_datei_haelt_vor_der_ki(fall, inhalt, feldpfad):
    _eingelesen(fall, inhalt)

    status = _ask(fall)

    meldung = json.dumps(status, ensure_ascii=False)
    assert status["status"] != "awaiting_input"
    assert status["usage"]["calls"] == 0
    assert "eingabe/aussagen/belegt.yaml" in meldung
    assert feldpfad in meldung
    assert GEHEIM not in meldung


def test_fehlende_datei_haelt_vor_der_ki_und_nennt_den_neuen_start(fall):
    (fall.ordner / "eingabe" / "aussagen" / "belegt.yaml").unlink()

    status = _ask(fall)

    meldung = json.dumps(status, ensure_ascii=False)
    assert status["usage"]["calls"] == 0
    assert "eingabe/aussagen/belegt.yaml fehlt" in meldung
    assert "mit start oder revise neu an" in meldung


# Startbefehl
def test_start_legt_bestaetigtes_ohne_eigenen_befehl_in_den_lauf(anwender):  # noqa: F811
    (anwender.daten / "confirmed").mkdir()
    (anwender.daten / "confirmed" / "0007.yaml").write_text(
        "- text: Alt.\n", "utf-8"
    )

    ergebnis = anwender.starte()

    assert ergebnis.returncode == 0, ergebnis.stderr
    eingabe = anwender.daten / "bewerbungen/0001/eingabe"
    (belegt,) = yaml.safe_load(
        (eingabe / "aussagen/belegt.yaml").read_text("utf-8")
    )
    assert (belegt["text"], belegt["status"]) == ("Alt.", "bestaetigt")
    assert belegt["quellen"] == [
        {"titel": "Eigene Angabe", "fundstelle": "confirmed/0007.yaml"},
    ]
    assert not (eingabe / "confirmed").exists()


def test_zusatzfelder_gehen_an_jede_rolle_mit_bestaetigten_angaben():
    ablauf = tomllib.loads(ABLAUF.read_text("utf-8"))
    mit, ohne = [], []
    for zustand in ablauf["state"]:
        for op in zustand.get("operation", []):
            if op.get("do") != "turn":
                continue
            bloecke = {eintrag["use"] for eintrag in op["context"]}
            ziel = mit if "confirmed_claims" in bloecke else ohne
            ziel.append((zustand["id"], set(op["input"])))

    assert len(mit) == 9
    assert all("confirmed_details" in eingaben for _, eingaben in mit)
    assert all("confirmed_details" not in eingaben for _, eingaben in ohne)
    assert "blind_read" in {name for name, _ in ohne}
