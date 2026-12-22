"""Streichung an der Freigabe: belegter Wert statt neuer Auswahl."""

import pytest
import yaml
from ablauf_beispiele import ERSTER_BRIEF, UNBELEGT, _ersetzung, _Kontext, _wege
from ablauf_hilfen import (
    KORREKTUR_TEXT,
    OHNE_BEFUND,
    PRUEFER_TEXT,
    _antwort,
    _brief,
    _ohne_bogen,
    _pruefung,
    _unsupported,
)
from test_confirmation import _answer, _strike

from bewerbung_ops import release
from bewerbung_ops.claim_sources import ANSCHREIBEN, claim_sources

AUSSAGE = "Bei Nordlicht Softwareentwicklung im Team geleitet."
WERT = "Softwareentwicklung"
BELEG = "lebenslauf:titel"
BEHALTEN = "Behalte, was dieser Wert belegt"
MIT_AUSSAGE = {**ERSTER_BRIEF, "erfahrung": f"{AUSSAGE} Ich prüfe gern."}


def _vorschlag(fall):
    return yaml.safe_load((fall.ausgabe / "vorschlag.yaml").read_text("utf-8"))


def test_quote_in_statement_and_letter_goes_to_corrector(fall):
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
        korrektor=(_ersetzung(
            (UNBELEGT, "Ich half Teams."), (AUSSAGE, f"{WERT} im Team."),
        ),),
    )
    aufrufe = status["usage"]["calls"]

    status = _answer(fall, [], rejected=[1, 2])

    assert (status["status"], status["state"]) == ("awaiting_input", "freigabe")
    # Korrektor, Prüfer, Brief-Leser und Leser ohne Vorwissen.
    assert status["usage"]["calls"] == aufrufe + 4
    assert ("release", "nachbessern", "nachbesserung") in _wege(fall)
    assert len(fall.uebergaben()) == 1
    assert [a["text"] for a in _vorschlag(fall)["aussagen"]] == [WERT]
    [korrektur] = fall.uebergaben(KORREKTUR_TEXT)
    assert f"„{AUSSAGE}“" in korrektur
    assert BEHALTEN in korrektur
    assert _strike(UNBELEGT) in korrektur
    assert f"text: {WERT}" in korrektur
    assert f"text: {WERT}" in fall.uebergaben(PRUEFER_TEXT)[1]
    # Im Ergebnis steht sie nicht mehr; nur der Abschnitt der gestrichenen
    # Aussagen nennt sie mit Quelle.
    assert AUSSAGE not in fall.uebergaben(PRUEFER_TEXT)[1].split("\n## Belege")[1]
    assert not fall.confirmed_file.exists()
    assert _answer(fall, None)["status"] == "finished"


def test_quote_only_in_statement_rechecks_without_corrector(fall):
    status = fall.starte(
        _antwort(AUSSAGE, wert=WERT, beleg=BELEG),
        schreiber=(_brief(ERSTER_BRIEF),),
        pruefer=(
            _pruefung(unsupported=[_unsupported("auswahl", AUSSAGE)]),
            OHNE_BEFUND,
        ),
    )
    aufrufe = status["usage"]["calls"]

    status = _answer(fall, [], rejected=[1])

    assert (status["status"], status["state"]) == ("awaiting_input", "freigabe")
    # Prüfer, Brief-Leser und Leser ohne Vorwissen.
    assert status["usage"]["calls"] == aufrufe + 3
    assert ("release", "recheck", "pruefung") in _wege(fall)
    assert ("letter_check", "done", "letter_check_result") in _wege(fall)[-8:]
    assert fall.uebergaben(KORREKTUR_TEXT) == []
    assert len(fall.uebergaben()) == 1
    assert [a["text"] for a in _vorschlag(fall)["aussagen"]] == [WERT]
    assert f"text: {WERT}" in fall.uebergaben(PRUEFER_TEXT)[1]
    assert _answer(fall, None)["status"] == "finished"


def test_without_letter_quote_in_statement_rechecks_only_reviewer(fall):
    antwort = _ohne_bogen()
    antwort["vorschlag"]["aussagen"] = [
        {"text": AUSSAGE, "beleg": BELEG, "wert": WERT, "anforderung": "Python"}
    ]
    status = fall.starte(
        antwort, schreiber=(),
        pruefer=(
            _pruefung(unsupported=[_unsupported("auswahl", AUSSAGE)]),
            OHNE_BEFUND,
        ),
    )
    aufrufe = status["usage"]["calls"]

    status = _answer(fall, [], rejected=[1])

    assert (status["status"], status["state"]) == ("awaiting_input", "freigabe")
    assert status["usage"]["calls"] == aufrufe + 1
    assert ("release", "recheck", "pruefung") in _wege(fall)
    assert len(fall.uebergaben()) == 1
    assert [a["text"] for a in _vorschlag(fall)["aussagen"]] == [WERT]
    assert _answer(fall, None)["status"] == "finished"


def _aussage(text, wert="Belegt"):
    return {"text": text, "beleg": BELEG, "wert": wert, "anforderung": "Python"}


def _release(tmp_path, aussagen, claims, fassung=None, bogen="anschreiben",
             brief=AUSSAGE):
    ausgabe = tmp_path / "ausgabe"
    ausgabe.mkdir(exist_ok=True)
    (ausgabe / "anschreiben.md").write_text(f"Text. {brief}", "utf-8")
    vorschlag = {"aussagen": aussagen}
    sources = claim_sources(
        claims, vorschlag, fassung or {}, {ANSCHREIBEN: f"Text. {brief}"},
    )
    return release(_Kontext({
        "unsupported": claims, "confirmed": [],
        "rejected": list(range(1, len(claims) + 1)), "claim_sources": sources,
        "confirmed_file": str(tmp_path / "confirmed" / "0001.yaml"),
        "confirmed_claims": [], "bogen": bogen, "runde": 0,
        "korrekturrunden": 1, "sent_to_correction": [],
        "vorschlag": vorschlag, "fassung": fassung or {},
    }, workdir=tmp_path))


def _ohne_quelle(befunde):
    """Die Befunde ohne die angehängte Quelle."""
    return [befund.split(" Quelle: ")[0] for befund in befunde]


def _proposal_written(tmp_path):
    return (tmp_path / "ausgabe" / "vorschlag.yaml").exists()


def test_numeric_value_becomes_text_and_finding_keeps_evidence(tmp_path):
    aussagen = [_aussage("Andere."), _aussage(AUSSAGE, 5)]

    ergebnis = _release(
        tmp_path, aussagen, [_unsupported("auswahl", "im Team geleitet")],
    )

    # Der Korrektor, auch solange der Schreiber korrigieren dürfte.
    assert (ergebnis["event"], ergebnis["runde"]) == ("nachbessern", 1)
    assert ergebnis["auswahl_befunde"] == []
    neu = ergebnis["vorschlag"]["aussagen"]
    assert [a["text"] for a in neu] == ["Andere.", "5"]
    assert aussagen[1]["text"] == AUSSAGE
    [befund] = ergebnis["brief_befunde"]
    assert "„im Team geleitet“" in befund and BEHALTEN in befund
    assert ergebnis["sent_to_correction"]
    datei = yaml.safe_load((tmp_path / "ausgabe/vorschlag.yaml").read_text("utf-8"))
    assert datei == ergebnis["vorschlag"]


def test_quote_in_email_counts_as_letter(tmp_path):
    (tmp_path / "ausgabe").mkdir()
    (tmp_path / "ausgabe" / "email.md").write_text(f"Hallo. {AUSSAGE}", "utf-8")

    ergebnis = _release(
        tmp_path, [_aussage(AUSSAGE)], [_unsupported("auswahl", AUSSAGE)],
        brief="Nichts davon.",
    )

    assert ergebnis["event"] == "nachbessern"


def test_quote_not_in_letter_rechecks_without_round(tmp_path):
    ergebnis = _release(
        tmp_path, [_aussage(AUSSAGE)], [_unsupported("auswahl", AUSSAGE)],
        brief="Ganz anders.",
    )

    assert (ergebnis["event"], ergebnis["runde"]) == ("recheck", 0)
    assert ergebnis["brief_befunde"] == []
    assert ergebnis["sent_to_correction"] == []
    assert [a["text"] for a in ergebnis["vorschlag"]["aussagen"]] == ["Belegt"]
    assert _proposal_written(tmp_path)


TODAY = [
    pytest.param([_aussage("Andere.")], {}, id="keine-aussage"),
    pytest.param(
        [_aussage(AUSSAGE), _aussage(f"Auch: {AUSSAGE}")], {},
        id="mehrere-aussagen",
    ),
    pytest.param(
        [_aussage(AUSSAGE)], {"punkte": [{"text": AUSSAGE}]}, id="lebenslauf",
    ),
    pytest.param([_aussage(AUSSAGE, None)], {}, id="wert-null"),
    pytest.param([_aussage(AUSSAGE, " ")], {}, id="wert-leer"),
    pytest.param([_aussage(AUSSAGE, True)], {}, id="wert-bool"),
]


@pytest.mark.parametrize(("aussagen", "fassung"), TODAY)
def test_unmatched_quote_takes_todays_way_to_selection(
    tmp_path, aussagen, fassung,
):
    ergebnis = _release(
        tmp_path, aussagen, [_unsupported("auswahl", AUSSAGE)], fassung,
    )

    assert ergebnis["event"] == "zur_auswahl"
    assert _ohne_quelle(ergebnis["auswahl_befunde"]) == [_strike(AUSSAGE)[2:]]
    assert ergebnis["vorschlag"]["aussagen"] == aussagen
    assert not _proposal_written(tmp_path)


def test_one_unmatched_selection_claim_sends_all_to_selection(tmp_path):
    claims = [_unsupported("auswahl", AUSSAGE), _unsupported("auswahl", "X.")]

    ergebnis = _release(tmp_path, [_aussage(AUSSAGE)], claims)

    assert ergebnis["event"] == "zur_auswahl"
    assert _ohne_quelle(ergebnis["auswahl_befunde"]) == [
        _strike(AUSSAGE)[2:], _strike("X.")[2:],
    ]
    assert ergebnis["vorschlag"]["aussagen"] == [_aussage(AUSSAGE)]


def test_without_letter_unmatched_quote_goes_to_selection(tmp_path):
    claims = [_unsupported("auswahl", AUSSAGE)]

    ergebnis = _release(tmp_path, [_aussage("Andere.")], claims, bogen=None)

    assert ergebnis["event"] == "zur_auswahl"
    assert not _proposal_written(tmp_path)


def test_letter_claim_outside_statements_keeps_todays_way(tmp_path):
    claims = [_unsupported("brief", UNBELEGT)]

    ergebnis = _release(tmp_path, [_aussage(AUSSAGE)], claims)

    assert (ergebnis["event"], ergebnis["runde"]) == ("ueberarbeiten", 1)
    assert _ohne_quelle(ergebnis["brief_befunde"]) == [_strike(UNBELEGT)[2:]]
    assert not _proposal_written(tmp_path)
