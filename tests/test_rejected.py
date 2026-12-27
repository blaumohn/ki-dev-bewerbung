"""Abgelehnte Wortlaute: Vergleich und was ``revise`` damit macht."""

import json
import tomllib
from types import SimpleNamespace

import pytest
from ablage_hilfen import antwort
from ablauf_beispiele import _befund, _ersetzung
from ablauf_hilfen import (
    KORREKTUR_TEXT,
    OHNE_ALARM,
    OHNE_BEFUND,
    PRUEFER_TEXT,
    SCHREIBER_TEXT,
)
from blind_hilfen import OHNE_EINDRUCK
from test_claim_inputs import JA, NEIN, Daten, _aussage, _schreiben
from test_inherited_answers import _antworten_setzen, _uebergabe
from test_previous import _previous
from test_revise import _eingabe, _record, _record_aendern, _revise
from test_start import Anwender, _rolle

from bewerbung.daten import WURZEL, StartFehler
from bewerbung.rejected import Rejected
from bewerbung.rejected_previous import mark_rejected
from bewerbung_ops import blocks
from bewerbung_ops.claim_blocks import REJECTED_STATES
from bewerbung_ops.previous import previous_pruefen

NEU = "Er hält 40 Server am Laufen."
KOPF = "## Abgelehnte Aussagen; nicht übernehmen"


def _abgelehnt(*texte, **weitere):
    claims = {
        f"n{n}": {"text": t, "status": "abgelehnt"} for n, t in enumerate(texte)
    }
    return Rejected.of({**claims, **weitere})


# Vergleich
@pytest.mark.parametrize(("wortlaut", "text", "gilt"), [
    ("Ja", "Java-Entwickler", False),
    ("Ja", "Ja, seit 2019.", False),
    ("Ja", " JA\n", True),
    ("40 Server", "Er betreut 40 Server.", False),
    ("Er plant Netze", "Seit 2019: er  PLANT\nNetze, gern.", True),
    ("Er plant Netze", "Er plant Netzere.", False),
    ("Er plant Netze", "Leer plant Netze", False),
    # Der Strich ist kein Wort.
    ("Leitung – IT", "Er hatte die Leitung – IT und Einkauf.", False),
    ("(Er plant Netze.)", "So: (Er plant Netze.)Ende", True),
    ("C++ seit 2019", "Er schreibt C++ seit 2019.", True),
])
def test_vergleich_an_wortgrenzen_und_ab_drei_woertern(wortlaut, text, gilt):
    assert _abgelehnt(wortlaut).claims_of(text) == (["n0"] if gilt else [])


def test_kurzer_wortlaut_haelt_den_start_nie(tmp_path):
    """Er gilt nur gegenüber Aussage und Antwort mit gleichem ganzen Text."""
    daten = Daten(tmp_path)
    (daten.daten / "anschreiben.md").unlink()

    daten.lauf(
        **_aussage("kurz", "Ja", "abgelehnt"), **_aussage("ja2", "ja", "bestaetigt"),
        **{
            "lebenslauf.yaml": "titel: Java-Entwickler\numzug: ' ja '\n",
            "anschreiben/de/web.md": "Ja", "anschreiben/de/bausteine/kopf.md": "ja\n",
            "antworten/0001.yaml": [antwort("Ja, gern."), antwort(" JA ")],
        },
    )

    assert daten.texte("belegt") == []
    assert [a["answer"] for a in daten.kopie("antworten/0001.yaml")] == ["Ja, gern."]


def test_wortlaut_ab_drei_woertern_haelt_den_start_als_feldwert(tmp_path):
    with pytest.raises(StartFehler, match=r"aussage:netze in lebenslauf\.yaml"):
        Daten(tmp_path).lauf(
            **_aussage("netze", "Er plant Netze", "abgelehnt"),
            **{"lebenslauf.yaml": "notiz: er plant netze\n"},
        )


# Frühere Antworten
def _frage(text, **felder):
    return {"kind": "motivation", "question": "Warum diese Stelle?",
            "answer": text, "confirmed": True, **felder}


def _gilt(rejected, eintrag, eigene, alle):
    """Ob der Eintrag nach ``mark_rejected`` noch gilt."""
    previous, _, entfallen = mark_rejected(
        _previous(pre_answers=[eintrag]), eigene, alle, rejected,
    )
    (danach,) = previous["pre_answers"]
    if danach == eintrag:
        assert entfallen == []
        return True
    assert entfallen == [("n0", eintrag["question"])]
    assert danach == {**eintrag, "answer": None, "confirmed": False}
    return False


def test_umformulierte_antwort_folgt_der_ablehnung_ihrer_aussage():
    nein, frage = _abgelehnt(NEIN), _frage(NEU)
    alt = antwort("roh", wording=NEIN)
    gut = antwort("Ich mag Steine.")

    assert not _gilt(nein, frage, [alt], [alt])
    # Nach einem revise liegt die Antwort unter einer älteren Nummer.
    assert not _gilt(nein, frage, [], [alt, antwort(f"{NEIN} Gern.")])
    # Dort hat eine andere Bewerbung auf dieselbe Frage anders geantwortet.
    assert _gilt(nein, frage, [], [gut, alt])
    assert _gilt(nein, frage, [], [])
    # Der abgelehnte Wortlaut selbst entfällt immer.
    assert not _gilt(nein, _frage(NEIN), [], [gut])
    assert _gilt(nein, frage, [antwort(NEIN, question="Andere?")], [])
    assert _gilt(nein, frage, [antwort(NEIN, kind="evidence")], [])
    assert _gilt(nein, frage, [gut], [gut, alt])
    assert not _gilt(nein, frage, [alt], [gut, alt])
    assert _gilt(nein, _frage(None, confirmed=False), [alt], [alt])


# Frühere Bewerbung
def test_previous_bleibt_und_nennt_den_abgelehnten_wortlaut():
    vorher = _previous(plaetze={"bezug": f"Hallo. {NEIN}", "stelle": "x"})
    vorher["vorschlag"] = {**vorher["vorschlag"], "notiz": [NEIN.upper()]}

    danach, orte, _ = mark_rejected(vorher, [], [], _abgelehnt(NEIN, JA, "x"))

    assert orte == [("n0", "Brief"), ("n0", "Vorschlag")]
    assert danach == {**vorher, "rejected_claims": [NEIN]}


def test_previous_ohne_abgelehntes_bekommt_kein_neues_feld():
    vorher = _previous(pre_answers=[_frage(JA)])

    assert mark_rejected(vorher, [], [], _abgelehnt(NEIN)) == (vorher, [], [])


def test_vertrag_von_previous_kennt_rejected_claims():
    previous_pruefen(_previous(rejected_claims=[NEIN]))

    with pytest.raises(ValueError, match=r"rejected_claims\.0: nicht leerer Text"):
        previous_pruefen(_previous(rejected_claims=[" "]))


@pytest.mark.parametrize(("zustand", "sieht"), [
    ("auswahl", True), ("pre_questions", True), ("wording", True),
    ("brief", True), ("ueberarbeitung", True), ("pruefung", False),
    ("nachbesserung", False),
])
def test_nur_auswaehler_und_schreiber_sehen_abgelehntes(zustand, sieht):
    def block(previous):
        return "\n".join(blocks.BLOCKS["confirmed_claims"](SimpleNamespace(
            state=zustand, data={
                "confirmed_claims": [], "confirmed_details": {}, **previous,
            },
        )))

    text = block({"previous": {"rejected_claims": ["Erste\n## Zeile"]}})

    assert (KOPF in text) == sieht
    assert text.endswith("\n\n    Erste\n    ## Zeile") == sieht
    # Kein revise, und ein Lauf von vor dem Feld.
    for alt in ({}, {"previous": None}, {"previous": {}}):
        assert block(alt) == ""


def test_jeder_zustand_von_auswaehler_und_schreiber_nennt_abgelehntes():
    ablauf = tomllib.loads((WURZEL / "bewerbung.toml").read_text("utf-8"))

    zustaende = {
        z["id"] for z in ablauf["state"] for o in z.get("operation", [])
        if o.get("role") in ("auswaehler", "schreiber")
    }

    assert set(REJECTED_STATES) == zustaende


def test_revise_nennt_abgelehntes_im_alten_brief_und_haelt_nicht(tmp_path):
    """Eine umformulierte Antwort: abgelehnt ist ihr alter Wortlaut."""
    anwender = Anwender(tmp_path)
    assert anwender.starte("--sprache", "de").returncode == 0
    frage = _frage(NEU)
    _antworten_setzen(anwender, [frage])
    _record_aendern(lambda r: r["data"]["plaetze"].update(
        {next(iter(r["data"]["plaetze"])): f"Guten Tag. {NEU} {JA}"},
    ))(anwender)
    _schreiben(anwender.daten, {
        "antworten/0001.yaml": [antwort("roh", wording=NEIN)],
        **_aussage("zahl", NEIN, "abgelehnt"), **_aussage("ja", JA, "abgelehnt"),
    })

    ergebnis = _revise(anwender)

    assert ergebnis.returncode == 0, ergebnis.stderr
    for kennung in ("zahl", "ja"):
        assert (
            f"Abgelehnt, wird nicht übernommen: aussage:{kennung} in Brief der "
            "Bewerbung 0001\n"
        ) in ergebnis.stdout
    assert (
        "Abgelehnt, Antwort entfällt: aussage:zahl in Bewerbung 0001, "
        f"Frage: {frage['question']}\n"
    ) in ergebnis.stdout
    assert JA not in ergebnis.stdout.partition("Start: ")[0]
    previous = json.loads(
        (_eingabe(anwender, "0002") / "previous.json").read_text("utf-8")
    )
    assert NEU in str(previous["plaetze"])
    assert previous["rejected_claims"] == [JA, NEU]
    daten = _record(anwender, "0002")["data"]
    assert daten["pre_answers"] == [{**frage, "answer": None, "confirmed": False}]
    assert daten["confirmed_claims"] == []
    abschnitt = _uebergabe(anwender, SCHREIBER_TEXT).partition(KOPF)[2]
    assert f"\n    {JA}\n\n    {NEU}\n" in abschnitt
    assert KOPF not in _uebergabe(anwender, PRUEFER_TEXT)


def test_nur_pruefen_nennt_abgelehntes_in_der_korrektur(tmp_path):
    """Dort ist die Korrekturrunde der einzige Aufruf des Schreibers."""
    anwender = Anwender(tmp_path)
    assert anwender.starte("--sprache", "de").returncode == 0
    _record_aendern(lambda r: r["data"]["plaetze"].update(
        {next(iter(r["data"]["plaetze"])): JA},
    ))(anwender)
    _schreiben(anwender.daten, _aussage("ja", JA, "abgelehnt"))
    anwender.schreibe("profil.toml", "".join([
        _rolle("auswaehler"), _rolle("schreiber", _ersetzung((JA, "Gern."))),
        _rolle("korrektor"), _rolle("uebersetzer"),
        _rolle("letter_checker", *OHNE_ALARM),
        _rolle("blind_reader", *OHNE_EINDRUCK),
        _rolle("pruefer", _befund("brief", "Unklar."), OHNE_BEFUND),
    ]))

    ergebnis = anwender.rufe("revise", "0001", "--nur-pruefen")

    assert ergebnis.returncode == 0, ergebnis.stderr
    abschnitt = _uebergabe(anwender, KORREKTUR_TEXT).partition(KOPF)[2]
    assert f"\n    {JA}\n" in abschnitt
