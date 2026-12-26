"""Befehl ``urteil`` als eigener Prozess: zeigen, bestätigen, ablehnen."""

from datetime import date

import pytest
from ablage_hilfen import Ablage

DEPLOY = {
    "art": "aussage", "id": "deploy", "text": "Baut Deploys.", "status": "offen",
    "umfang": "grundentwurf", "quellen": ["quelle:lob", "projekt:kiesel"],
}
LOB = {
    "art": "quelle", "id": "lob", "typ": "empfehlung", "titel": "Lob vom Team",
    "fundstelle": "brief.md:3", "zitat": "Sehr gute Deploys.",
}
LEITUNG = {
    "art": "aussage", "id": "leitung", "text": "Leitet ein Team.", "status": "offen",
}


@pytest.fixture
def ablage(tmp_path):
    return Ablage(tmp_path / "kiesel", {
        "aussagen/deploy.yaml": DEPLOY, "aussagen/leitung.yaml": LEITUNG,
        "quellen/lob.yaml": LOB, "confirmed/a.yaml": [{"text": "Baut Deploys."}],
    })


def _heute():
    return date.today().isoformat()  # noqa: DTZ011


def _geaendert(vorher, nachher):
    return {n for n in vorher.keys() | nachher if vorher.get(n) != nachher.get(n)}


def test_ohne_option_zeigt_text_status_quellen_und_zitate(ablage):
    vorher = ablage.stand()

    ausgabe = ablage.gut("urteil", "deploy")

    for zeile in ("Text: Baut Deploys.", "Status: offen", "Quelle: quelle:lob",
                  "  titel: Lob vom Team", "  fundstelle: brief.md:3",
                  "  zitat: Sehr gute Deploys.", "Quelle: projekt:kiesel"):
        assert f"\n{zeile}\n" in ausgabe
    assert ablage.stand() == vorher


@pytest.mark.parametrize(("option", "status"), [
    ("--bestaetigt", "bestaetigt"), ("--abgelehnt", "abgelehnt"),
])
def test_urteil_speichert_status_grund_und_datum(ablage, option, status):
    vorher = ablage.stand()

    ablage.gut("urteil", "deploy", option, "--grund", "Selbst nachgesehen.")

    urteil = {"grund": "Selbst nachgesehen.", "datum": _heute()}
    assert ablage.objekte("aussagen")["deploy"] == {
        **DEPLOY, "status": status, "urteil": urteil,
    }
    assert _geaendert(vorher, ablage.stand()) == {"aussagen/deploy.yaml"}
    assert (
        f"\nUrteil vom {_heute()}: Selbst nachgesehen.\n"
        in ablage.gut("urteil", "deploy")
    )


def test_neues_urteil_ersetzt_das_alte(ablage):
    ablage.gut("urteil", "deploy", "--bestaetigt", "--grund", "Erst so.")
    ablage.gut("urteil", "deploy", "--abgelehnt", "--grund", "Dann so.")

    deploy = ablage.objekte("aussagen")["deploy"]
    assert (deploy["status"], deploy["urteil"]["grund"]) == ("abgelehnt", "Dann so.")


def test_neuer_wortlaut_behaelt_die_kennung(ablage):
    ablage.gut(
        "urteil", "deploy", "--bestaetigt", "--grund", "Genauer.",
        "--text", "Baut Deploys in Python.",
    )

    deploy = ablage.objekte("aussagen")["deploy"]
    assert (deploy["id"], deploy["text"]) == ("deploy", "Baut Deploys in Python.")
    assert deploy["quellen"] == DEPLOY["quellen"]
    assert deploy["frueher"] == ["Baut Deploys."]
    assert "\nFrüher: Baut Deploys.\n" in ablage.gut("urteil", "deploy")


@pytest.mark.parametrize(("texte", "frueher"), [
    (["Zwei.", "Drei."], ["Baut Deploys.", "Zwei."]),
    (["Zwei.", "Baut Deploys."], ["Zwei."]),
    (["Baut  Deploys."], None),
])
def test_frueher_nennt_jeden_ersetzten_wortlaut(ablage, texte, frueher):
    for text in texte:
        ablage.gut("urteil", "deploy", "--bestaetigt", "--grund", "x", "--text", text)

    deploy = ablage.objekte("aussagen")["deploy"]
    assert (deploy["text"], deploy.get("frueher")) == (texte[-1], frueher)


@pytest.mark.parametrize(("argumente", "exitcode", "meldung"), [
    (["weg"], 1, "aussage:weg gibt es nicht"),
    (["weg", "--bestaetigt", "--grund", "x"], 1, "aussage:weg gibt es nicht"),
    (["../aussagen/deploy", "--abgelehnt", "--grund", "x"], 1,
     "aussage:../aussagen/deploy gibt es nicht"),
    (["deploy", "--bestaetigt"], 1, "braucht --grund"),
    (["deploy", "--abgelehnt", "--grund", " "], 1, "braucht --grund"),
    (["deploy", "--grund", "x"], 1, "nur mit --bestaetigt oder --abgelehnt"),
    (["deploy", "--text", "x"], 1, "nur mit --bestaetigt oder --abgelehnt"),
    (["deploy", "--bestaetigt", "--grund", "x", "--text", " "], 1, "--text ist leer"),
    (["deploy", "--bestaetigt", "--grund", "x", "--text", "Leitet  ein Team."], 1,
     "den Wortlaut hat schon aussage:leitung"),
    (["deploy", "--bestaetigt", "--abgelehnt", "--grund", "x"], 2, "--abgelehnt"),
])
def test_falsche_angaben_schreiben_nichts(ablage, argumente, exitcode, meldung):
    vorher = ablage.stand()

    ergebnis = ablage.rufe("urteil", *argumente)

    assert ergebnis.returncode == exitcode
    assert meldung in ergebnis.stderr
    assert ablage.stand() == vorher


def test_fehlende_quelle_steht_auf_stderr(ablage):
    (ablage.daten / "quellen/lob.yaml").unlink()

    ergebnis = ablage.rufe("urteil", "deploy")

    assert ergebnis.returncode == 1
    assert ergebnis.stderr == "Fehler: quelle:lob gibt es nicht\n"
    assert "Text: Baut Deploys." in ergebnis.stdout
