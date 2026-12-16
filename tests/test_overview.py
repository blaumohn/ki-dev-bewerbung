"""``stand`` und mehrere Stellen mit einem Befehl."""

import json
from types import SimpleNamespace

import pytest

from bewerbung import __main__ as cli
from bewerbung import overview as module
from bewerbung import start as start_module
from bewerbung.daten import Orte, StartFehler


def _status(state, status="awaiting_input", cost=1.5, reason=None):
    return json.dumps({
        "status": status, "state": state, "reason": reason,
        "usage": {"cost_usd": cost}, "answers": ["freigeben", "aendern"],
    })


@pytest.fixture
def places(tmp_path, monkeypatch):
    answers = {
        "0001": _status("finished", "finished"),
        "0002": _status("pruefung", "stopped", reason="Grenze erreicht"),
        "0003": _status("freigabe"),
        "0004": None,
    }
    for nummer in answers:
        (tmp_path / "laeufe" / nummer).mkdir(parents=True)
    eingabe = tmp_path / "bewerbungen/0003/eingabe"
    eingabe.mkdir(parents=True)
    (eingabe / "bewerbung.json").write_text('{"titel": "IT"}', "utf-8")

    def rufe(name, *arguments, **_):
        answer = answers[arguments[arguments.index("status") + 1]]
        if answer is None:
            raise StartFehler("kaputt")
        return answer

    programme = SimpleNamespace(pfade={"ki-dev": "/x/ki-dev"}, rufe=rufe)
    monkeypatch.setattr(
        module, "Programme", SimpleNamespace(finden=lambda: programme)
    )
    return Orte(tmp_path / "config.toml", tmp_path, False)


def test_wartende_zuerst_dann_gehaltene_und_summe(places):
    text = "\n".join(module.overview(places))

    assert text.index("0003 wartet: freigabe · 1.50 USD · IT") \
        < text.index("0002 stopped: pruefung")
    assert "Grund: Grenze erreicht" in text
    assert "0004 nicht lesbar: kaputt" in text
    assert "Antworten: freigeben, aendern" in text
    assert "resume 0003 --runs-dir" in text
    assert text.endswith("Fertig: 1. Kosten aller Läufe: 4.50 USD.")


def _start(monkeypatch, places, *arguments):
    started = []

    def starten(orte, stelle, titel, *_):
        started.append((stelle, titel))
        if stelle == "b.md":
            raise StartFehler("b fehlt")
        return 0

    monkeypatch.setattr(start_module, "starten", starten)
    monkeypatch.setattr(cli, "orte_lesen", lambda: places)
    return cli.main(["start", *arguments]), started


def test_gescheiterte_stelle_haelt_die_uebrigen_nicht_auf(
    places, monkeypatch, capsys,
):
    code, started = _start(monkeypatch, places, "a.md", "b.md", "c.md")

    assert (code, [s for s, _ in started]) == (1, ["a.md", "b.md", "c.md"])
    output = capsys.readouterr()
    assert "Fehler: b.md: b fehlt" in output.err
    assert "0003 wartet" in output.out


def test_titel_nur_bei_einer_stelle(places, monkeypatch, capsys):
    code, started = _start(
        monkeypatch, places, "a.md", "c.md", "--titel", "IT"
    )

    assert (code, started) == (1, [])
    assert "--titel" in capsys.readouterr().err
