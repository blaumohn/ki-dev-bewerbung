"""Fixtures der Lauftests."""

import shutil

import pytest
from ablauf_beispiele import MEHRERE, _eingabe_schreiben
from ablauf_hilfen import _fall_anlegen


@pytest.fixture
def fall(tmp_path):
    # Der Aufbau der Karriere-Vorlage mit Verweisen je Ebene braucht
    # etwas mehr als die Vorgabe der Übergabegrenze (5000).
    return _fall_anlegen(tmp_path, "--handoff-max-chars", "8000")


@pytest.fixture
def mehrere(tmp_path):
    """Fallordner mit dem Ordner lebenslauf/ statt lebenslauf.yaml."""
    # Zwei Fassungen brauchen mehr als die Vorgabe der Übergabegrenze.
    fall = _fall_anlegen(tmp_path, "--handoff-max-chars", "20000")
    for name in ("lebenslauf.yaml", "anschreiben.md"):
        (fall.ordner / name).unlink()
    for name in ("lebenslauf", "anschreiben"):
        shutil.copytree(MEHRERE / name, fall.ordner / name)
    shutil.copyfile(MEHRERE / "stelle.md", fall.ordner / "stelle.md")
    _eingabe_schreiben(fall.ordner)
    return fall


@pytest.fixture
def gross(tmp_path):
    """Nach einem Hinweis kommt die letzte Auswahl in die Übergabe."""
    return _fall_anlegen(tmp_path, "--handoff-max-chars", "20000")
