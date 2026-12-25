"""Stolperstellen: Die Antwort auf stumbles geht als Einwand in die Korrektur."""

from types import SimpleNamespace

import pytest
from ablauf_beispiele import ERSTER_BRIEF, _befund, _ersetzung, _wege
from ablauf_hilfen import (
    KORREKTUR_TEXT,
    OHNE_BEFUND,
    PRUEFER_TEXT,
    _antwort,
    _brief,
)
from blind_hilfen import _blind_read, _einwand, freigabe_meldung
from eingabe_hilfen import _ablauf_schreiben
from vorab_hilfen import _vorab_antwort

from bewerbung_ops import anwenden
from bewerbung_ops.confirmed_changes import net_changes
from bewerbung_ops.findings_blocks import (
    CONFIRMED_CHANGES_HEADING,
    confirmed_changes,
)

ZITAT = "Ich mag Python."
ERSATZ = "Ich arbeite mit Python."
ZWEITES = "Ich prüfe gern."
IM_LEBENSLAUF = "Webdienste in Python entwickelt"
STOLPERN = "Zwei Sätze verstehe ich nicht."
EINWAND = _einwand("Zur KI steht nichts da.", ZITAT)
GRUND = "Ich nenne Grund 1."
VERMERK = " (bestätigter Satz: nur umformulieren, Aussage behalten)"


def _leser(*zitate, einwaende=()):
    return _blind_read(
        zitate={"stumbles": zitate}, stumbles=STOLPERN, einwaende=einwaende,
    )


def _korrekturen(fall):
    return fall.uebergaben(KORREKTUR_TEXT)


@pytest.mark.parametrize("einwaende", [[], [EINWAND]], ids=["allein", "mit"])
def test_stumbles_quoting_the_letter_goes_to_the_writer(fall, einwaende):
    status = fall.starte(
        _antwort(),
        schreiber=(
            _brief(ERSTER_BRIEF),
            _ersetzung((ZITAT, ERSATZ), (ZWEITES, "Ich teste Software.")),
        ),
        pruefer=(OHNE_BEFUND,) * 2,
        blind_reader=(
            _leser(ZITAT, IM_LEBENSLAUF, ZWEITES, einwaende=einwaende),
            _blind_read(),
        ),
    )

    assert status["state"] == "freigabe"
    wege = _wege(fall)
    assert wege.count(("blind_result", "ueberarbeiten", "ueberarbeitung")) == 1
    (korrektur,) = _korrekturen(fall)
    befund = (
        f"Einwand {len(einwaende) + 1} (Stolperstellen) eines HR-Lesers: "
        f"{STOLPERN} Zitat: „{ZITAT}“ Zitat: „{ZWEITES}“"
    )
    assert f"- {befund}\n" in korrektur
    assert ("- Einwand 1 eines HR-Lesers: Zur KI" in korrektur) == bool(einwaende)
    oben, _, offen = freigabe_meldung(fall).partition("## Offene Funde")
    assert STOLPERN not in offen
    # Als Befund steht sie nur bei den Änderungen, die sie auslöste.
    assert f"Befund:\n    {befund}\n" in oben
    restliste = (fall.ausgabe / "restliste.yaml").read_text("utf-8")
    assert restliste.count("(Stolperstellen)") == 1


@pytest.mark.parametrize(("zitate", "runden"), [
    ([IM_LEBENSLAUF], 1), ([], 1), (["Steht nirgends."], 1), ([ZITAT], 0),
], ids=["lebenslauf", "ohne", "nirgends", "keine-runde"])
def test_without_letter_quote_or_round_it_stays_an_open_finding(
    fall, zitate, runden,
):
    _ablauf_schreiben(fall.ordner, reader_rounds=runden)

    status = fall.starte(
        _antwort(), schreiber=(_brief(ERSTER_BRIEF),),
        blind_reader=(_leser(*zitate),),
    )

    assert status["state"] == "freigabe"
    assert not _korrekturen(fall)
    offen = freigabe_meldung(fall).partition("## Offene Funde")[2]
    assert f"    {STOLPERN}\n" in offen
    for zitat in zitate:
        assert f"    Zitat: {zitat}\n" in offen


def test_kept_stumbles_stay_open_with_the_reason(fall):
    kept = [{"number": 1, "reason": "Der Fachbegriff steht in der Anzeige."}]

    fall.starte(
        _antwort(), schreiber=(_brief(ERSTER_BRIEF), _ersetzung(kept=kept)),
        pruefer=(OHNE_BEFUND,) * 2,
        blind_reader=(_leser(ZITAT, ZWEITES), _blind_read()),
    )

    meldung = freigabe_meldung(fall)
    assert f"    {STOLPERN} Grund: {kept[0]['reason']}\n" in meldung
    assert f"    Zitat: {ZITAT}\n    Zitat: {ZWEITES}\n" in meldung


def _bestaetigter_lauf(fall, ersetzung, pruefer=(OHNE_BEFUND,) * 2, korrektor=()):
    """``GRUND`` ist bestätigt; der Leser stockt an ihm und an ``ZITAT``."""
    brief = {**ERSTER_BRIEF, "bezug": f"{GRUND} {ZITAT}"}
    status = fall.starte(
        _antwort(), schreiber=(_brief(brief), _ersetzung(ersetzung)),
        pruefer=pruefer, korrektor=korrektor,
        vorab=[_vorab_antwort(fall.ordner)],
        blind_reader=(_leser(ZITAT, GRUND), _blind_read()),
    )
    assert status["state"] == "pre_question"
    status = fall.beantworte_vorab({"number": 1, "suggestion": 1})
    assert status["state"] == "freigabe"
    return freigabe_meldung(fall)


def test_a_confirmed_sentence_is_not_deleted_for_stumbles(fall):
    meldung = _bestaetigter_lauf(fall, (f"{GRUND} ", ""))

    (korrektur,) = _korrekturen(fall)
    assert f"Zitat: „{GRUND}“{VERMERK}\n" in korrektur
    assert GRUND in (fall.ausgabe / "anschreiben.md").read_text("utf-8")
    assert "Ersetzung 1 ist nicht angewandt" in meldung
    assert "Änderung 1" not in meldung
    # Nichts ist geändert: Kein Prüfer sieht den Abschnitt.
    assert not any(
        CONFIRMED_CHANGES_HEADING in t for t in fall.uebergaben(PRUEFER_TEXT)
    )


def test_the_reviewer_compares_both_wordings_and_its_finding_is_corrected(fall):
    kurz, wieder = "Ich nenne etwas.", "Ich nenne den ersten Grund."
    befund = f"In „{kurz}“ fehlt der Grund."

    meldung = _bestaetigter_lauf(
        fall, (GRUND, kurz),
        pruefer=(OHNE_BEFUND, _befund("brief", befund), OHNE_BEFUND),
        korrektor=(_ersetzung((kurz, wieder)),),
    )

    # Freigabe und Prüfer nennen den ersten alten und den letzten neuen.
    assert f"Alt:\n    {GRUND}\nNeu:\n    {wieder}\n" in meldung
    assert f"Befund:\n    {befund}\n" in meldung
    assert f"Alt:\n    {kurz}\n" not in meldung
    erste, zweite, dritte = fall.uebergaben(PRUEFER_TEXT)
    assert CONFIRMED_CHANGES_HEADING not in erste
    for uebergabe, neu in ((zweite, kurz), (dritte, wieder)):
        abschnitt = uebergabe.partition(CONFIRMED_CHANGES_HEADING)[2]
        assert "Fehlt eine Aussage, ist das ein Befund mit ziel brief" in abschnitt
        assert f"Änderung 1:\nAlt:\n    {GRUND}\nNeu:\n    {neu}\n" in abschnitt
        assert "Änderung 2:" not in abschnitt
    assert f"- {befund}\n" in _korrekturen(fall)[1]
    assert wieder in (fall.ausgabe / "anschreiben.md").read_text("utf-8")


def test_every_quote_of_the_finding_counts_for_the_protection():
    saetze = ["Ich kam gern.", "Ich blieb lange."]
    befund = "Einwand 1 (Stolperstellen) eines HR-Lesers: Unklar."

    ergebnis = anwenden(SimpleNamespace(inputs={
        "plaetze": {"a": " ".join(saetze)}, "email": None, "email_neu": None,
        "ersetzungen": [
            {"alt": saetze[0], "neu": "Ich kam freiwillig."},
            {"alt": saetze[1], "neu": "Ich blieb acht Jahre."},
        ],
        "kept": [], "runde": 1, "korrekturrunden": 1,
        "brief_befunde": [befund], "reader_findings": [befund],
        "kept_objections": [], "protected_findings": [],
        "blind_objections": [
            {"text": "Unklar.", "quotes": saetze, "kind": "stumbles"},
        ],
        "pre_answers": [{
            "kind": "motivation", "question": "Warum?", "confirmed": True,
            "answer": " ".join(saetze),
        }],
        "checker_findings": [], "letter_changes": [],
        "hinweise": [], "earlier_hints": [],
        "after_letter_hint": False,
    }))

    assert ergebnis["protected_findings"] == []
    assert ergebnis["plaetze"]["a"] == "Ich kam freiwillig. Ich blieb acht Jahre."


def _aenderung(old, new, confirmed=True):
    return {
        "old": old, "new": new, "confirmed": confirmed, "findings": ["x"],
        "sentences": [{"old": old, "new": new}] if confirmed else [],
    }


@pytest.mark.parametrize(("aenderungen", "brief", "erwartet"), [
    ([("A eins.", "B eins."), ("C zwei.", "D zwei.")], "B eins. D zwei.",
     [("A eins.", "B eins."), ("C zwei.", "D zwei.")]),
    ([("A eins.", "B eins."), ("B eins.", "C eins.")], "C eins.",
     [("A eins.", "C eins.")]),
    ([("A eins.", "B eins. B zwei."), ("B zwei.", "C zwei.")],
     "B eins. C zwei.", [("A eins.", "B eins. C zwei.")]),
    ([("A eins.", "B eins."), ("B eins. A zwei.", "C eins. C zwei.")],
     "C eins. C zwei.", [("A eins. A zwei.", "C eins. C zwei.")]),
    ([("A eins.", "B eins. B zwei."), ("B zwei. A drei.", "C zwei. C drei.")],
     "B eins. C zwei. C drei.",
     [("A eins. A drei.", "B eins. C zwei. C drei.")]),
    ([("A zwei.", "B zwei. B drei."), ("A eins. B zwei.", "C eins. C zwei.")],
     "C eins. C zwei. B drei.",
     [("A eins. A zwei.", "C eins. C zwei. B drei.")]),
    ([("A eins.", "B eins."), ("A zwei.", "B zwei."),
      ("B eins. B zwei.", "C eins. C zwei.")],
     "C eins. C zwei.", [("A eins. A zwei.", "C eins. C zwei.")]),
    ([("A eins.", "B eins. B zwei.")], "B eins. Neu. B zwei.",
     [("A eins.", "B eins. B zwei.")]),
    ([("A eins.", "B eins.")], "Neuer Entwurf.", []),
    ([("A eins.", "B eins. B zwei.")], "B eins.", []),
    ([("A eins.", "B eins."), ("B eins.", "A eins.")], "A eins.", []),
], ids=[
    "getrennt", "kette", "teil", "umfassend", "ueber-das-ende",
    "ueber-den-anfang", "zwei-zu-einer", "satz-dazwischen", "neuer-entwurf",
    "nur-ein-satz", "zurueck",
])
def test_changes_of_one_sentence_count_as_one(aenderungen, brief, erwartet):
    ergebnis = net_changes(
        [_aenderung(*a) for a in aenderungen], {"a": f"Vorher.\n{brief}"},
    )

    assert [(c["old"], c["new"]) for c in ergebnis] == erwartet


BEGRUENDET = "Ich komme, weil ihr Prüfstände baut."
BEFUND = "„{}“ ist unklar."


def _runde(stand, alt, neu, befund):
    """Der Stand nach einer Korrektur des Prüfers mit einer Ersetzung."""
    return {**stand, **anwenden(SimpleNamespace(inputs={
        "email": None, "email_neu": None, "kept": [], "runde": 1,
        "korrekturrunden": 1, "reader_findings": [], "kept_objections": [],
        "protected_findings": [], "blind_objections": [],
        "checker_findings": [], "letter_changes": [],
        "hinweise": [], "earlier_hints": [],
        "after_letter_hint": False, **stand, "brief_befunde": [befund],
        "ersetzungen": [{"alt": alt, "neu": neu}],
    }))}


@pytest.mark.parametrize(("kurz", "neuer_nachbar", "erwartet"), [
    ("Ich komme.", "Python nutze ich täglich.", "Ich komme."),
    ("Ich komme. Ich bleibe.", "Python hilft.",
     "Ich komme. Ich bleibe. Python hilft."),
], ids=["gleich-viele", "mehr-saetze"])
@pytest.mark.parametrize("nach_hinweis", [False, True])
def test_a_later_change_of_the_neighbour_keeps_the_confirmed_change(
    kurz, neuer_nachbar, erwartet, nach_hinweis,
):
    """Der Grund fehlt weiter, auch wenn sich nur der Nachbarsatz ändert."""
    stand = {
        "plaetze": {"a": f"{BEGRUENDET} {ZITAT}"},
        "after_letter_hint": nach_hinweis,
        "pre_answers": [{
            "kind": "motivation", "question": "Warum?", "confirmed": True,
            "answer": BEGRUENDET,
        }],
    }

    erste = _runde(
        stand, f"{BEGRUENDET} {ZITAT}", f"{kurz} {ERSATZ}",
        BEFUND.format(BEGRUENDET),
    )
    zweite = _runde(erste, ERSATZ, neuer_nachbar, BEFUND.format(ERSATZ))

    assert zweite["plaetze"] == {"a": f"{kurz} {neuer_nachbar}"}
    assert net_changes(zweite["letter_changes"], zweite["plaetze"]) == [
        {"old": BEGRUENDET, "new": erwartet},
    ]


@pytest.mark.parametrize("daten", [
    {}, {"letter_changes": []},
    {"letter_changes": [_aenderung("A.", "B.", confirmed=False)]},
    {"letter_changes": [_aenderung("A.", "B.")], "bogen": None},
], ids=["ohne", "leer", "nicht-bestaetigt", "ohne-anschreiben"])
def test_without_a_changed_confirmed_sentence_the_section_is_missing(daten):
    turn = SimpleNamespace(
        data={"bogen": "anschreiben", "plaetze": {"a": "B."}, **daten}
    )

    assert confirmed_changes(turn) == []


def test_correction_text_keeps_every_statement_and_explains_stumbles():
    text = " ".join(KORREKTUR_TEXT.split())

    assert (
        "Formuliere jede zitierte Stelle so um, dass ein Laie sie versteht, "
        "statt sie nur zu streichen. Was ein anderer Einwand schon nennt, "
        "behebst du einmal."
    ) in text
    assert "nur, wenn keine Tatsache und kein Grund wegfällt" in text
    assert (
        "geht vor „streiche ihn oder ersetze ihn durch einen kürzeren Satz“"
    ) in text
