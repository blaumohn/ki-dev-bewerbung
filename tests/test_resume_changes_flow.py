"""Lebenslauf-Änderungen im ganzen Ablauf, mit Freigabe und Befund."""

import yaml
from ablauf_beispiele import FREIGABE_TEXT
from ablauf_hilfen import PRUEFER_TEXT, _antwort
from projekt_hilfen import BAU, projekt, projekt_schreiben, verweis

TITEL = "lebenslauf:titel"


def _with_change(source, target, text):
    answer = _antwort()
    answer["lebenslauf"] = {
        **answer["lebenslauf"], "aenderungen": [{
            "ziel": target, "neu": text, "belege": [source],
        }],
    }
    return answer


def _first_scalar(data, path=""):
    """Ein Einzelwert der Beispieldaten als Beleg."""
    items = data.items() if isinstance(data, dict) else enumerate(data)
    for key, value in items:
        here = f"{path}.{key}" if path else str(key)
        if isinstance(value, (dict, list)):
            if found := _first_scalar(value, here):
                return found
        elif isinstance(value, str) and not value.startswith("<"):
            return here, value
    return None


def _source(fall):
    data = yaml.safe_load((fall.ordner / "lebenslauf.yaml").read_text("utf-8"))
    path, value = _first_scalar(data)
    return {"beleg": f"lebenslauf:{path}", "wert": value}


def _add_title(fall):
    path = fall.ordner / "lebenslauf.yaml"
    path.write_text(
        f"{path.read_text('utf-8').rstrip()}\ntitel: Alter Titel\n", "utf-8"
    )
    return path


def test_aenderung_steht_in_ausgabe_pruefung_und_freigabe(fall):
    path = _add_title(fall)
    before = path.read_bytes()

    status = fall.starte(_with_change(_source(fall), TITEL, "Neuer Titel"))

    assert status["state"] == "freigabe", status
    built = yaml.safe_load((fall.ausgabe / "lebenslauf.yaml").read_text("utf-8"))
    assert built["titel"] == "Neuer Titel"
    assert path.read_bytes() == before
    for role in (PRUEFER_TEXT, FREIGABE_TEXT):
        handoff = fall.uebergaben(role)[0]
        assert "vorher: Alter Titel" in handoff
        assert "nachher: Neuer Titel" in handoff


def test_aenderung_mit_projektbeleg_steht_in_pruefung_und_freigabe(fall):
    _add_title(fall)
    projekt_schreiben(fall.ordner, projekt("kiesel"))
    evidence = {"beleg": verweis(), "wert": BAU}

    status = fall.starte(_with_change(evidence, TITEL, "Neuer Titel"))

    assert status["state"] == "freigabe", status
    for role in (PRUEFER_TEXT, FREIGABE_TEXT):
        assert f"Beleg {verweis()}: {BAU}" in fall.uebergaben(role)[0]


def test_aenderung_ohne_gueltigen_beleg_geht_an_den_auswaehler(fall):
    _add_title(fall)
    wrong = {**_source(fall), "wert": "Stimmt nicht"}

    bad = _with_change(wrong, TITEL, "Neuer Titel")
    status = fall.starte(bad, bad)

    assert status["state"] == "auswahl"
    assert not fall.ausgabe.exists()
    assert "Änderung 1: Beleg" in fall.uebergaben()[1]
