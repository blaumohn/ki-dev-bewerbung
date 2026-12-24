"""Urteilsprobe: Fälle, Läufe und Urteil; die Rollen geben gestellte Antworten."""

import json

import pytest
from ablauf_beispiele import _ersetzung
from ablauf_hilfen import (
    OHNE_ALARM,
    OHNE_EINDRUCK,
    _antwort,
)
from blind_hilfen import _blind_read
from test_questions import _frage
from test_start import ANTWORT, BRIEF, OHNE_BEFUND, VORAB, Anwender, _rolle

from bewerbung import probe as probe_module
from bewerbung.daten import Orte, StartFehler
from bewerbung.probe import read_cases
from bewerbung.probe_verdict import HIT, MISSED, NO_EFFECT, verdict

# Verschiedene Plätze, damit eine Ersetzung genau einen trifft.
PLAETZE = {"stelle": "Eins.", "bezug": "Zwei.", "erfahrung": "Drei."}
ALTER_BRIEF = {**BRIEF, "plaetze": PLAETZE}
MANGEL = "Der Satz zur Arbeit mit KI fehlt."


def _profil(schreiber=(), pruefer=(OHNE_BEFUND,), letter=OHNE_ALARM,
            leser=OHNE_EINDRUCK):
    return (
        _rolle("auswaehler", ANTWORT, VORAB) + _rolle("schreiber", *schreiber)
        + _rolle("korrektor") + _rolle("uebersetzer")
        + _rolle("letter_checker", *letter)
        + _rolle("blind_reader", *leser) + _rolle("pruefer", *pruefer)
    )


@pytest.fixture
def anwender(tmp_path):
    """Anwender mit der Bewerbung 0001 und leerem Ordner ``faelle``."""
    anwender = Anwender(tmp_path)
    anwender.schreibe("profil.toml", _profil(schreiber=(ALTER_BRIEF,)))
    erster = anwender.starte("--sprache", "de")
    assert erster.returncode == 0, erster.stderr
    (anwender.daten / "faelle").mkdir()
    return anwender


def _fall(anwender, name, *zeilen, nummer="0001", treffer=("KI",)):
    inhalt = [
        f'nummer = "{nummer}"', 'mangel = "KI fehlt"',
        f"treffer = {json.dumps(list(treffer), ensure_ascii=False)}", *zeilen,
    ]
    pfad = anwender.daten / "faelle" / f"{name}.toml"
    pfad.write_text("\n".join([*inhalt, ""]), "utf-8")


def _record(anwender, nummer):
    pfad = anwender.daten / "laeufe" / nummer / "record.json"
    return json.loads(pfad.read_text("utf-8"))["data"]


def _previous(anwender, nummer):
    pfad = anwender.daten / "bewerbungen" / nummer / "eingabe" / "previous.json"
    return json.loads(pfad.read_text("utf-8"))


def test_corrected_finding_hits_with_and_without_letter(anwender):
    brief = anwender.daten / "bewerbungen" / "0001" / "ausgabe"
    text = (brief / "anschreiben.md").read_text("utf-8")
    (anwender.daten / "faelle" / "alt.md").write_text(
        text.replace("Drei.", "Von Hand."), "utf-8"
    )
    _fall(anwender, "a-ohne")
    _fall(anwender, "b-mit", 'brief = "alt.md"')
    anwender.schreibe("profil.toml", _profil(
        schreiber=(_ersetzung(("Eins.", "Neu.")),),
        pruefer=(
            {**OHNE_BEFUND, "befunde": [{"ziel": "brief", "befund": MANGEL}]},
            OHNE_BEFUND,
        ),
    ))

    ergebnis = anwender.rufe("probe")

    assert ergebnis.returncode == 0, ergebnis.stdout + ergebnis.stderr
    assert "a-ohne: getroffen · Bewerbung 0002" in ergebnis.stdout
    assert "b-mit: getroffen · Bewerbung 0003" in ergebnis.stdout
    assert "Getroffen: 2 von 2." in ergebnis.stdout
    assert _record(anwender, "0002")["brief_befunde"] == []
    assert _previous(anwender, "0002")["entry"] == {"number": "0001"}
    assert "Von Hand." in _previous(anwender, "0003")["entry"]["letter"]


def test_impression_without_effect_fails(anwender):
    # "Eins." steht im Brief, aber in keinem Ergebnis: Plätze zählen nie.
    _fall(anwender, "eindruck")
    _fall(anwender, "nur-brief", treffer=["Eins."])
    eindruck = _blind_read(stumbles="Zur KI steht nichts da.")
    anwender.schreibe("profil.toml", _profil(leser=(eindruck,)))

    ergebnis = anwender.rufe("probe")

    assert ergebnis.returncode == 1, ergebnis.stderr
    assert "eindruck: gesehen ohne Folge · Bewerbung 0002" in ergebnis.stdout
    assert "nur-brief: verfehlt · Bewerbung 0003" in ergebnis.stdout
    assert "Getroffen: 0 von 2." in ergebnis.stdout


def test_question_on_unsupported_claim_hits(anwender):
    _fall(anwender, "frage", treffer=["eins."])
    unbelegt = [{"target": "brief", "quote": "Eins."}]
    anwender.schreibe("profil.toml", _profil(
        pruefer=({**OHNE_BEFUND, "unsupported": unbelegt},),
    ))

    ergebnis = anwender.rufe("probe", "frage")

    assert ergebnis.returncode == 0, ergebnis.stdout + ergebnis.stderr
    assert "frage: getroffen · Bewerbung 0002" in ergebnis.stdout


def test_halt_before_all_checks_is_incomplete(anwender):
    _fall(anwender, "rueckfrage")
    # Befunde zu Auswahl und Brief führen zum Schreiber, und der fragt.
    befunde = [{"ziel": z, "befund": "Zu lang."} for z in ("auswahl", "brief")]
    anwender.schreibe("profil.toml", _profil(
        schreiber=({"event": "question", "questions": [{"text": "Eins?"}]},),
        pruefer=({**OHNE_BEFUND, "befunde": befunde},),
    ))

    ergebnis = anwender.rufe("probe")

    assert ergebnis.returncode == 1, ergebnis.stderr
    assert (
        "rueckfrage: unvollständig geprüft (Halt: question) · "
        "Bewerbung 0002"
    ) in ergebnis.stdout
    assert "Getroffen: 0 von 1." in ergebnis.stdout


def test_unsupported_claim_without_hit_is_fully_checked(anwender):
    _fall(anwender, "echo")
    unbelegt = [{"target": "brief", "quote": "Eins."}]
    anwender.schreibe("profil.toml", _profil(
        pruefer=({**OHNE_BEFUND, "unsupported": unbelegt},),
    ))

    ergebnis = anwender.rufe("probe")

    assert "echo: verfehlt · Bewerbung 0002" in ergebnis.stdout


def test_invalid_result_fails_only_its_case(
    tmp_path, monkeypatch, capsys,
):
    (tmp_path / "faelle").mkdir()
    for name in ("a", "b"):
        (tmp_path / "faelle" / f"{name}.toml").write_text(
            "".join(f"{k} = {v}\n" for k, v in GUELTIG.items()), "utf-8"
        )
    orte = Orte(tmp_path / "config.toml", tmp_path, config_fehlt=True)
    ergebnisse = iter([
        _ergebnis("done", update={"unsupported": [{}]}),
        _ergebnis("korrektur", brief_befunde=["KI fehlt."]),
    ])

    def starten_ersatz(orte, case):
        nummer = orte.naechste_nummer()
        (orte.bewerbungen / nummer).mkdir(parents=True)
        (orte.laeufe / nummer).mkdir(parents=True)
        _lauf(orte.laeufe / nummer, next(ergebnisse))

    monkeypatch.setattr(probe_module.Programme, "finden", lambda: None)
    monkeypatch.setattr(probe_module, "_start_run", starten_ersatz)
    monkeypatch.setattr(probe_module, "_require_halt", lambda *_: "freigabe")

    code = probe_module.probe(orte, [])

    ausgabe = capsys.readouterr().out
    assert code == 1
    assert "a: Fehler · Bewerbung 0001: " in ausgabe
    assert "unerwartetes Format" in ausgabe
    assert "b: getroffen · Bewerbung 0002" in ausgabe


def test_failed_runs_do_not_stop_the_others(anwender):
    _fall(anwender, "a-fehlt", nummer="0099")
    _fall(anwender, "b-bricht-ab")
    _fall(anwender, "c-bricht-ab")
    # Ohne Antwort des Prüfers hält der Lauf nicht beim Menschen.
    anwender.schreibe("profil.toml", _profil(pruefer=()))

    ergebnis = anwender.rufe("probe")

    assert ergebnis.returncode == 1
    assert "a-fehlt: Fehler: Bewerbung 0099 gibt es nicht" in ergebnis.stdout
    assert "b-bricht-ab: Fehler · Bewerbung 0002: " in ergebnis.stdout
    assert "c-bricht-ab: Fehler · Bewerbung 0003: " in ergebnis.stdout
    assert "Getroffen: 0 von 3." in ergebnis.stdout


def test_invalid_case_aborts_before_first_run(anwender):
    _fall(anwender, "a-gut")
    _fall(anwender, "b-schlecht", 'zusatz = "geheim"')
    vorher = anwender.stand()

    ergebnis = anwender.rufe("probe")

    assert ergebnis.returncode == 1
    assert "b-schlecht.toml: zusatz: unbekanntes Feld" in ergebnis.stderr
    assert "geheim" not in ergebnis.stderr
    assert anwender.stand() == vorher


GUELTIG = {
    "nummer": '"0001"', "mangel": '"KI fehlt"', "treffer": '["KI"]',
}


@pytest.mark.parametrize(("geaendert", "meldung"), [
    ({"nummer": None}, "nummer: fehlt"),
    ({"mangel": None}, "mangel: fehlt"),
    ({"treffer": None}, "treffer: fehlt"),
    ({"nummer": "1"}, "nummer: vierstellige Nummer"),
    ({"mangel": '" "'}, "mangel: nicht leerer Text"),
    ({"treffer": "[]"}, "treffer: nicht leere Liste"),
    ({"treffer": '[""]'}, "treffer.0: nicht leerer Text"),
    ({"zusatz": "1"}, "zusatz: unbekanntes Feld"),
    ({"brief": '"fehlt.md"'}, "brief: Datei fehlt"),
    ({"brief": '"../a.toml"'}, "brief: Dateiname neben dem Fall"),
])
def test_invalid_case_names_file_and_field(tmp_path, geaendert, meldung):
    felder = {**GUELTIG, **geaendert}
    (tmp_path / "a.toml").write_text(
        "".join(f"{k} = {v}\n" for k, v in felder.items() if v is not None),
        "utf-8",
    )

    with pytest.raises(StartFehler, match=f"a.toml: {meldung}"):
        read_cases(tmp_path, [])


def test_unknown_case_and_empty_folder(tmp_path):
    with pytest.raises(StartFehler, match="keine Fälle"):
        read_cases(tmp_path, [])
    (tmp_path / "a.toml").write_text(
        "".join(f"{k} = {v}\n" for k, v in GUELTIG.items()), "utf-8"
    )
    with pytest.raises(StartFehler, match="Fall b gibt es nicht"):
        read_cases(tmp_path, ["a", "b"])


def test_writer_question_hits_in_real_run(gross):
    status = gross.starte(
        _antwort(), schreiber=(_frage("Hast du mit KI gearbeitet?"),),
    )

    assert status["state"] == "question"
    assert verdict(gross.laufordner, ["ki"]) == HIT


def _lauf(ordner, *ergebnisse):
    artefakte = ordner / "artifacts"
    artefakte.mkdir()
    for nummer, inhalt in enumerate(ergebnisse):
        (artefakte / f"op-{nummer:08d}.json").write_text(
            json.dumps(inhalt), "utf-8"
        )
    return ordner


def _ergebnis(event, **felder):
    return {"result": {"event": event, **felder}}


def _pruefer(*quotes):
    claims = [{"quote": quote} for quote in quotes]
    return _ergebnis("done", update={"befunde": [], "unsupported": claims})


@pytest.mark.parametrize(("schritte", "erwartet"), [
    # Die Freigabe fragt nach den Aussagen der letzten Prüfung.
    ([_pruefer("Mit KI."), _ergebnis("ok")], HIT),
    # Nach einer Korrektur meldet der nächste Prüfer neu.
    ([_pruefer("Mit KI."), _ergebnis("ueberarbeiten"), _pruefer()], NO_EFFECT),
    # Ohne neue Prüfung wird nach der alten Liste nicht mehr gefragt.
    ([_pruefer("Mit KI."), _ergebnis("zur_auswahl")], NO_EFFECT),
])
def test_unsupported_claim_in_approval_counts_as_question(
    tmp_path, schritte, erwartet,
):
    assert verdict(_lauf(tmp_path, *schritte), ["KI"]) == erwartet


@pytest.mark.parametrize(("ergebnis", "erwartet"), [
    (_ergebnis("korrektur", brief_befunde=["Die  ki fehlt."]), HIT),
    (_ergebnis("zur_auswahl", auswahl_befunde=["KI: kein Beleg."]), HIT),
    (_ergebnis("korrektur", brief_befunde=["Kiel fehlt."]), MISSED),
    (_ergebnis("ok", letter_notes=["KI fehlt."]), NO_EFFECT),
    (_ergebnis("done", blind_notes=[
        {"text": "Gut.", "quotes": [{"quote": "mit KI"}]},
    ]), NO_EFFECT),
    # Die Anwendung der Korrektur beanstandet nicht den Brief.
    (_ergebnis("ueberarbeiten", ersetzung_befunde=["KI"]), MISSED),
    (_ergebnis("limit_reached", question_findings=["KI"]), MISSED),
    ({"failed": {"failure": "x", "detail": "KI"}}, MISSED),
])
def test_verdict_per_field(tmp_path, ergebnis, erwartet):
    assert verdict(_lauf(tmp_path, ergebnis), ["KI"]) == erwartet


@pytest.mark.parametrize("inhalt", [
    _ergebnis("ok", letter_notes="KI"), {"anderes": 1},
    _ergebnis("done", update={"unsupported": [{}]}),
])
def test_unexpected_format_is_an_error(tmp_path, inhalt):
    with pytest.raises(StartFehler, match="op-00000000.json: unerwartetes"):
        verdict(_lauf(tmp_path, inhalt), ["KI"])


def test_run_without_results_is_an_error(tmp_path):
    with pytest.raises(StartFehler, match="keine Ergebnisse"):
        verdict(tmp_path, ["KI"])
