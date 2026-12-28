"""Bestand als Verweis: Keine Übergabe wächst mit Bestätigtem und Antworten."""

import json
import re
import shutil
from types import SimpleNamespace

import pytest
from ablauf_beispiele import FREIGABE_TEXT
from ablauf_hilfen import (
    PRUEFER_TEXT,
    ROLLENTEXT,
    SCHREIBER_TEXT,
    VORLAGEN,
    _fall_anlegen,
)
from eingabe_hilfen import aussage
from test_confirmation import BLOCK, _message
from test_pre_questions import FRAGEN_TEXT, GRUND, _halt
from test_resume_changes_flow import TITEL, _add_title, _with_change
from vorab_hilfen import _vorab_antwort

from bewerbung_ops.block_teile import FORMER_WORDING
from bewerbung_ops.claim_blocks import confirmed_claims
from bewerbung_ops.entry_files import dump_entries, write_entries
from bewerbung_ops.pre_question_blocks import earlier_answers
from bewerbung_ops.run_claims import read_confirmed_claims, write_run_claims
from bewerbung_ops.stock_files import answers_line, confirmed_line

GRENZE = 60000
LESER_TEXT = (VORLAGEN / "letter-check.txt").read_text("utf-8")
BELEGT = "eingabe/aussagen/belegt.yaml"
ANTWORTEN = "eingabe/antworten"
FRUEHER = "## Frühere Antworten des Menschen"
FUELLTEXT = "Erfundener Bestand für den Test der Übergabe. " * 7

ANGABEN = [
    aussage(f"Angabe {n}: {FUELLTEXT.strip()}", id=f"a{n}") for n in range(300)
]
FRUEHERE = [
    {
        "kind": "motivation", "question": f"Warum Stelle {n}?",
        "answer": f"Antwort {n}: {FUELLTEXT.strip()}", "title": f"Stelle {n}",
    }
    for n in range(200)
]
# Der kleine Bestand ist das Ende des großen: Beide Läufe nutzen dasselbe.
BESTAENDE = {
    "klein": (ANGABEN[-3:], FRUEHERE[-2:]), "gross": (ANGABEN, FRUEHERE),
}


def _antworten_schreiben(ordner, antworten):
    """Je Datei höchstens drei Antworten, wie aus mehreren Bewerbungen."""
    for start in range(0, len(antworten), 3):
        write_entries(
            ordner / ANTWORTEN / f"{start:04}.yaml", antworten[start:start + 3],
        )


def _lauf(tmp_path, angaben, antworten):
    """Bis zur Freigabe; Beleg und Vorschlag kommen aus dem Bestand."""
    fall = _fall_anlegen(tmp_path, "--handoff-max-chars", str(GRENZE))
    write_run_claims(fall.ordner, angaben, [])
    _antworten_schreiben(fall.ordner, antworten)
    _add_title(fall)
    beleg = {"beleg": "bestaetigt", "wert": angaben[-1]["text"]}
    halt = fall.starte(
        _with_change(beleg, TITEL, "Neuer Titel"),
        vorab=[_vorab_antwort(
            fall.ordner, antworten[-1]["answer"], "lebenslauf:kenntnisse",
        )],
    )
    meldung = _message(fall)
    ende = fall.beantworte_vorab({"number": 1, "suggestion": 1})
    return SimpleNamespace(fall=fall, halt=halt, meldung=meldung, ende=ende)


@pytest.fixture(scope="module")
def laeufe(tmp_path_factory):
    return {
        name: _lauf(tmp_path_factory.mktemp(name), *bestand)
        for name, bestand in BESTAENDE.items()
    }


def _ohne_zahlen(text):
    """Die Verweiszeilen ohne Anzahl und Zeichenzahl."""
    return re.sub(
        r"^- eingabe/(?:aussagen/belegt\.yaml|antworten/) \(.*\)$",
        lambda zeile: re.sub(r"\d+", "N", zeile[0]), text, flags=re.MULTILINE,
    )


def _vergleichbar(fall):
    """Alle Übergaben, ohne die Pfade und die Kennung dieses Laufs."""
    return [
        _ohne_zahlen(text).replace(str(fall.ordner.parent), "ORT").replace(
            fall.bead, "VORGANG"
        )
        for text in fall.uebergaben("")
    ]


# Ganze Läufe
def test_grosser_bestand_erreicht_die_vorabfragen(laeufe):
    halt = laeufe["gross"].halt

    assert len(dump_entries(ANGABEN)) > GRENZE
    assert len(dump_entries(FRUEHERE)) > GRENZE
    assert (halt["status"], halt["state"]) == ("awaiting_input", "pre_question")
    (uebergabe,) = laeufe["gross"].fall.uebergaben(FRAGEN_TEXT)
    assert len(uebergabe) < GRENZE
    assert f"- {ANTWORTEN}/ (200 Antworten in 67 Dateien, " in uebergabe


def test_uebergaben_unterscheiden_sich_nur_in_den_zahlen(laeufe):
    klein, gross = laeufe["klein"], laeufe["gross"]

    assert klein.ende["state"] == gross.ende["state"] == "freigabe"
    assert klein.fall.uebergaben("") != gross.fall.uebergaben("")
    assert _vergleichbar(klein.fall) == _vergleichbar(gross.fall)


def test_jeder_abschnitt_der_angaben_nennt_die_datei(laeufe):
    fall = laeufe["gross"].fall

    mit = [t for t in fall.uebergaben("") if BLOCK in t]
    for rolle in (
        ROLLENTEXT, FRAGEN_TEXT, SCHREIBER_TEXT, PRUEFER_TEXT, LESER_TEXT,
    ):
        assert any(t.startswith(rolle.rstrip()) for t in mit), rolle[:30]
    for uebergabe in mit:
        assert f"- {BELEGT} (300 Angaben, " in uebergabe


def test_fruehere_antwort_ist_vorschlag_mit_herkunft(laeufe):
    antwort = FRUEHERE[-1]

    for lauf in laeufe.values():
        assert (
            f"Fundstelle: frühere Antwort ({antwort['title']})\n\n"
            f"        {antwort['answer']}"
        ) in lauf.meldung


def test_angabe_aus_dem_bestand_belegt_die_auswahl(laeufe):
    fall = laeufe["gross"].fall

    assert len(fall.uebergaben(ROLLENTEXT)) == 1
    (freigabe,) = fall.uebergaben(FREIGABE_TEXT)
    assert "nachher: Neuer Titel" in freigabe
    assert f"Beleg bestätigte Angabe: {ANGABEN[-1]['text']}" in freigabe


def test_im_lauf_bestaetigtes_steht_weiter_im_wortlaut(laeufe):
    fall = laeufe["gross"].fall

    for rolle in (SCHREIBER_TEXT, PRUEFER_TEXT, LESER_TEXT):
        uebergaben = fall.uebergaben(rolle)
        assert uebergaben
        for uebergabe in uebergaben:
            _, _, rest = uebergabe.partition(f"- {BELEGT} (")
            assert rest.partition("\n")[2].startswith(f"\n    {GRUND}\n")


def test_fehlende_datei_haelt_vor_dem_schreiber_und_nennt_den_pfad(fall):
    write_run_claims(fall.ordner, ANGABEN[:3], [])
    halt = _halt(fall, _vorab_antwort(fall.ordner))
    shutil.rmtree(fall.ordner / "eingabe" / "aussagen")

    status = fall.beantworte_vorab()

    assert status["state"] == "brief"
    assert status["status"] != "awaiting_input"
    assert f"{BELEGT} fehlt" in json.dumps(status, ensure_ascii=False)
    assert status["usage"]["calls"] == halt["usage"]["calls"]
    assert fall.uebergaben(SCHREIBER_TEXT) == []


def test_ohne_fruehere_antworten_und_ordner_geht_der_lauf_weiter(fall):
    assert not (fall.ordner / ANTWORTEN).exists()

    _halt(fall, _vorab_antwort(fall.ordner))

    (uebergabe,) = fall.uebergaben(FRAGEN_TEXT)
    assert FRUEHER not in uebergabe
    assert fall.beantworte_vorab()["state"] == "freigabe"


# Block und Lesegrenze
def _angaben_block(ordner, zustand, angaben, **daten):
    ordner.mkdir()
    write_run_claims(ordner, angaben, [])
    texte, details = read_confirmed_claims(ordner)
    with pytest.MonkeyPatch.context() as patch:
        patch.chdir(ordner)
        return "\n".join(confirmed_claims(SimpleNamespace(state=zustand, data={
            "confirmed_claims": texte, "confirmed_details": details, **daten,
        })))


@pytest.mark.parametrize("zustand", [
    "wording", "ueberarbeitung", "nachbesserung",
])
def test_block_waechst_in_keinem_uebrigen_zustand(tmp_path, zustand):
    klein, gross = (
        _angaben_block(tmp_path / name, zustand, angaben)
        for name, (angaben, _) in BESTAENDE.items()
    )

    assert f"- {BELEGT} (300 Angaben, " in gross
    assert klein != gross
    assert _ohne_zahlen(klein) == _ohne_zahlen(gross)


@pytest.mark.parametrize(("zustand", "vermerkt"), [
    ("brief", True), ("pruefung", False),
])
def test_frueherer_wortlaut_im_bestand_steht_mit_vermerk_da(
    tmp_path, zustand, vermerkt,
):
    alt, anderer = (a["text"] for a in ANGABEN[:2])
    antwort = {
        "kind": "motivation", "question": "Warum?", "answer": "Neu.",
        "confirmed": True, "former_wordings": [alt],
    }

    block = _angaben_block(
        tmp_path / "fall", zustand, ANGABEN[:2], pre_answers=[antwort],
    )

    assert f"- {BELEGT} (2 Angaben, " in block
    assert (f"    {alt}\n      {FORMER_WORDING}\n" in block) is vermerkt
    assert (alt in block) is vermerkt
    assert anderer not in block


def test_verweise_nennen_anzahl_und_zeichen(tmp_path):
    write_run_claims(tmp_path, ANGABEN[:3], [])
    _antworten_schreiben(tmp_path, FRUEHERE[:4])
    texte, _ = read_confirmed_claims(tmp_path)

    zeichen = len((tmp_path / BELEGT).read_text("utf-8"))
    assert confirmed_line(tmp_path, texte) == (
        f"- {BELEGT} (3 Angaben, {zeichen} Zeichen)"
    )
    zeichen = sum(
        len(p.read_text("utf-8")) for p in (tmp_path / ANTWORTEN).iterdir()
    )
    assert answers_line(tmp_path, FRUEHERE[:4]) == (
        f"- {ANTWORTEN}/ (4 Antworten in 2 Dateien, {zeichen} Zeichen)"
    )


def test_fehlende_angabe_nennt_die_datei_ohne_den_wert(tmp_path):
    write_run_claims(tmp_path, ANGABEN[:1], [])
    texte = [a["text"] for a in ANGABEN[:2]]

    with pytest.raises(ValueError, match="1 von 2 Einträgen") as fehler:
        confirmed_line(tmp_path, texte)

    assert BELEGT in str(fehler.value)
    assert "Angabe 1" not in str(fehler.value)


def _ohne_ordner(ordner):
    shutil.rmtree(ordner)


def _ohne_datei(ordner):
    (ordner / "0003.yaml").unlink()


def _ungueltig(ordner):
    (ordner / "0003.yaml").write_text("- answer: Antwort 3\n", "utf-8")


@pytest.mark.parametrize(("stoeren", "meldung"), [
    (_ohne_ordner, f"{ANTWORTEN}/ fehlt"),
    (_ohne_datei, f"{ANTWORTEN}/: 1 von 4 Einträgen"),
    (_ungueltig, f"{ANTWORTEN}/0003.yaml: antworten.0."),
])
def test_fehlende_fruehere_antwort_haelt_und_nennt_den_pfad(
    tmp_path, monkeypatch, stoeren, meldung,
):
    _antworten_schreiben(tmp_path, FRUEHERE[:4])
    monkeypatch.chdir(tmp_path)
    turn = SimpleNamespace(data={"earlier_answers": FRUEHERE[:4]})
    assert FRUEHER in earlier_answers(turn)
    stoeren(tmp_path / ANTWORTEN)

    with pytest.raises(ValueError, match=re.escape(meldung)) as fehler:
        earlier_answers(turn)

    assert "Antwort 3" not in str(fehler.value)
