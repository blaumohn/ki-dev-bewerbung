"""Restliste: jeder Fund einer prüfenden Rolle steht nummeriert an der Freigabe."""

import json
import os
import re
from types import SimpleNamespace

import pytest
import yaml
from ablauf_beispiele import ERSTER_BRIEF, _ersetzung, _wege
from ablauf_hilfen import (
    OHNE_BEFUND,
    _antwort,
    _brief,
    _fall_anlegen,
    _letter_check,
    _ohne_bogen,
)
from blind_hilfen import _blind_read, _einwand, freigabe_meldung

from bewerbung_ops import collect_findings
from bewerbung_ops.findings import (
    EARLIER_MARK as EARLIER,
)
from bewerbung_ops.findings import (
    FINDING_SCHEMA,
    archive,
    earlier_split,
    open_entries,
    restliste,
)
from bewerbung_ops.letter_check import read_letter_questions
from bewerbung_ops.validierung import pruefen

ALARM = "same_facts"
FINDING = {f["id"]: f["finding"] for f in read_letter_questions()}[ALARM]
ZITAT = "Ich mag Python."
ERSATZ = "Ich arbeite mit Python."
IM_LEBENSLAUF = "Webdienste in Python entwickelt"
FELDER = {"kind", "text", "refs", "suggestions", "free_text"}

BEHALTEN = [{"number": 1, "reason": "Dazu gibt es keine Tatsache."}]
KEPT = _einwand("Einwand A.", "Zitat A.")
OFFEN_B = _einwand("Zweifel B.", "Zitat B.")
GEWICHT = _einwand("Gewicht W.", "Zitat W.", kind="weight")
ENTSCHIEDEN = _einwand(
    "Entschieden D.", "Zitat D.", decided="kontakt_platzhalter",
)
EINDRUCK = _blind_read(
    zitate={"stumbles": ["Zitat S.", "Zitat S2."]}, stumbles="Stolpern S.",
    einwaende=[GEWICHT, ENTSCHIEDEN, OFFEN_B],
)
HINWEIS = "Anschreiben kürzer."
FRUEHER = " (aus einer früheren Lesung)"


def _alarm(zitat):
    return _letter_check(ALARM, zitat=zitat)


def _lauf_mit_allen_funden(fall):
    """Alarm, behaltener, offener und entschiedener Einwand, Stolpern."""
    return fall.starte(
        _antwort(),
        schreiber=(
            _brief(ERSTER_BRIEF), _ersetzung((ZITAT, ERSATZ)),
            _ersetzung(kept=BEHALTEN),
        ),
        pruefer=(OHNE_BEFUND,) * 4,
        letter_checker=(_alarm(ZITAT), _alarm(ERSATZ), _alarm(ERSATZ)),
        blind_reader=(_blind_read(einwaende=[KEPT]), EINDRUCK),
    )


def _letzte(fall, feld):
    """Der letzte Wert von ``feld`` in den Ergebnissen der Schritte."""
    werte = [
        daten["result"][feld]
        for datei in sorted((fall.laufordner / "artifacts").glob("*.json"))
        if feld in (daten := json.loads(datei.read_text("utf-8")))["result"]
    ]
    return werte[-1]


def _restliste(fall):
    datei = fall.ausgabe / "restliste.yaml"
    return yaml.safe_load(datei.read_text("utf-8"))


def _texte(funde):
    return [f["text"] for f in funde]


def test_every_kind_of_finding_is_listed_in_order_with_verbatim_quotes(fall):
    status = _lauf_mit_allen_funden(fall)

    assert status["state"] == "freigabe"
    funde = _letzte(fall, "open_findings")
    assert _texte(funde) == [
        f"{FINDING} Fundstelle im Brief: „{ERSATZ}“",
        "Zweifel B.", "Gewicht W.",
        "Einwand A. Grund: Dazu gibt es keine Tatsache.",
        "Stolpern S.",
        "Entschieden D. (schon entschieden: kontakt_platzhalter)",
        f"Eindruck.{FRUEHER}",
    ]
    assert [f["refs"] for f in funde] == [
        [{"origin": "letter_checker", "value": ERSATZ}],
        [{"origin": "blind_reader", "value": "Zitat B."}],
        [{"origin": "blind_reader", "value": "Zitat W."}],
        [{"origin": "blind_reader", "value": "Zitat A."}],
        [{"origin": "blind_reader", "value": "Zitat S."},
         {"origin": "blind_reader", "value": "Zitat S2."}],
        [{"origin": "blind_reader", "value": "Zitat D."}],
        [],
    ]


def test_a_finding_has_exactly_the_agreed_fields(fall):
    _lauf_mit_allen_funden(fall)

    funde = _letzte(fall, "open_findings")

    assert funde
    for fund in funde:
        assert set(fund) == FELDER
        assert fund["kind"] == "finding"
        assert fund["suggestions"] == []
        assert fund["free_text"] is True
    pruefen(FINDING_SCHEMA, funde)


def test_the_approval_shows_the_same_numbered_findings_once(fall):
    _lauf_mit_allen_funden(fall)
    funde = _letzte(fall, "open_findings")

    meldung = freigabe_meldung(fall)

    assert meldung.count("## Offene Funde") == 1
    abschnitt = meldung.partition("## Offene Funde")[2]
    nummern = [int(n) for n in re.findall(r"^Fund (\d+):$", abschnitt, re.MULTILINE)]
    assert nummern == list(range(1, len(funde) + 1))
    for nummer, fund in enumerate(funde, 1):
        text = fund["text"].splitlines()
        assert f"Fund {nummer}:\n    {text[0]}" in meldung
        assert meldung.count(fund["text"]) == 1
        for ref in fund["refs"]:
            assert f"    Zitat: {ref['value']}" in meldung
    # Eindrücke bleiben, nur die Antwort auf stumbles steht nicht doppelt.
    assert "## Eindruck eines Lesers ohne Vorwissen" in meldung
    assert "Stolpern S." in meldung
    for alt in ("Übrige Alarme", "Offene Einwände", "Einwände, die die"):
        assert f"## {alt}" not in meldung


def test_restliste_names_open_and_sent_findings_with_origin(fall):
    _lauf_mit_allen_funden(fall)
    funde = _letzte(fall, "open_findings")

    eintraege = _restliste(fall)

    offen = [e for e in eintraege if e["state"] == "open"]
    gesendet = [e for e in eintraege if e["state"] == "sent_to_correction"]
    assert [e["text"] for e in offen] == _texte(funde)
    assert [e["origin"] for e in offen] == ["letter_checker"] + [
        "blind_reader"
    ] * 6
    assert [e["refs"] for e in offen] == [f["refs"] for f in funde]
    assert [e["origin"] for e in gesendet] == ["letter_checker", "blind_reader"]
    assert gesendet[0]["text"].startswith(FINDING)
    assert gesendet[1]["text"].startswith("Einwand 1 eines HR-Lesers: Einwand A.")
    assert len(eintraege) == len(offen) + len(gesendet)


def _frei(fall, antwort):
    return fall.rufe("resume", "lauf", "--answer", json.dumps(antwort))


@pytest.mark.parametrize("ereignis", ["aendern", "brief_aendern"])
def test_a_new_hint_starts_the_list_anew(fall, ereignis):
    neuer_leser = _blind_read(stumbles="Neu N.")
    fall.starte(
        _antwort(), _antwort("Zweiter."),
        schreiber=(
            _brief(ERSTER_BRIEF), _ersetzung((ZITAT, ERSATZ)),
            _ersetzung(kept=BEHALTEN), _brief(ERSTER_BRIEF),
        ),
        pruefer=(OHNE_BEFUND,) * 6,
        letter_checker=(
            _alarm(ZITAT), _alarm(ERSATZ), _alarm(ERSATZ), _letter_check(),
        ),
        blind_reader=(_blind_read(einwaende=[KEPT]), EINDRUCK, neuer_leser),
    )
    assert len(_letzte(fall, "open_findings")) == 7

    status = _frei(fall, {"event": ereignis, "hinweis": HINWEIS})

    assert status["state"] == "freigabe"
    assert _texte(_letzte(fall, "open_findings")) == ["Neu N."]
    assert _texte(_restliste(fall)) == ["Neu N."]
    assert [e["state"] for e in _restliste(fall)] == ["open"]
    meldung = freigabe_meldung(fall)
    for alt in ("Zweifel B.", "Einwand A.", FINDING):
        assert alt not in meldung


def test_two_rejections_hold_at_the_approval_and_keep_the_alarms(fall):
    falsch = {**_blind_read(), "blind_answers": []}

    status = fall.starte(
        _antwort(), schreiber=(_brief(ERSTER_BRIEF), _ersetzung((ZITAT, ERSATZ))),
        pruefer=(OHNE_BEFUND,) * 2,
        letter_checker=(_alarm(ZITAT), _alarm(ERSATZ)),
        blind_reader=(falsch, falsch),
    )

    assert status["state"] == "freigabe"
    assert ("blind_result", "gave_up", "open_findings") in _wege(fall)
    assert _wege(fall)[-1] == ("open_findings", "done", "freigabe")
    assert _texte(_letzte(fall, "open_findings")) == [
        f"{FINDING} Fundstelle im Brief: „{ERSATZ}“",
    ]
    assert [e["state"] for e in _restliste(fall)] == [
        "open", "sent_to_correction",
    ]


def test_without_a_letter_the_list_is_empty_and_valid(fall):
    status = fall.starte(_ohne_bogen())

    assert status["state"] == "freigabe"
    assert _wege(fall)[-1] == ("open_findings", "done", "freigabe")
    assert _letzte(fall, "open_findings") == []
    assert _restliste(fall) == []
    assert "## Offene Funde" not in freigabe_meldung(fall)


def test_unclear_answers_keep_the_list(fall):
    _lauf_mit_allen_funden(fall)
    vorher = _letzte(fall, "open_findings")

    status = _frei(fall, {"event": "freigeben", "confirmed": [99]})

    assert status["state"] == "freigabe"
    assert _wege(fall)[-1] == ("release", "unclear", "freigabe")
    assert _letzte(fall, "open_findings") == vorher
    assert freigabe_meldung(fall).count("## Offene Funde") == 1


def test_the_run_tests_never_write_to_the_users_data_folder(tmp_path):
    fall = _fall_anlegen(tmp_path)

    assert fall.env["XDG_DATA_HOME"] == str(tmp_path / "xdg")
    assert fall.env["XDG_DATA_HOME"] != os.environ.get("XDG_DATA_HOME")
    assert tmp_path in (tmp_path / "xdg").parents


def test_op_collects_without_a_reader_answer(tmp_path):
    eingaben = {
        "letter_alarms": [], "blind_objections": [], "kept_objections": [],
        "blind_notes": [], "decided_objections": [], "earlier_findings": [],
        "fassung": {}, "sent_to_correction": [{"origin": "pruefer", "text": "B."}],
        "unsupported": [], "vorschlag": {"aussagen": []}, "bogen": None,
        "pre_answers": [], "protected_findings": [],
        "earlier_claims": [], "confirmed_claims": [],
    }

    ergebnis = collect_findings(
        SimpleNamespace(workdir=tmp_path, inputs=eingaben)
    )

    assert ergebnis == {
        "event": "done", "open_findings": [], "claim_sources": [],
        "missing_confirmed": [], "unsupported": [],
    }
    datei = tmp_path / "ausgabe" / "restliste.yaml"
    assert yaml.safe_load(datei.read_text("utf-8")) == [
        {"state": "sent_to_correction", "origin": "pruefer", "text": "B."},
    ]


def test_an_empty_quote_gives_no_ref_and_nothing_is_merged():
    doppelt = {"text": "Gleich.", "quotes": [""], "kind": "doubt"}

    eintraege = open_entries([], [doppelt, doppelt], [], [], [])

    assert [e["finding"]["text"] for e in eintraege] == ["Gleich.", "Gleich."]
    assert [e["finding"]["refs"] for e in eintraege] == [[], []]
    assert restliste(eintraege, [])[0]["state"] == "open"


def _lauf_mit_zwischenrunde(fall):
    """Funde der ersten Lesung: Alarm und Eindruck mit stehendem Zitat,
    ein entschiedener Einwand mit Zitat, das die Korrektur ändert; die
    zweite Lesung hat nur einen neuen Eindruck."""
    erste = _blind_read(
        zitate={"stumbles": [IM_LEBENSLAUF]},
        stumbles="Stolpern 1.",
        einwaende=[
            _einwand("Entschieden E.", "Ich prüfe gern.",
                     decided="kontakt_platzhalter"),
            OFFEN_B,
        ],
    )
    return fall.starte(
        _antwort(),
        schreiber=(
            _brief(ERSTER_BRIEF), _ersetzung((ZITAT, ERSATZ)),
            _ersetzung(("Ich prüfe gern.", "Ich teste gern.")),
        ),
        pruefer=(OHNE_BEFUND,) * 4,
        letter_checker=(_alarm(ZITAT), _alarm(ERSATZ), _letter_check()),
        blind_reader=(erste, _blind_read(stumbles="Stolpern 2.")),
    )


def test_findings_of_an_earlier_reading_stay_open_while_their_quote_stands(fall):
    status = _lauf_mit_zwischenrunde(fall)

    assert status["state"] == "freigabe"
    funde = _letzte(fall, "open_findings")
    assert _texte(funde) == [
        "Stolpern 2.",
        f"{FINDING} Fundstelle im Brief: „{ERSATZ}“{FRUEHER}",
        f"Stolpern 1.{FRUEHER}",
    ]
    assert funde[2]["refs"] == [
        {"origin": "blind_reader", "value": IM_LEBENSLAUF},
    ]
    meldung = freigabe_meldung(fall)
    assert meldung.count(f"Stolpern 1.{FRUEHER}") == 1
    assert "Entschieden E." not in meldung


def test_an_earlier_finding_with_a_changed_quote_is_only_in_the_restliste(fall):
    _lauf_mit_zwischenrunde(fall)

    eintraege = _restliste(fall)

    assert [e["state"] for e in eintraege] == [
        "open", "open", "open", "text_changed",
        "sent_to_correction", "sent_to_correction",
    ]
    geaendert = eintraege[3]
    assert geaendert["origin"] == "blind_reader"
    assert geaendert["text"].startswith("Entschieden E.")
    assert geaendert["refs"] == [
        {"origin": "blind_reader", "value": "Ich prüfe gern."},
    ]


def _alarm_item(text, quote):
    return {"kind": "alarm", "origin": "letter_checker", "text": text,
            "quotes": [quote]}


def test_archive_keeps_each_earlier_finding_once():
    alarme = [{"text": "A.", "quote": "Zitat A."}]

    erst = archive([], alarme, [], [])
    zweimal = archive(erst, alarme, [], [])

    assert erst == [_alarm_item("A.", "Zitat A.")]
    assert zweimal == erst


def test_a_finding_equal_to_one_of_the_last_round_stands_only_there():
    alarme = [{"text": "A.", "quote": "Zitat A."}]
    letzte = open_entries(alarme, [], [], [], [])

    stehen, geaendert = earlier_split(
        archive([], alarme, [], []), letzte, ["Zitat A."]
    )

    assert (stehen, geaendert) == ([], [])


def test_an_earlier_finding_without_a_quote_stays_open_and_a_missing_one_not():
    frueher = [
        _alarm_item("Ohne.", ""), _alarm_item("Weg.", "nicht mehr da"),
        _alarm_item("Da.", "Zitat   da"),
    ]

    stehen, geaendert = earlier_split(frueher, [], ["Zitat da und mehr"])

    assert [e["finding"]["text"] for e in stehen] == [
        "Ohne." + EARLIER, "Da." + EARLIER,
    ]
    assert [e["finding"]["text"] for e in geaendert] == ["Weg."]
