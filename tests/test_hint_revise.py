"""revise übernimmt die Hinweise der früheren Bewerbung als Schutz."""

import json
from types import SimpleNamespace

import pytest
import yaml
from ablauf_beispiele import ERSTER_BRIEF, _befund, _ersetzung
from ablauf_hilfen import OHNE_ALARM, OHNE_BEFUND, _brief
from blind_hilfen import OHNE_EINDRUCK, freigabe_meldung
from test_revise import _eingabe, _record, _record_aendern, _status
from test_start import ANTWORT, VORAB, Anwender, _rolle

from bewerbung_ops.confirmed_text import HINT_MARK

SATZ = "Ich baue Werkzeuge für Prüfstände."
NEU = "Ich entwickle Werkzeuge für Prüfstände."
HINWEIS = f"Schreib bitte wörtlich: „{SATZ}“"
MIT_SATZ = _brief({**ERSTER_BRIEF, "bezug": SATZ})
UNGEFRAGT = _ersetzung((SATZ, "Ich mag Tee."))


def _profil(anwender, *schreiber, befund="Der Brief ist zu lang."):
    anwender.schreibe("profil.toml", "".join([
        _rolle("auswaehler", ANTWORT, VORAB), _rolle("schreiber", *schreiber),
        _rolle("korrektor"), _rolle("uebersetzer"),
        _rolle("letter_checker", *OHNE_ALARM),
        _rolle("blind_reader", *OHNE_EINDRUCK),
        _rolle("pruefer", _befund("brief", befund), OHNE_BEFUND),
    ]))


@pytest.fixture
def frueher(tmp_path):
    """Bewerbung 0001 mit ``SATZ`` im Brief, noch ohne Hinweis."""
    anwender = Anwender(tmp_path)
    _profil(anwender, MIT_SATZ, _ersetzung(("Ich prüfe gern.", "Ich teste.")))
    erster = anwender.starte("--sprache", "de")
    assert erster.returncode == 0, erster.stderr
    return anwender


def _ausgabe(anwender, nummer):
    return anwender.daten / "bewerbungen" / nummer / "ausgabe"


def _hinweise_ablegen(anwender, text):
    (_ausgabe(anwender, "0001") / "hinweise.yaml").write_text(text, "utf-8")


def _anschreiben(anwender, nummer):
    return (_ausgabe(anwender, nummer) / "anschreiben.md").read_text("utf-8")


def _previous(anwender, nummer):
    datei = _eingabe(anwender, nummer) / "previous.json"
    return json.loads(datei.read_text("utf-8"))


def _meldung(anwender, nummer):
    return freigabe_meldung(
        SimpleNamespace(laufordner=anwender.daten / "laeufe" / nummer)
    )


def _revise(anwender, nummer, *argumente):
    ergebnis = anwender.rufe("revise", nummer, *argumente)
    assert ergebnis.returncode == 0, ergebnis.stderr
    assert _status(ergebnis)["state"] == "freigabe"


@pytest.mark.parametrize("weg", ["--hinweis", "--brief", "--nur-pruefen"])
def test_sentence_of_an_earlier_hint_is_protected_on_every_way(frueher, weg):
    _hinweise_ablegen(frueher, yaml.safe_dump([HINWEIS]))
    datei = frueher.wurzel / "brief.md"
    datei.write_text(_anschreiben(frueher, "0001"), "utf-8")
    argumente = {
        "--hinweis": ["Mehr Absätze."], "--brief": [datei], "--nur-pruefen": [],
    }[weg]
    entwurf = [MIT_SATZ] if weg == "--hinweis" else []
    _profil(frueher, *entwurf, UNGEFRAGT)

    _revise(frueher, "0001", weg, *argumente)

    assert SATZ in _anschreiben(frueher, "0002")
    assert f"neu: Ich mag Tee.{HINT_MARK}" in _meldung(frueher, "0002")
    assert _previous(frueher, "0002")["earlier_hints"] == [HINWEIS]
    daten = _record(frueher, "0002")["data"]
    # Weder Anweisung noch Beleg; ohne --hinweis kein neuer Entwurf.
    assert daten["hinweise"] == (argumente if weg == "--hinweis" else [])
    assert not any(SATZ in text for text in daten["confirmed_claims"])
    turns = frueher.daten / "laeufe" / "0002" / "handoffs" / "turns"
    assert not any(
        "Schreib bitte wörtlich" in p.read_text("utf-8")
        for p in turns.rglob("*") if p.is_file()
    )


def test_protection_survives_several_revisions_and_a_new_wording(frueher):
    """0002 hat keinen eigenen Hinweis; ihr neuer Wortlaut gilt in 0003."""
    _hinweise_ablegen(frueher, yaml.safe_dump([HINWEIS]))
    _profil(
        frueher, _ersetzung((SATZ, NEU)), befund=f"„{SATZ}“ ist unklar.",
    )
    _revise(frueher, "0001", "--nur-pruefen")
    assert not (_ausgabe(frueher, "0002") / "hinweise.yaml").exists()
    assert f"Alt:\n    {SATZ}\nNeu:\n    {NEU}\n" in _meldung(frueher, "0002")

    _profil(frueher, _ersetzung((NEU, "Ich mag Tee.")))
    _revise(frueher, "0002", "--nur-pruefen")

    assert _previous(frueher, "0003")["earlier_hints"] == [HINWEIS, NEU]
    assert NEU in _anschreiben(frueher, "0003")
    assert f"neu: Ich mag Tee.{HINT_MARK}" in _meldung(frueher, "0003")


def test_without_earlier_hints_the_sentence_is_free(frueher):
    """Auch ein älterer Datensatz ohne ``earlier_hints`` läuft."""
    _record_aendern(lambda r: r["data"].pop("earlier_hints"))(frueher)
    _profil(frueher, UNGEFRAGT)

    _revise(frueher, "0001", "--nur-pruefen")

    assert "earlier_hints" not in _previous(frueher, "0002")
    assert "Ich mag Tee." in _anschreiben(frueher, "0002")
    assert f"Alt:\n    {SATZ}\nNeu:\n    Ich mag Tee.\n" in (
        _meldung(frueher, "0002")
    )


@pytest.mark.parametrize("inhalt", [
    "geheim: x\n", "- 7\n", "- ' '\n", "geheim: [\n",
], ids=["zuordnung", "zahl", "leer", "kein-yaml"])
def test_wrong_hint_file_stops_the_command_before_it_creates(frueher, inhalt):
    _hinweise_ablegen(frueher, inhalt)
    vorher = frueher.stand(frueher.wurzel)

    for argumente in (("--hinweis", "Kürzer."), ("--nur-pruefen",)):
        ergebnis = frueher.rufe("revise", "0001", *argumente)

        assert ergebnis.returncode == 1
        assert "0001/ausgabe/hinweise.yaml" in ergebnis.stderr
        assert "Traceback" not in ergebnis.stderr
        assert "geheim" not in ergebnis.stderr
        assert frueher.stand(frueher.wurzel) == vorher
