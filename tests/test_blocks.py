"""Kontextblöcke in ``bewerbung_ops/blocks.py`` und ihre Anbindung."""

import ast
import subprocess
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest

import bewerbung_ops
from bewerbung_ops import blocks

WURZEL = Path(__file__).resolve().parent.parent
ABLAUF = WURZEL / "bewerbung.toml"
PAKET = WURZEL / "bewerbung_ops"


def test_ablauf_laedt_mit_dem_echten_lader_und_plug_liefert_alle_bloecke():
    from ki_dev.flow.model import load_flow_file
    from ki_dev.handoff.turn import bind_flow, flow_plug

    flow = load_flow_file(ABLAUF)

    bind_flow(flow)
    plug = flow_plug(flow)

    assert flow.vocabulary.context
    assert set(flow.vocabulary.context) <= set(plug.blocks)
    # Der Lader lädt das Paket unter eigenem Namen: gleiche Namen, keine Identität.
    assert set(plug.blocks) == set(blocks.BLOCKS)


def test_bloecke_stehen_in_blocks_und_nicht_im_paket():
    namen = {
        knoten.name
        for knoten in ast.parse((PAKET / "__init__.py").read_text("utf-8")).body
        if isinstance(knoten, ast.FunctionDef)
    }

    assert "_stelle" not in namen
    assert "_freigabe_markdown" not in namen
    assert "_stelle" in vars(blocks)
    assert bewerbung_ops.BLOCKS is blocks.BLOCKS
    assert bewerbung_ops.PLUG is blocks.PLUG


def test_unbekanntes_attribut_bleibt_ein_attributfehler():
    with pytest.raises(AttributeError, match="kein_attribut"):
        bewerbung_ops.kein_attribut  # noqa: B018
    with pytest.raises(AttributeError, match="kein_attribut"):
        blocks.kein_attribut  # noqa: B018
    assert not hasattr(bewerbung_ops, "kein_attribut")


OHNE_KI_DEV = f"""
import sys
sys.path.insert(0, {str(WURZEL)!r})
import bewerbung_ops
import bewerbung_ops.blocks as blocks
from types import SimpleNamespace

ergebnis = bewerbung_ops.auswerten(SimpleNamespace(inputs={{
    "befunde": [], "unsupported": [], "bogen": "anschreiben", "runde": 0,
    "korrekturrunden": 1, "sent_to_correction": [],
}}))
assert ergebnis["event"] == "ok", ergebnis
turn = SimpleNamespace(data={{"stelle": "Text"}}, state="x")
assert blocks.BLOCKS["stelle"](turn)[-1] == "Text"
assert "ki_dev" not in sys.modules, "ki_dev vor dem Zugriff auf PLUG"

plug = bewerbung_ops.PLUG
assert "ki_dev.runner.turns" in sys.modules
assert plug.blocks is blocks.BLOCKS
"""


def test_ops_laufen_ohne_ki_dev_und_erst_plug_laedt_es():
    ergebnis = subprocess.run(
        [sys.executable, "-c", OHNE_KI_DEV],
        capture_output=True, text=True, check=False, timeout=60,
    )

    assert ergebnis.returncode == 0, ergebnis.stderr


def _importierte_module(datei):
    """Alle Importe einer Datei samt lokalen, als Paketpfade aufgelöst."""
    ziele = set()
    for knoten in ast.walk(ast.parse(datei.read_text("utf-8"))):
        if isinstance(knoten, ast.Import):
            ziele |= {alias.name for alias in knoten.names}
        elif isinstance(knoten, ast.ImportFrom):
            basis = "bewerbung_ops" if knoten.level else ""
            modul = ".".join(p for p in (basis, knoten.module) if p)
            ziele.add(modul)
            ziele |= {f"{modul}.{alias.name}" for alias in knoten.names}
    return ziele


def test_blocks_importiert_das_paket_nicht_zurueck():
    ziele = _importierte_module(PAKET / "blocks.py")

    assert "bewerbung_ops" not in ziele
    assert "bewerbung_ops.blocks" not in ziele
    assert "bewerbung_ops.__init__" not in ziele


def _turn(**data):
    return SimpleNamespace(data=data, state="pruefung")


def test_unsupported_claims_nummeriert_mit_ort_und_eingerueckt():
    block = blocks.BLOCKS["unsupported_claims"]
    text = "\n".join(block(_turn(unsupported=[
        {"target": "brief", "quote": "Erste\n## Zeile"},
        {"target": "auswahl", "quote": "Zweite."},
    ], claim_sources=[
        {"quote": "Erste\n## Zeile", "orte": [{"ort": "Anschreiben"}]},
        {"quote": "Zweite.", "orte": []},
    ])))

    assert text.startswith("\n## Unbelegte Aussagen\n\n")
    assert "ACHTUNG" in text
    assert text.endswith(
        "\n\n1. Anschreiben oder E-Mail:\n\n    Erste\n    ## Zeile\n\n"
        "    Quelle: Anschreiben.\n\n"
        "2. Belege oder Lebenslauf:\n\n    Zweite.\n\n"
        "    Quelle: Zitat nicht gefunden.\n"
    )
    assert block(_turn(unsupported=[])) == []
    assert block(_turn()) == []


def test_confirmed_claims_nur_mit_bestaetigten_angaben():
    block = blocks.BLOCKS["confirmed_claims"]

    assert block(_turn(confirmed_claims=[], confirmed_details={})) == []
    assert "\n".join(block(_turn(
        confirmed_claims=["A.", "B."], confirmed_details={},
    ))) == (
        "\n## Vom Menschen bestätigte Angaben; sie gelten als belegt\n\n"
        "    A.\n\n    B."
    )


def test_confirmed_claims_zeigen_zusatzfelder_unter_dem_text():
    block = blocks.BLOCKS["confirmed_claims"]
    details = {"B.": {
        "projekt": "Projekt Kiesel", "umfang": "einzelbeispiel",
        "quelle": "notiz-7", "zitat": "Erste Zeile\nzweite Zeile",
    }}

    text = "\n".join(block(_turn(
        confirmed_claims=["A.", "B."], confirmed_details=details,
    )))

    assert text.endswith(
        "Nenne sie nur in diesem Umfang.\n\n    A.\n\n    B.\n"
        "      Projekt: Projekt Kiesel\n"
        "      Umfang: einzelbeispiel (ein einzelnes Beispiel, nicht "
        "verallgemeinern)\n"
        "      Quelle: notiz-7\n"
        "      Zitat: Erste Zeile\n        zweite Zeile"
    )


def test_confirmation_findings_zeigen_die_meldung():
    block = blocks.BLOCKS["confirmation_findings"]

    assert block(_turn()) == []
    assert "- Nummer 3." in block(_turn(confirmation_findings=["Nummer 3."]))


def test_questions_nummeriert_und_woertlich_eingerueckt():
    zeilen = blocks.BLOCKS["questions"](_turn(questions=[
        {"text": "Erste\n## Zeile"}, {"text": "Zweite?"},
    ]))

    assert "\n".join(zeilen) == (
        "\n## Fragen des Schreibers\n\n1.\n\n    Erste\n    ## Zeile\n\n"
        "2.\n\n    Zweite?"
    )


def test_answered_questions_zeigen_antwort_oder_nichts_annehmen():
    block = blocks.BLOCKS["answered_questions"]
    zeilen = block(_turn(questions_asked=2, answered_questions=[
        {"question": "Wo?", "answer": "Bei\nAcme."},
        {"question": "Wann?", "answer": None},
    ]))

    assert "\n".join(zeilen) == (
        "\n## Fragen an den Menschen in diesem Lauf\n\nFrage 1:\n\n"
        "    Wo?\n\nAntwort:\n\n    Bei\n    Acme.\n\nFrage 2:\n\n"
        "    Wann?\n\nnicht beantwortet: nimm nichts an\n\n"
        "Noch freie Fragen in diesem Lauf: 1."
    )
    assert block(_turn(questions_asked=0, answered_questions=[]))[-1] == (
        "Noch freie Fragen in diesem Lauf: 3."
    )


@pytest.mark.parametrize(
    ("name", "kopf"),
    [("answer_findings", "## Meldung zur letzten Antwort"),
     ("question_findings", "## Befund zu deinen Fragen")],
)
def test_befunde_der_fragen_nur_mit_befund(name, kopf):
    block = blocks.BLOCKS[name]

    assert block(_turn()) == []
    assert block(_turn(**{name: []})) == []
    assert block(_turn(**{name: ["Nummer 3."]})) == [
        "", kopf, "", "- Nummer 3.",
    ]


def _ergebnis_daten(**mehr):
    return {
        "vorschlag": {"aussagen": []}, "lebenslauf": {"frei": {}},
        "bogen": "anschreiben", "vorlage": {"anschreiben": "Hallo {{frei.x}}"},
        **mehr,
    }


def test_ergebnis_setzt_die_plaetze_des_briefs_ein():
    zeilen = blocks.BLOCKS["ergebnis"](_turn(**_ergebnis_daten(
        plaetze={"x": "Welt"},
    )))

    assert zeilen[-1] == "Hallo Welt"


def test_ergebnis_ohne_bogen_braucht_keine_plaetze():
    zeilen = blocks.BLOCKS["ergebnis"](_turn(**_ergebnis_daten(bogen=None)))

    assert zeilen[-1] == blocks.KEIN_ANSCHREIBEN


def test_ergebnis_mit_bogen_ohne_plaetze_ist_ein_sichtbarer_fehler():
    with pytest.raises(KeyError, match="plaetze"):
        blocks.BLOCKS["ergebnis"](_turn(**_ergebnis_daten()))
