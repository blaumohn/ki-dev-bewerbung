"""Freigabe: jede unbelegte Aussage ausdrücklich beantworten, mit Quelle."""

import pytest
from ablauf_beispiele import ERSTER_BRIEF, UNBELEGT, _ersetzung, _Kontext
from ablauf_hilfen import (
    KORREKTUR_TEXT,
    OHNE_BEFUND,
    PRUEFER_TEXT,
    SCHREIBER_TEXT,
    VORLAGEN,
    _antwort,
    _brief,
    _pruefung,
    _unsupported,
)
from test_confirmation import AUSSAGEN, _answer, _ask, _entries, _message

from bewerbung_ops import confirm_named, release
from bewerbung_ops.claim_sources import claim_sources, source_text

AUSSAGE = "Bei Nordlicht Softwareentwicklung im Team geleitet."
WERT = "Softwareentwicklung"
BELEG = "lebenslauf:titel"
MIT_AUSSAGE = {**ERSTER_BRIEF, "erfahrung": f"{AUSSAGE} Ich prüfe gern."}
QUELLE = (
    f"Quelle: Belege, Fundstelle {BELEG}, belegter Wert „{WERT}“; "
    "Anschreiben."
)


def _quelle_in_freigabe(meldung, quote):
    """Die Quellzeile unter ``quote`` in der Freigabe, ohne Einrückung."""
    danach = meldung[meldung.index(f"    {quote}\n"):].splitlines()
    return next(z.strip() for z in danach if z.strip().startswith("Quelle:"))


def test_answer_per_number_confirms_and_strikes_only_rejected(fall):
    status = fall.starte(
        _antwort(AUSSAGE, wert=WERT, beleg=BELEG),
        schreiber=(_brief(MIT_AUSSAGE),),
        pruefer=(
            _pruefung(unsupported=[
                _unsupported("auswahl", AUSSAGE),
                _unsupported("brief", UNBELEGT),
            ]),
            OHNE_BEFUND,
        ),
        korrektor=(_ersetzung((AUSSAGE, f"{WERT} im Team.")),),
    )
    freigabe = _message(fall)
    aufrufe = status["usage"]["calls"]

    status = _answer(fall, [2], rejected=[1])

    assert (status["status"], status["state"]) == ("awaiting_input", "freigabe")
    # Korrektor, Prüfer, Brief-Leser und Leser ohne Vorwissen.
    assert status["usage"]["calls"] == aufrufe + 4
    assert _entries(fall) == [{"text": UNBELEGT}]
    # Ort, Fundstelle und belegter Wert stehen in der Freigabe ...
    assert _quelle_in_freigabe(freigabe, AUSSAGE) == QUELLE
    assert _quelle_in_freigabe(freigabe, UNBELEGT) == "Quelle: Anschreiben."
    # ... und gleich im Befund an den Korrektor.
    [korrektur] = fall.uebergaben(KORREKTUR_TEXT)
    assert f"„{AUSSAGE}“" in korrektur
    assert _quelle_in_freigabe(freigabe, AUSSAGE) in korrektur
    # Die bestätigte Aussage wird nicht gestrichen.
    assert f"„{UNBELEGT}“" not in korrektur
    # Der nächste Prüfer sieht die gestrichene Aussage mit derselben Quelle.
    pruefer = fall.uebergaben(PRUEFER_TEXT)[1]
    assert _quelle_in_freigabe(pruefer, AUSSAGE) == QUELLE
    abschnitt = pruefer.split("## Vom Menschen nicht bestätigte Aussagen")[1]
    assert AUSSAGE in abschnitt.split("\n## ")[0]
    assert UNBELEGT not in abschnitt.split("\n## ")[0]


def test_reviewer_sees_struck_claim_with_source_without_corrector(fall):
    status = fall.starte(
        _antwort(AUSSAGE, wert=WERT, beleg=BELEG),
        schreiber=(_brief(ERSTER_BRIEF),),
        pruefer=(
            _pruefung(unsupported=[_unsupported("auswahl", AUSSAGE)]),
            OHNE_BEFUND,
        ),
    )
    freigabe = _message(fall)
    aufrufe = status["usage"]["calls"]

    status = _answer(fall, [], rejected=[1])

    assert status["state"] == "freigabe"
    # Prüfer, Brief-Leser und Leser ohne Vorwissen; kein Korrektor.
    assert status["usage"]["calls"] == aufrufe + 3
    assert fall.uebergaben(KORREKTUR_TEXT) == []
    erste, zweite = fall.uebergaben(PRUEFER_TEXT)
    assert "nicht bestätigte Aussagen" not in erste
    quelle = _quelle_in_freigabe(freigabe, AUSSAGE)
    assert quelle == f"Quelle: Belege, Fundstelle {BELEG}, belegter Wert „{WERT}“."
    assert _quelle_in_freigabe(zweite, AUSSAGE) == quelle
    assert "nicht mehr sagen als der belegte Wert" in " ".join(zweite.split())


def test_incomplete_answers_are_unclear_and_never_strike(fall):
    aufrufe = _ask(fall)["usage"]["calls"]

    for felder, meldung in [
        ({}, "- freigeben braucht confirmed und rejected"),
        ({"confirmed": [1]}, "- freigeben braucht confirmed und rejected"),
        ({"confirmed": [], "rejected": []}, "- Die Nummern 1, 2 fehlen"),
        ({"confirmed": [1], "rejected": []}, "- Die Nummer 2 fehlt"),
        ({"confirmed": [1], "rejected": [1, 2]}, "steht in confirmed und in"),
        ({"rejected": [1, 2, 2], "confirmed": []}, "Nummer 2 steht mehrfach"),
    ]:
        status = _answer(fall, None, **felder)

        assert (status["status"], status["state"]) == (
            "awaiting_input", "freigabe",
        ), felder
        assert status["usage"]["calls"] == aufrufe
        assert meldung in _message(fall), felder
        assert not fall.confirmed_file.parent.exists()
        assert "## Unbelegte Aussagen" in _message(fall)

    assert _answer(fall, [1, 2], rejected=[])["status"] == "finished"
    uebergaben = [*fall.uebergaben(), *fall.uebergaben(SCHREIBER_TEXT)]
    assert not any("Streiche die Aussage" in t for t in uebergaben)


def _kontext(tmp_path, confirmed, rejected):
    return _Kontext({
        "unsupported": AUSSAGEN, "confirmed": confirmed, "rejected": rejected,
        "confirmed_file": str(tmp_path / "confirmed" / "0001.yaml"),
        "confirmed_claims": [], "bogen": "anschreiben", "runde": 0,
        "korrekturrunden": 1, "sent_to_correction": [],
        "vorschlag": {"aussagen": []}, "fassung": {},
        "claim_sources": claim_sources(AUSSAGEN, {"aussagen": []}, {}, {}),
        "struck_claims": [],
    }, workdir=tmp_path)


@pytest.mark.parametrize(
    ("confirmed", "rejected"),
    [
        (None, None), ([], None), (None, [1, 2]), ([1], None), ([], []),
        ([1], []), ([], [2]), ([1, 2], [2]), ([1], [1, 2]), ([1], [2, 2]),
        ([1], [3]), ([1], ["2"]),
    ],
)
def test_release_without_an_answer_for_each_number_strikes_nothing(
    tmp_path, confirmed, rejected,
):
    ergebnis = release(_kontext(tmp_path, confirmed, rejected))

    assert ergebnis["event"] == "unclear"
    assert ergebnis["auswahl_befunde"] == ergebnis["brief_befunde"] == []
    assert ergebnis["sent_to_correction"] == []
    assert ergebnis["unsupported"] == AUSSAGEN
    assert (ergebnis["confirmed"], ergebnis["rejected"]) == (None, None)
    assert not (tmp_path / "confirmed").exists()
    assert not (tmp_path / "ausgabe").exists()


def test_release_strikes_exactly_the_rejected_claim(tmp_path):
    (tmp_path / "ausgabe").mkdir()
    (tmp_path / "ausgabe" / "anschreiben.md").write_text("Text.", "utf-8")

    ergebnis = release(_kontext(tmp_path, [2], [1]))

    assert ergebnis["event"] == "ueberarbeiten"
    [befund] = ergebnis["brief_befunde"]
    assert befund.startswith(f"Streiche die Aussage „{UNBELEGT}“")
    assert befund.endswith(" Quelle: Zitat nicht gefunden.")
    assert ergebnis["confirmed_claims"] == [AUSSAGEN[1]["quote"]]
    assert ergebnis["unsupported"] == []


@pytest.mark.parametrize("rejected", [[1], []])
def test_change_with_rejected_is_unclear(tmp_path, rejected):
    ergebnis = confirm_named(_kontext(tmp_path, [2], rejected))

    assert ergebnis["event"] == "unclear"
    assert "rejected gilt nur bei freigeben" in ergebnis[
        "confirmation_findings"
    ][0]
    assert ergebnis["unsupported"] == AUSSAGEN
    assert not (tmp_path / "confirmed").exists()


def test_sources_name_each_place_in_order():
    vorschlag = {"aussagen": [
        {"text": f"Erst: {AUSSAGE}", "beleg": BELEG, "wert": 3},
        {"text": "Anders.", "beleg": "x", "wert": "y"},
    ]}
    fassung = {"punkte": [{"text": AUSSAGE}]}
    brief = {"Anschreiben": f"Text {AUSSAGE}", "E-Mail": f"Mail\n{AUSSAGE}"}

    [quelle] = claim_sources(
        [_unsupported("brief", AUSSAGE)], vorschlag, fassung, brief,
    )

    assert source_text(quelle["orte"]) == (
        f"Quelle: Belege, Fundstelle {BELEG}, belegter Wert „3“; "
        "Anschreiben; E-Mail; Lebenslauf."
    )


def test_template_names_place_reference_and_value():
    vorlage = " ".join((VORLAGEN / "freigabe.txt").read_text("utf-8").split())

    assert "Ort (Belege, Anschreiben, E-Mail, Lebenslauf)" in vorlage
    assert "Fundstelle und belegter Wert" in vorlage
    assert '"confirmed": [1, 3], "rejected": [2]' in vorlage
