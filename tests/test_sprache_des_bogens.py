"""Sprache der Bewerbung aus dem Bogen, Meldung ohne Sprachordner."""

import re
from types import SimpleNamespace

import pytest
from ablauf_hilfen import OHNE_EMAIL

from bewerbung_ops import brief_ablegen
from bewerbung_ops.anschreiben import sprache_des_bogens


@pytest.mark.parametrize(
    ("bogen", "sprache"),
    [("de/web", "de"), ("web", None), (None, None)],
    ids=["sprachordner", "ohne-sprachordner", "ohne-bogen"],
)
def test_sprache_des_bogens(bogen, sprache):
    assert sprache_des_bogens(bogen) == sprache


def _ablage(tmp_path, bogentext):
    daten = {
        "vorlage": {"web": bogentext}, "bogen": "web",
        "plaetze": {"bezug": "Ich baute Dienste."}, "email": OHNE_EMAIL,
        "stelle": "in Python weiterentwickeln", "runde": 0,
        "floskeln": {}, "bausteine": {}, "sprachen": {},
        "bewerbung": {"titel": "Erfundene Stelle"},
        "korrekturrunden": 2,
    }
    (tmp_path / "ausgabe").mkdir()
    return brief_ablegen(SimpleNamespace(workdir=tmp_path, inputs=daten))


def test_bogen_ohne_sprachordner_ohne_datum_wird_abgelegt(tmp_path):
    ergebnis = _ablage(tmp_path, "{{frei.bezug}}\n")

    assert ergebnis["event"] == "done"
    assert (tmp_path / "ausgabe" / "anschreiben.md").read_text(
        "utf-8"
    ) == "Ich baute Dienste.\n"


def test_bogen_ohne_sprachordner_mit_datum_nennt_bogen_und_legt_nichts_ab(
    tmp_path,
):
    with pytest.raises(ValueError, match=re.escape(
        "{{bewerbung.datum}}: Bogen web ohne Sprachordner, die Sprache der "
        "Bewerbung fehlt."
    )):
        _ablage(tmp_path, "{{frei.bezug}}\n{{bewerbung.datum}}\n")

    assert list((tmp_path / "ausgabe").iterdir()) == []
