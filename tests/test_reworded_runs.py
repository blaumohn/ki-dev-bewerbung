"""Ganze Läufe: Der beanstandete Wortlaut einer Antwort kommt nicht zurück."""

import json
import shlex
import subprocess
import sys
from types import SimpleNamespace

import pytest
import yaml
from ablauf_beispiele import ERSTER_BRIEF, _befund, _ersetzung
from ablauf_hilfen import (
    OHNE_ALARM,
    OHNE_BEFUND,
    SCHREIBER_TEXT,
    WURZEL,
    _brief,
)
from blind_hilfen import OHNE_EINDRUCK, freigabe_meldung
from test_previous import _previous, _starte
from test_revise import _record, _record_aendern, _revise, _status, _zeile
from test_start import ANTWORT, VORAB, Anwender, _rolle
from vorab_hilfen import _vorab_antwort

from bewerbung_ops.block_teile import FORMER_WORDING
from bewerbung_ops.findings_blocks import DEMOTED, REWORDED_HEADING

FRAGE = VORAB["proposal"]["motivation"]["text"]
ALT = "Ich nenne Grund 1."
MITTE = "Ich nenne einen Grund."
NEU = "Mich überzeugt Ihr Prüfstand."
HINWEIS = "Der Satz mit dem Grund klingt hölzern."
ERSTE_ANTWORT = {"number": 1, "suggestion": 1}


def _mit(bezug, **weitere):
    return {**_brief({**ERSTER_BRIEF, "bezug": bezug}), **weitere}


def _profil(anwender, schreiber, pruefer):
    anwender.schreibe("profil.toml", "".join([
        _rolle("auswaehler", ANTWORT, VORAB), _rolle("schreiber", *schreiber),
        _rolle("korrektor"), _rolle("uebersetzer"),
        _rolle("letter_checker", *OHNE_ALARM),
        _rolle("blind_reader", *OHNE_EINDRUCK), _rolle("pruefer", *pruefer),
        "\n[limits]\nmax_agent_calls = 15\n",
    ]))


def _antworten(ergebnis):
    """Die bestätigten Wortlaute und die früheren je Antwort."""
    return [
        (e["answer"], e["confirmed"], e.get("former_wordings", []))
        for e in ergebnis["pre_answers"]
    ]


def _meldung(anwender, nummer):
    return freigabe_meldung(
        SimpleNamespace(laufordner=anwender.daten / "laeufe" / nummer)
    )


def _uebergaben(anwender, nummer):
    ordner = anwender.daten / "laeufe" / nummer / "handoffs" / "turns"
    texte = [p.read_text("utf-8") for p in sorted(ordner.rglob("*")) if p.is_file()]
    return [t for t in texte if t.startswith(SCHREIBER_TEXT.rstrip())]


def _setze_fort(anwender, start, name, antwort):
    """Den Befehl, den ``start`` unter ``name`` nennt, mit ``antwort``."""
    befehl = shlex.split(_zeile(start.stdout, name).partition(": ")[2])
    befehl[befehl.index("--answer") + 1] = json.dumps(antwort)
    ergebnis = subprocess.run(
        befehl, cwd=WURZEL, env=anwender.env, capture_output=True, text=True,
        check=False, timeout=180,
    )
    assert ergebnis.returncode == 0, ergebnis.stderr
    return json.loads(ergebnis.stdout)


def test_the_criticized_wording_returns_in_neither_application(tmp_path):
    """Korrektur ALT → MITTE, Hinweis → NEU, danach ``revise``."""
    anwender = Anwender(tmp_path)
    _profil(
        anwender,
        [_mit(ALT), _ersetzung((ALT, MITTE)),
         _mit(NEU, reworded=[{"number": 1, "text": NEU}])],
        [_befund("brief", f"„{ALT}“ ist unklar."), OHNE_BEFUND, OHNE_BEFUND],
    )
    # Ohne ``anwender.starte``: Das ließe alle Vorabfragen weg.
    start = subprocess.run(
        [sys.executable, "-m", "bewerbung", "start", str(anwender.stelle),
         "--sprache", "de"],
        cwd=WURZEL, env=anwender.env, capture_output=True, text=True,
        check=False, timeout=180,
    )
    assert start.returncode == 0, start.stderr
    _setze_fort(anwender, start, "Vorabfragen beantworten", {
        "event": "answered", "answers": [ERSTE_ANTWORT],
    })
    vorher = _record(anwender, "0001")["data"]
    assert _antworten(vorher) == [(MITTE, True, [ALT])]
    assert REWORDED_HEADING not in _meldung(anwender, "0001")

    status = _setze_fort(anwender, start, "Brief ändern", {
        "event": "brief_aendern", "hinweis": HINWEIS,
    })

    assert status["state"] == "freigabe"
    daten = _record(anwender, "0001")["data"]
    assert _antworten(daten) == [(NEU, True, [ALT, MITTE])]
    assert daten["reworded"] == []
    # Der neue Wortlaut stammt von der KI und belegt im selben Lauf nichts.
    assert daten["confirmed_claims"] == vorher["confirmed_claims"]
    assert ALT in daten["confirmed_claims"]
    assert (
        f"Frage:\n    {FRAGE}\nFrüherer Wortlaut:\n    {ALT}\n"
        f"Früherer Wortlaut:\n    {MITTE}\nJetziger Wortlaut:\n    {NEU}\n"
    ) in _meldung(anwender, "0001")
    # Der Entwurf nach der Korrektur sieht den nachgeführten Stand.
    letzte = _uebergaben(anwender, "0001")[-1]
    assert f"Antwort:\n\n    {MITTE}\n\n{FORMER_WORDING}:\n\n    {ALT}" in letzte

    _profil(anwender, [_mit(NEU)], [OHNE_BEFUND])
    ergebnis = _revise(anwender)

    assert ergebnis.returncode == 0, ergebnis.stderr
    assert _status(ergebnis)["state"] == "freigabe"
    assert _antworten(_record(anwender, "0002")["data"]) == [
        (NEU, True, [ALT, MITTE]),
    ]
    (uebergabe,) = _uebergaben(anwender, "0002")
    assert f"Antwort:\n\n    {NEU}\n" in uebergabe
    for frueher in (ALT, MITTE):
        assert f"{FORMER_WORDING}:\n\n    {frueher}\n" in uebergabe
    brief = anwender.daten / "bewerbungen/0002/ausgabe/anschreiben.md"
    assert ALT not in brief.read_text("utf-8")


@pytest.fixture(scope="module")
def frueher(tmp_path_factory):
    """Bewerbung 0001 an der Freigabe; ihr Brief enthält ``ALT`` nicht."""
    anwender = Anwender(tmp_path_factory.mktemp("frueher"))
    erster = anwender.starte("--sprache", "de")
    assert erster.returncode == 0, erster.stderr
    return anwender


@pytest.mark.parametrize(("hinweise", "laufdatum", "gilt"), [
    ([HINWEIS], None, False), ([HINWEIS], True, False),
    ([], None, True), ([HINWEIS], False, True),
], ids=["älter-mit-hinweis", "hinweis-jünger", "ohne-hinweis",
        "antwort-jünger"])
def test_revise_demotes_only_after_a_later_hint(
    frueher, hinweise, laufdatum, gilt,
):
    def aendern(record):
        record["data"]["pre_answers"] = [{
            "kind": "motivation", "question": FRAGE, "answer": ALT,
            "confirmed": True,
        }]
        record["data"].pop("hint_after_answers", None)
        if laufdatum is not None:
            record["data"]["hint_after_answers"] = laufdatum

    _record_aendern(aendern)(frueher)
    datei = frueher.daten / "bewerbungen/0001/ausgabe/hinweise.yaml"
    datei.write_text(yaml.safe_dump(hinweise), "utf-8")

    ergebnis = frueher.rufe("revise", "0001", "--nur-pruefen")

    assert ergebnis.returncode == 0, ergebnis.stderr
    nummer = _zeile(ergebnis.stdout, "Bewerbung").split()[1]
    assert _antworten(_record(frueher, nummer)["data"]) == [
        (ALT, True, []) if gilt else (ALT, False, [ALT]),
    ]
    assert (DEMOTED in _meldung(frueher, nummer)) is not gilt


def test_revise_demotes_a_sentence_left_only_inside_a_longer_one(frueher):
    kurz = "I like it."

    def aendern(record):
        daten = record["data"]
        daten["pre_answers"] = [{
            "kind": "motivation", "question": FRAGE, "answer": kurz,
            "confirmed": True,
        }]
        daten.pop("hint_after_answers", None)
        daten["plaetze"]["bezug"] = f"After years, {kurz}"

    _record_aendern(aendern)(frueher)
    datei = frueher.daten / "bewerbungen/0001/ausgabe/hinweise.yaml"
    datei.write_text(yaml.safe_dump([HINWEIS]), "utf-8")

    ergebnis = frueher.rufe("revise", "0001", "--nur-pruefen")

    assert ergebnis.returncode == 0, ergebnis.stderr
    nummer = _zeile(ergebnis.stdout, "Bewerbung").split()[1]
    daten = _record(frueher, nummer)["data"]
    assert kurz in daten["plaetze"]["bezug"]
    assert _antworten(daten) == [(kurz, False, [kurz])]


def test_revise_rejects_a_wrong_hint_after_answers(frueher):
    _record_aendern(
        lambda r: r["data"].update(hint_after_answers="geheim")
    )(frueher)

    ergebnis = frueher.rufe("revise", "0001", "--nur-pruefen")

    assert ergebnis.returncode == 1
    assert "data.hint_after_answers: true oder false" in ergebnis.stderr
    assert "geheim" not in ergebnis.stderr


def test_answer_given_after_the_hint_stays_confirmed_without_its_sentence(gross):
    """``revise`` mit Hinweis zu einer Bewerbung ohne Antworten fragt noch."""
    _starte(gross, _previous(), vorab=[_vorab_antwort(gross.ordner)])

    status = gross.beantworte_vorab(ERSTE_ANTWORT)

    assert status["state"] == "freigabe"
    record = json.loads((gross.laufordner / "record.json").read_text("utf-8"))
    assert record["data"]["hinweise"]
    assert _antworten(record["data"]) == [(ALT, True, [])]
    assert "## Bestätigte Texte, die nicht im Brief stehen" in (
        freigabe_meldung(gross)
    )
