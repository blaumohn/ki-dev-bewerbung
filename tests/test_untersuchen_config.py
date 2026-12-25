"""``untersuchen``: ``.ki-dev/config.toml`` im Basis-Repo, ob ``workdir init``
sie schon schreibt (neuer ki-dev-Stand) oder nicht (alter)."""

import re

import pytest
from test_untersuchen import BERICHT, Untersucher

from bewerbung.daten import StartFehler
from bewerbung.investigate import _ensure_guidelines_config


@pytest.mark.parametrize("von_init", ["", "[guidelines]\nsources = []\n"])
def test_config_ist_mit_und_ohne_die_von_init_gleich(tmp_path, von_init):
    anwender = Untersucher(tmp_path)
    ergebnis = anwender.untersuche([{"feedback": BERICHT}], ERSATZ_CONFIG=von_init)
    assert ergebnis.returncode == 0, ergebnis.stderr
    config = anwender.daten / "untersuchungen" / "0001" / ".ki-dev" / "config.toml"
    assert config.read_text("utf-8") == "[guidelines]\nsources = []\n"


@pytest.mark.parametrize("inhalt", ['[guidelines]\nsources = ["x"]\n', "[kaputt"])
def test_andere_config_haelt_und_bleibt(tmp_path, inhalt):
    anwender = Untersucher(tmp_path)
    ergebnis = anwender.untersuche([{"feedback": BERICHT}], ERSATZ_CONFIG=inhalt)
    assert ergebnis.returncode == 1
    assert "/untersuchungen/0001/.ki-dev/config.toml: " in ergebnis.stderr
    assert not (anwender.ablage / "argv.json").exists()
    # Der Befehl räumt das neue Basis-Repo weg; die Datei selbst prüft dies:
    config = tmp_path / ".ki-dev" / "config.toml"
    config.parent.mkdir()
    config.write_text(inhalt, "utf-8")
    with pytest.raises(StartFehler, match=re.escape(str(config))):
        _ensure_guidelines_config(config)
    assert config.read_text("utf-8") == inhalt
