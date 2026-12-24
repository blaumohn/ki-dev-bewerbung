"""revise --nur-pruefen und --brief: nur die Kontrollen, ohne neuen Entwurf."""

import copy
import json
import subprocess

import pytest
import yaml
from ablauf_hilfen import (
    ABLAUF,
    OHNE_ALARM,
    OHNE_BEFUND,
    _pruefung,
    _unsupported,
)
from blind_hilfen import OHNE_EINDRUCK
from test_revise import _eingabe, _record, _stand_alt, _status, _zeile
from test_start import ANTWORT, BRIEF, PRUEFER, Anwender, _rolle

OHNE_ENTWURF = _rolle("auswaehler") + PRUEFER.replace(
    _rolle("schreiber", BRIEF), _rolle("schreiber")
)


@pytest.fixture
def frueher(tmp_path):
    """Bewerbung 0001 an der Freigabe; danach antworten Auswähler und
    Schreiber nicht mehr, ein Aufruf ließe den Lauf scheitern."""
    anwender = Anwender(tmp_path)
    erster = anwender.starte("--sprache", "de")
    assert erster.returncode == 0, erster.stderr
    anwender.schreibe("profil.toml", OHNE_ENTWURF)
    return anwender


def _anschreiben(anwender, nummer):
    ordner = anwender.daten / "bewerbungen" / nummer
    return (ordner / "ausgabe" / "anschreiben.md").read_text("utf-8")


def _datei(anwender, text):
    pfad = anwender.wurzel / "brief.md"
    pfad.write_text(text, "utf-8")
    return pfad


def _nur_kontrollen(ergebnis):
    assert ergebnis.returncode == 0, ergebnis.stderr
    assert _zeile(ergebnis.stdout, "Überarbeitet") == "Überarbeitet: 0001"
    assert _zeile(ergebnis.stdout, "Bewerbung").startswith("Bewerbung: 0002 ")
    status = _status(ergebnis)
    assert (status["status"], status["state"]) == (
        "awaiting_input", "freigabe",
    )
    # Prüfer, Brief-Leser und Leser ohne Vorwissen.
    assert status["usage"]["calls"] == 3


def test_nur_pruefen_laeuft_ohne_auswaehler_und_schreiber(frueher):
    vorher = _stand_alt(frueher)

    ergebnis = frueher.rufe("revise", "0001", "--nur-pruefen")

    _nur_kontrollen(ergebnis)
    previous = json.loads(
        (_eingabe(frueher, "0002") / "previous.json").read_text("utf-8")
    )
    assert previous["entry"] == {"number": "0001"}
    assert "hinweis" not in previous
    assert _anschreiben(frueher, "0002") == _anschreiben(frueher, "0001")
    assert _stand_alt(frueher) == vorher


def test_brief_uebernimmt_den_text_der_datei(frueher):
    text = _anschreiben(frueher, "0001").replace(
        "Text.\n\nMeinen Lebenslauf", "Von Hand.\n\nMeinen Lebenslauf"
    )
    assert "Von Hand." in text

    ergebnis = frueher.rufe(
        "revise", "0001", "--brief", _datei(frueher, text)
    )

    _nur_kontrollen(ergebnis)
    assert _anschreiben(frueher, "0002") == text
    plaetze = _record(frueher, "0002")["data"]["plaetze"]
    assert plaetze == {
        **_record(frueher, "0001")["data"]["plaetze"],
        "erfahrung": "Von Hand.",
    }


def test_brief_mit_mehr_absaetzen_zwischen_aneinandergrenzenden_plaetzen(
    frueher,
):
    # bezug und erfahrung grenzen im Beispiel-Bogen aneinander: Ein Absatz
    # mehr lässt sich keinem der beiden Plätze sicher zuordnen.
    text = _anschreiben(frueher, "0001").replace(
        "Text.\n\nMeinen Lebenslauf",
        "Von Hand.\n\nZweiter Absatz.\n\nMeinen Lebenslauf",
    )

    ergebnis = frueher.rufe(
        "revise", "0001", "--brief", _datei(frueher, text)
    )

    assert ergebnis.returncode == 1
    assert "Plätze bezug und erfahrung grenzen aneinander" in ergebnis.stderr
    assert not (frueher.daten / "bewerbungen" / "0002").exists()


def test_brief_bleibt_auch_nach_neuer_auswahl(frueher):
    text = _anschreiben(frueher, "0001").replace(
        "Guten Tag,\n\nText.", "Guten Tag,\n\nVon Hand."
    )
    lebenslauf = frueher.daten / "lebenslauf.yaml"
    daten = yaml.safe_load(lebenslauf.read_text("utf-8"))
    daten["kenntnisse"][0]["wert"] = 4
    lebenslauf.write_text(yaml.safe_dump(daten, allow_unicode=True), "utf-8")
    auswahl = copy.deepcopy(ANTWORT)
    auswahl["vorschlag"]["aussagen"][0]["wert"] = 4
    frueher.schreibe(
        "profil.toml",
        _rolle("auswaehler", auswahl) + OHNE_ENTWURF.removeprefix(
            _rolle("auswaehler")
        ),
    )

    ergebnis = frueher.rufe(
        "revise", "0001", "--brief", _datei(frueher, text)
    )

    assert ergebnis.returncode == 0, ergebnis.stderr
    status = _status(ergebnis)
    assert status["state"] == "freigabe"
    # Auswähler, Prüfer, Brief-Leser und Leser ohne Vorwissen.
    assert status["usage"]["calls"] == 4
    assert _anschreiben(frueher, "0002") == text


def test_unveraenderter_brief_ergibt_die_alten_plaetze(frueher):
    # Zeilenenden und Zeilenende am Schluss wie aus einem anderen Editor.
    text = _anschreiben(frueher, "0001").rstrip("\n").replace("\n", "\r\n")

    ergebnis = frueher.rufe(
        "revise", "0001", "--brief", _datei(frueher, f"\ufeff{text}")
    )

    _nur_kontrollen(ergebnis)
    assert (
        _record(frueher, "0002")["data"]["plaetze"]
        == _record(frueher, "0001")["data"]["plaetze"]
    )


def _unpassend(anwender):
    text = _anschreiben(anwender, "0001")
    return ["--brief", _datei(anwender, text.replace("Guten Tag,", "Hallo,"))]


def _leerer_platz(anwender):
    text = _anschreiben(anwender, "0001")
    return ["--brief", _datei(anwender, text.replace(
        "Guten Tag,\n\nText.", "Guten Tag,\n\n"
    ))]


def _klammern(anwender):
    text = _anschreiben(anwender, "0001")
    return ["--brief", _datei(anwender, text.replace(
        "Guten Tag,\n\nText.", "Guten Tag,\n\n{{kontakt.name}}"
    ))]


def _fehlt(anwender):
    return ["--brief", anwender.wurzel / "fehlt.md"]


def _kein_utf8(anwender):
    pfad = anwender.wurzel / "brief.md"
    pfad.write_bytes(b"\xff\xfe\xfd")
    return ["--brief", pfad]


def _lebenslauf(anwender):
    return ["--nur-pruefen", "--lebenslauf"]


@pytest.mark.parametrize(
    ("argumente", "genannt"),
    [
        (_unpassend, "passt nicht zum Bogen anschreiben"),
        (_leerer_platz, "passt nicht zum Bogen anschreiben"),
        (_klammern, "doppelte geschweifte Klammern"),
        (_fehlt, "fehlt.md"),
        (_kein_utf8, "kein UTF-8-Text"),
        (_lebenslauf, "--lebenslauf gilt nur zusammen mit --hinweis"),
    ],
    ids=["fester-text", "leerer-platz", "klammern", "datei-fehlt",
         "kein-utf8", "lebenslauf"],
)
def test_fehler_brechen_vor_dem_anlegen_ab(frueher, argumente, genannt):
    argumente = argumente(frueher)
    vorher = frueher.stand(frueher.wurzel)

    ergebnis = frueher.rufe("revise", "0001", *argumente)

    assert ergebnis.returncode == 1
    assert genannt in ergebnis.stderr
    assert "Traceback" not in ergebnis.stderr
    assert frueher.stand(frueher.wurzel) == vorher


@pytest.mark.parametrize(
    "argumente",
    [
        ("--brief", "brief.md", "--hinweis", "Kürzer."),
        ("--nur-pruefen", "--hinweis", "Kürzer."),
        ("--nur-pruefen", "--brief", "brief.md"),
    ],
    ids=["brief-hinweis", "pruefen-hinweis", "pruefen-brief"],
)
def test_einstiege_schliessen_sich_aus(frueher, argumente):
    vorher = frueher.stand(frueher.wurzel)

    ergebnis = frueher.rufe("revise", "0001", *argumente)

    assert ergebnis.returncode == 2
    assert "not allowed with argument" in ergebnis.stderr
    assert frueher.stand(frueher.wurzel) == vorher


ZUR_AUSWAHL = {"ziel": "auswahl", "befund": "Beleg zu schwach."}
ZUM_BRIEF = {"ziel": "brief", "befund": "Satz zu lang."}


def _profil(anwender, auswahl, pruefung, schreiber=(), grenzen=""):
    """Antworten für den nur prüfenden Lauf; ``pruefung`` je Durchgang."""
    anwender.schreibe(
        "profil.toml",
        _rolle("auswaehler", auswahl)
        + _rolle("schreiber", *schreiber) + _rolle("korrektor") + _rolle("uebersetzer")
        + _rolle("letter_checker", *OHNE_ALARM)
        + _rolle("blind_reader", *OHNE_EINDRUCK)
        + _rolle("pruefer", *pruefung) + grenzen,
    )


def _uebergabe(anwender, rolle):
    """Die einzige Übergabe des Laufs 0002 an ``rolle``."""
    ordner = anwender.daten / "laeufe" / "0002" / "handoffs" / "turns"
    texte = [p.read_text("utf-8") for p in ordner.rglob("*") if p.is_file()]
    [text] = [t for t in texte if t.startswith(f"Rolle: {rolle}.")]
    return text


def _antworten(anwender, antwort):
    ergebnis = subprocess.run(
        ["ki-dev", "-f", str(ABLAUF), "resume", "0002",
         "--answer", json.dumps(antwort),
         "--runs-dir", str(anwender.daten / "laeufe")],
        cwd=anwender.daten / "bewerbungen" / "0002", env=anwender.env,
        capture_output=True, text=True, check=False, timeout=180,
    )
    return json.loads(ergebnis.stdout)


def _schreiber_bekommt_den_brief_mit_befund(anwender, befund):
    schreiber = _uebergabe(anwender, "Schreiber")
    assert "## Befunde zum letzten Brief" in schreiber
    assert befund in schreiber
    assert "## Dein letzter Brief: plaetze" in schreiber


def test_befund_zu_auswahl_und_brief_geht_an_den_schreiber(frueher):
    _profil(
        frueher, ANTWORT,
        [_pruefung(ZUR_AUSWAHL, ZUM_BRIEF), OHNE_BEFUND], [BRIEF],
    )

    ergebnis = frueher.rufe("revise", "0001", "--nur-pruefen")

    assert ergebnis.returncode == 0, ergebnis.stderr
    assert _status(ergebnis)["state"] == "freigabe"
    auswaehler = _uebergabe(frueher, "Auswähler")
    assert "## Deine letzte Auswahl: bogen" in auswaehler
    _schreiber_bekommt_den_brief_mit_befund(frueher, ZUM_BRIEF["befund"])


def test_nicht_bestaetigte_aussage_im_brief_geht_an_den_schreiber(frueher):
    pruefung = _pruefung(unsupported=[
        _unsupported("brief", "Text."),
        _unsupported("auswahl", "Freier Text."),
    ])
    # Die Leser laufen vor und nach der Streichung; sechs Aufrufe reichen nicht.
    _profil(
        frueher, ANTWORT, [pruefung, OHNE_BEFUND], [BRIEF],
        grenzen="\n[limits]\nmax_agent_calls = 12\n",
    )
    ergebnis = frueher.rufe("revise", "0001", "--nur-pruefen")
    assert _status(ergebnis)["state"] == "freigabe", ergebnis.stderr

    status = _antworten(frueher, {"event": "freigeben", "confirmed": [], "rejected": [1, 2]})

    assert status["state"] == "freigabe"
    auswaehler = _uebergabe(frueher, "Auswähler")
    assert "## Deine letzte Auswahl: bogen" in auswaehler
    _schreiber_bekommt_den_brief_mit_befund(
        frueher, "Streiche die Aussage „Text.“",
    )


@pytest.mark.parametrize("mit_datei", [False, True])
def test_ohne_bogen_haelt_der_lauf_und_behaelt_den_brief(frueher, mit_datei):
    brief = _datei(frueher, _anschreiben(frueher, "0001"))
    einstieg = ["--brief", brief] if mit_datei else ["--nur-pruefen"]
    _profil(
        frueher, {**ANTWORT, "bogen": None}, [_pruefung(ZUR_AUSWAHL)],
    )

    ergebnis = frueher.rufe("revise", "0001", *einstieg)

    status = _status(ergebnis)
    assert (status["status"], status["state"]) == (
        "stopped", "auswahl_ablage",
    ), ergebnis.stderr
    ausgabe = ergebnis.stdout + ergebnis.stderr
    assert "wählt keinen Bogen" in ausgabe
    assert "revise 0001 --hinweis" in ausgabe
    assert (str(brief) in ausgabe) == mit_datei
    assert _anschreiben(frueher, "0002") == _anschreiben(frueher, "0001")
