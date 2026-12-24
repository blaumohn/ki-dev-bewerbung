"""E-Mail im Brief."""

import shutil
import tomllib

import pytest
from ablauf_beispiele import (
    ADRESSE,
    AUSGESCHLOSSEN,
    AUSSCHLUSS,
    KENNZAHL,
    MIT_EMAIL,
    STELLENTITEL,
    _aendere,
    _email_md,
    _stelle_ergaenzen,
    _stelle_mit_adresse,
    _wege,
)
from ablauf_hilfen import (
    ABLAUF,
    BEISPIELE,
    OHNE_BEFUND,
    PRUEFER_TEXT,
    SCHREIBER_TEXT,
    _antwort,
    _brief,
    _gefundene_kontaktwerte,
    _ohne_bogen,
)
from eingabe_hilfen import _ablauf_schreiben

FREMDE_ADRESSE = {**MIT_EMAIL, "an": "jobs@anderswo.example"}


ADRESSBEFUND = (
    "E-Mail: Adresse 'jobs@anderswo.example' steht nicht wörtlich in der "
    "Stelle."
)


def test_schreiber_mit_email_haelt_zur_freigabe_mit_email_md(fall):
    _stelle_mit_adresse(fall.ordner)

    status = fall.starte(_antwort(), schreiber=(_brief(email=MIT_EMAIL),))

    assert (status["status"], status["state"]) == (
        "awaiting_input", "freigabe",
    )
    assert _email_md(fall).read_text("utf-8") == (
        f"An: {ADRESSE}\n"
        f"Betreff: Bewerbung als {STELLENTITEL}, Kennzahl {KENNZAHL}\n\n"
        f"{MIT_EMAIL['text']}"
    )
    assert (fall.ausgabe / "anschreiben.md").exists()
    assert _gefundene_kontaktwerte(fall.laufordner, fall.ausgabe) == []


def test_ausgeschlossen_haelt_zur_freigabe_ohne_email_md(fall):
    _stelle_ergaenzen(fall.ordner, AUSSCHLUSS)

    status = fall.starte(
        _antwort(), schreiber=(_brief(email=AUSGESCHLOSSEN),),
    )

    assert (status["status"], status["state"]) == (
        "awaiting_input", "freigabe",
    )
    assert (fall.ausgabe / "anschreiben.md").exists()
    assert not _email_md(fall).exists()


def test_ausgeschlossen_nach_hinweis_entfernt_die_alte_email(gross):
    _stelle_mit_adresse(gross.ordner)
    _stelle_ergaenzen(gross.ordner, AUSSCHLUSS)
    gross.starte(
        _antwort(), _antwort(),
        schreiber=(_brief(email=MIT_EMAIL), _brief(email=AUSGESCHLOSSEN)),
        pruefer=(OHNE_BEFUND,) * 2,
    )
    assert _email_md(gross).exists()

    status = _aendere(gross, "Keine E-Mail.")

    assert status["state"] == "freigabe"
    assert not _email_md(gross).exists()


def test_null_nach_hinweis_entfernt_die_alte_email(gross):
    _stelle_mit_adresse(gross.ordner)
    gross.starte(
        _antwort(), _ohne_bogen(),
        schreiber=(_brief(email=MIT_EMAIL),), pruefer=(OHNE_BEFUND,) * 2,
    )
    assert _email_md(gross).exists()

    status = _aendere(gross, "Ohne Anschreiben.")

    assert status["state"] == "freigabe"
    assert not _email_md(gross).exists()
    assert len(gross.uebergaben(SCHREIBER_TEXT)) == 1


def test_ohne_bogen_entsteht_keine_email(fall):
    fall.ausgabe.mkdir()
    _email_md(fall).write_text("An: alt\n", "utf-8")

    status = fall.starte(_ohne_bogen())

    assert status["state"] == "freigabe"
    assert fall.uebergaben(SCHREIBER_TEXT) == []
    assert not _email_md(fall).exists()


def test_fremde_adresse_ist_befund_und_ablage_schreibt_nichts(fall):
    _stelle_mit_adresse(fall.ordner)

    # Ohne zweite Antwort hält der mock-Executor im Zustand brief.
    status = fall.starte(
        _antwort(), schreiber=(_brief(email=FREMDE_ADRESSE),),
    )

    assert status["state"] == "brief"
    assert ("brief_ablage", "korrektur", "brief") in _wege(fall)
    assert not (fall.ausgabe / "anschreiben.md").exists()
    assert not _email_md(fall).exists()
    assert fall.uebergaben(PRUEFER_TEXT) == []


def test_befund_zur_email_geht_an_den_schreiber(fall):
    _stelle_mit_adresse(fall.ordner)

    status = fall.starte(
        _antwort(),
        schreiber=(_brief(email=FREMDE_ADRESSE), _brief(email=MIT_EMAIL)),
    )

    assert status["state"] == "freigabe"
    erste, zweite = fall.uebergaben(SCHREIBER_TEXT)
    assert ADRESSBEFUND not in erste
    assert ADRESSBEFUND in zweite.partition("## Befunde zum letzten Brief")[2]
    assert f"An: {ADRESSE}\n" in _email_md(fall).read_text("utf-8")


def _flacher_fall(tmp_path):
    """Arbeitsordner mit beispiele/fall, ohne ki-dev."""
    ordner = tmp_path / "fall"
    shutil.copytree(BEISPIELE / "fall", ordner)
    _ablauf_schreiben(ordner)
    _stelle_mit_adresse(ordner)
    _stelle_ergaenzen(ordner, AUSSCHLUSS)
    return ordner


def _brief_ablegen(ordner, email, plaetze=None):
    from types import SimpleNamespace

    from bewerbung_ops import brief_ablegen, lesen

    daten = {
        **lesen(SimpleNamespace(workdir=ordner, inputs={})), "sprache": "de",
        "bogen": "anschreiben", "email": email, "runde": 0,
        "plaetze": plaetze or _brief()["plaetze"], "translation": None,
    }
    return brief_ablegen(SimpleNamespace(workdir=ordner, inputs=daten))


def test_ablage_schreibt_email_und_loescht_sie_bei_ausschluss(tmp_path):
    ordner = _flacher_fall(tmp_path)
    email = ordner / "ausgabe" / "email.md"

    assert _brief_ablegen(ordner, MIT_EMAIL)["event"] == "done"
    assert email.read_text("utf-8").startswith(f"An: {ADRESSE}\n")

    assert _brief_ablegen(ordner, AUSGESCHLOSSEN)["event"] == "done"
    assert not email.exists()
    assert (ordner / "ausgabe" / "anschreiben.md").exists()


def test_ohne_adresse_in_der_stelle_bleibt_an_leer(tmp_path):
    ordner = tmp_path / "fall"
    shutil.copytree(BEISPIELE / "fall", ordner)
    _ablauf_schreiben(ordner)
    ohne = {
        **MIT_EMAIL, "an": None, "kennzahl": None,
        "betreff": f"Bewerbung als {STELLENTITEL}",
    }

    assert _brief_ablegen(ordner, ohne)["event"] == "done"
    text = (ordner / "ausgabe" / "email.md").read_text("utf-8")
    assert text.startswith(f"An: \nBetreff: Bewerbung als {STELLENTITEL}\n")


@pytest.mark.parametrize(
    ("plaetze", "erwartet"),
    [
        (None, [ADRESSBEFUND]),
        ({"stelle": "x", "erfahrung": "x"},
         ["Platz bezug im Bogen anschreiben ist nicht gefüllt",
          ADRESSBEFUND]),
    ],
    ids=["nur-email", "plaetze-und-email"],
)
def test_befund_zur_email_schreibt_weder_anschreiben_noch_email(
    tmp_path, plaetze, erwartet,
):
    ordner = _flacher_fall(tmp_path)
    ausgabe = ordner / "ausgabe"
    ausgabe.mkdir()
    (ausgabe / "email.md").write_text("Alt.", "utf-8")

    ergebnis = _brief_ablegen(ordner, FREMDE_ADRESSE, plaetze)

    assert ergebnis["event"] == "korrektur"
    assert len(ergebnis["brief_befunde"]) == len(erwartet)
    for befund, teil in zip(ergebnis["brief_befunde"], erwartet, strict=True):
        assert teil in befund
    assert not (ausgabe / "anschreiben.md").exists()
    assert (ausgabe / "email.md").read_text("utf-8") == "Alt."


def test_antwortschema_des_briefs_verlangt_email():
    ablauf = tomllib.loads(ABLAUF.read_text("utf-8"))
    (brief,) = [z for z in ablauf["state"] if z["id"] == "brief"]
    schema = brief["answer_schema"]
    email = schema["properties"]["email"]

    # Ein Brief (else) verlangt email; nur die Frage (then) schließt sie aus.
    assert "email" in schema["else"]["required"]
    assert set(email["required"]) == set(email["properties"]) == {
        "kanal", "fundstelle", "an", "kennzahl", "stellentitel", "betreff",
        "text",
    }
    assert email["additionalProperties"] is False
    assert email["properties"]["kanal"] == {
        "enum": ["email", "ausgeschlossen"],
    }
    assert set(ablauf["op"]["brief_ablage"]["input"]) >= {"stelle", "email"}
    assert '"email": {"kanal": "email"' in SCHREIBER_TEXT
