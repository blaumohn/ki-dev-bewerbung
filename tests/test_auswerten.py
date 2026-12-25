"""Auswertung und Korrekturrunden: Zählung und Anwenden."""

import pytest
from ablauf_beispiele import ERSTER_BRIEF, UNBELEGT, _Kontext
from ablauf_hilfen import OHNE_EMAIL, WURZEL


@pytest.mark.parametrize(
    ("runde", "korrekturrunden", "ereignis"),
    [(0, 1, "ueberarbeiten"), (1, 1, "nachbessern"),
     (0, 0, "nachbessern"), (1, 2, "ueberarbeiten")],
)
def test_auswertung_zaehlt_runden_bis_zum_korrektor(
    runde, korrekturrunden, ereignis,
):
    from bewerbung_ops import auswerten

    ergebnis = auswerten(_Kontext({
        "befunde": [{"ziel": "brief", "befund": "B."}], "unsupported": [],
        "bogen": "anschreiben", "runde": runde,
        "korrekturrunden": korrekturrunden, "sent_to_correction": [],
    }))

    assert (ergebnis["event"], ergebnis["runde"]) == (ereignis, runde + 1)


@pytest.mark.parametrize(
    ("befunde", "ereignis"),
    [([], "ok"), ([{"ziel": "auswahl", "befund": "A."}], "zur_auswahl")],
)
def test_auswertung_ohne_befund_zum_brief_zaehlt_nicht(befunde, ereignis):
    from bewerbung_ops import auswerten

    ergebnis = auswerten(_Kontext({
        "befunde": befunde, "unsupported": [], "bogen": "anschreiben",
        "runde": 1, "korrekturrunden": 1, "sent_to_correction": [],
    }))

    assert (ergebnis["event"], ergebnis["runde"]) == (ereignis, 1)


def test_anwenden_ersetzt_nur_alt_und_laesst_den_rest_wortgleich():
    from bewerbung_ops import anwenden

    ergebnis = anwenden(_Kontext({
        "plaetze": ERSTER_BRIEF, "runde": 1, "korrekturrunden": 1,
        "email": OHNE_EMAIL, "email_neu": None, "kept": [],
        "brief_befunde": [], "reader_findings": [], "kept_objections": [],
        "pre_answers": [], "protected_findings": [],
        "checker_findings": [], "letter_changes": [],
        "hinweise": [], "earlier_hints": [],
        "after_letter_hint": False,
        "ersetzungen": [
            {"alt": UNBELEGT, "neu": "Ich half Teams."},
            {"alt": "gern.", "neu": "genau."},
        ],
    }))

    assert [
        (c["old"], c["new"]) for c in ergebnis.pop("letter_changes")
    ] == [
        (UNBELEGT, "Ich half Teams."), ("Ich prüfe gern.", "Ich prüfe genau."),
    ]
    assert ergebnis == {
        "event": "done", "ersetzung_befunde": [], "email": OHNE_EMAIL,
        "reader_findings": [], "kept_objections": [],
        "protected_findings": [], "checker_findings": [],
        "pre_answers": [], "earlier_hints": [],
        "plaetze": {
            **ERSTER_BRIEF,
            "bezug": "Ich half Teams. Ich mag Python.",
            "erfahrung": "Ich baute Dienste. Ich prüfe genau.",
        },
    }


@pytest.mark.parametrize(
    ("runde", "ereignis"), [(1, "ueberarbeiten"), (2, "nachbessern")],
)
def test_anwenden_mit_fehler_laesst_plaetze_und_runde(runde, ereignis):
    from bewerbung_ops import anwenden

    ergebnis = anwenden(_Kontext({
        "plaetze": ERSTER_BRIEF, "runde": runde, "korrekturrunden": 1,
        "email": OHNE_EMAIL, "email_neu": None, "kept": [],
        "brief_befunde": [], "reader_findings": [], "kept_objections": [],
        "pre_answers": [], "protected_findings": [],
        "checker_findings": [], "letter_changes": [],
        "hinweise": [], "earlier_hints": [],
        "after_letter_hint": False,
        "ersetzungen": [
            {"alt": UNBELEGT, "neu": "Gut."},
            {"alt": "Entwicklerin.", "neu": ""},
        ],
    }))

    assert ergebnis["event"] == ereignis
    assert ergebnis["plaetze"] == ERSTER_BRIEF
    assert "runde" not in ergebnis
    assert ergebnis["ersetzung_befunde"] == [
        "Nach den Ersetzungen wäre Platz stelle leer.",
    ]


def test_readme_beschreibt_sieben_rollen_und_kosten():
    readme = " ".join((WURZEL / "docs" / "rollen.md").read_text("utf-8").split())
    rollen = readme.partition("## Rollen und Kosten")[2].partition(" ## ")[0]

    for teil in ("`auswaehler`", "`schreiber`", "`pruefer`", "`korrektor`",
                 "`letter_checker`", "`blind_reader`", "`uebersetzer`",
                 "`--max-zeichen`", "`korrekturrunden`", "`max_agent_calls`",
                 "Ein Ersetzungsfehler zählt keine Runde"):
        assert teil in rollen, teil
