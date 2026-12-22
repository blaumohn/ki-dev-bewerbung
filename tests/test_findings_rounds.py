"""Restliste über mehrere Lesungen: offene Einwände ohne Korrektur bleiben."""

import json

import yaml
from ablauf_beispiele import ERSTER_BRIEF, UNBELEGT, _ersetzung
from ablauf_hilfen import (
    OHNE_BEFUND,
    _antwort,
    _brief,
    _letter_check,
    _pruefung,
    _unsupported,
)
from blind_hilfen import _blind_read, _einwand, freigabe_meldung

from bewerbung_ops.findings import EARLIER_MARK, archive, earlier_split

GESENDET = _einwand("Gesendet G.", "Ich mag Python.")
OFFEN = _einwand("Offen O.", "Ich prüfe gern.")
OFFEN_GEWICHT = _einwand("Gewicht W.", "Ich prüfe gern.", kind="weight")


def _lauf_mit_streichung(fall):
    """Ein Einwand geht an die Korrektur, einer bleibt offen; ``freigeben``
    streicht eine unbelegte Aussage, danach liest der Leser neu."""
    unbelegt = _pruefung(unsupported=[_unsupported("brief", UNBELEGT)])
    fall.starte(
        _antwort(),
        schreiber=(_brief(ERSTER_BRIEF), _ersetzung(("Ich mag Python.", "X."))),
        korrektor=(_ersetzung((UNBELEGT, "Ich arbeite gern im Team.")),),
        pruefer=(unbelegt, unbelegt, OHNE_BEFUND),
        letter_checker=(_letter_check(),) * 3,
        blind_reader=(
            _blind_read(einwaende=[GESENDET], stumbles="Stolpern 1."),
            _blind_read(einwaende=[OFFEN], stumbles="Stolpern 2."),
            _blind_read(stumbles="Stolpern 3."),
        ),
    )
    return fall.rufe(
        "resume", "lauf", "--answer",
        json.dumps({"event": "freigeben", "confirmed": [], "rejected": [1]}),
    )


def _restliste(fall):
    datei = fall.ausgabe / "restliste.yaml"
    return yaml.safe_load(datei.read_text("utf-8"))


def test_an_open_objection_survives_the_strike_and_a_sent_one_is_not_open(fall):
    _lauf_mit_streichung(fall)

    eintraege = _restliste(fall)

    offen = [e["text"] for e in eintraege if e["state"] == "open"]
    assert f"Offen O.{EARLIER_MARK}" in offen
    assert not any("Gesendet G." in text for text in offen)
    assert f"Offen O.{EARLIER_MARK}" in freigabe_meldung(fall)
    assert "Gesendet G." not in freigabe_meldung(fall)
    gesendet = [e for e in eintraege if e["state"] == "sent_to_correction"]
    assert any(
        e["origin"] == "blind_reader" and "Gesendet G." in e["text"]
        for e in gesendet
    )
    assert any(
        e["origin"] == "pruefer" and "Streiche die Aussage" in e["text"]
        for e in gesendet
    )


def _objection(text, kind):
    return {"text": text, "quote": f"Zitat {text}", "kind": kind}


def test_earlier_objections_follow_the_alarms_and_doubt_comes_before_weight():
    alarme = [{"text": "A.", "quote": "Zitat A."}]
    frueher = archive(
        [], [], [], [],
        [_objection("W.", "weight"), _objection("D.", "doubt")],
    )
    frueher = archive(frueher, alarme, [], [])

    stehen, geaendert = earlier_split(
        frueher, [], ["Zitat A. Zitat W. Zitat D."]
    )

    assert [e["finding"]["text"] for e in stehen] == [
        f"A.{EARLIER_MARK}", f"D.{EARLIER_MARK}", f"W.{EARLIER_MARK}",
    ]
    assert geaendert == []


def test_a_quote_in_the_posting_counts_as_standing():
    frueher = archive([], [], [], [], [_objection("S.", "doubt")])

    stehen, _ = earlier_split(frueher, [], ["Wir suchen Zitat S. im Team."])

    assert [e["finding"]["text"] for e in stehen] == [f"S.{EARLIER_MARK}"]
