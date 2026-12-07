"""E-Mail-Angaben gegen eine erfundene Stelle prüfen und email.md bauen."""

import pytest

from bewerbung_ops.email import email_befunde, email_text

STELLE = """Beispielwerk Demostadt GmbH
Wir suchen eine Fachkraft für
Lagerlogistik (m/w/d), Kennzahl BW-2026/017.
Bewerbung bitte per E-Mail an jobs@beispielwerk.example.
"""
STELLE_OHNE = """Beispielamt Musterhausen
Sachbearbeitung Demo (w/m/d)
Bewerbungen per E-Mail können wir leider nicht annehmen.
Bitte nutzen Sie unser Online-Portal.
"""
TEXT = (
    "Sehr geehrte Damen und Herren,\n\n"
    "anbei meine Bewerbung.\n\n"
    "Mit freundlichen Grüßen\n{{kontakt.name}}\n{{kontakt.telefon}}\n"
)


def _email(**anders):
    email = {
        "kanal": "email",
        "fundstelle": None,
        "an": "jobs@beispielwerk.example",
        "stellentitel": "Fachkraft für Lagerlogistik (m/w/d)",
        "kennzahl": "BW-2026/017",
        "betreff": "Bewerbung als Fachkraft für Lagerlogistik (m/w/d), "
        "Kennzahl BW-2026/017",
        "text": TEXT,
    }
    email.update(anders)
    return email


def _ausgeschlossen(**anders):
    email = dict.fromkeys(
        ("an", "stellentitel", "kennzahl", "betreff", "text")
    )
    email.update(
        kanal="ausgeschlossen",
        fundstelle="Bewerbungen per E-Mail können wir leider nicht annehmen.",
    )
    email.update(anders)
    return email


def test_gueltige_email_ohne_befund():
    # Der Titel läuft in der Stelle über einen Zeilenumbruch.
    assert email_befunde(STELLE, _email()) == []


def test_ohne_kennzahl_und_adresse_ohne_befund():
    email = _email(
        an=None,
        kennzahl=None,
        betreff="Bewerbung als Fachkraft für Lagerlogistik (m/w/d)",
    )
    assert email_befunde(STELLE, email) == []


def test_titel_mit_anderem_leerraum_ohne_befund():
    email = _email(
        stellentitel="Fachkraft  für\tLagerlogistik (m/w/d)",
    )
    assert email_befunde(STELLE, email) == []


def _ein_befund(stelle, email, *teile):
    befunde = email_befunde(stelle, email)
    assert len(befunde) == 1, befunde
    for teil in teile:
        assert teil in befunde[0]


def test_kennzahl_nicht_in_der_stelle():
    email = _email(
        kennzahl="BW-2026/018",
        betreff="Bewerbung als Fachkraft für Lagerlogistik (m/w/d), "
        "Kennzahl BW-2026/018",
    )
    _ein_befund(STELLE, email, "Kennzahl", "BW-2026/018", "Stelle")


def test_titel_nicht_in_der_stelle():
    email = _email(
        stellentitel="Fachkraft für Logistik (m/w/d)",
        betreff="Bewerbung als Fachkraft für Logistik (m/w/d), "
        "Kennzahl BW-2026/017",
    )
    _ein_befund(STELLE, email, "Stellentitel", "Stelle")


def test_betreff_ohne_titel():
    email = _email(betreff="Bewerbung, Kennzahl BW-2026/017")
    _ein_befund(STELLE, email, "Betreff", "Stellentitel")


def test_betreff_ohne_kennzahl():
    email = _email(
        betreff="Bewerbung als Fachkraft für Lagerlogistik (m/w/d)"
    )
    _ein_befund(STELLE, email, "Betreff", "Kennzahl")


def test_ausgeschlossen_mit_fundstelle_ohne_befund():
    assert email_befunde(STELLE_OHNE, _ausgeschlossen()) == []


def test_ausgeschlossen_fundstelle_nicht_in_der_stelle():
    email = _ausgeschlossen(fundstelle="Keine Bewerbung per E-Mail.")
    _ein_befund(STELLE_OHNE, email, "Fundstelle", "Stelle")


@pytest.mark.parametrize("fundstelle", [None, "", "  \n"])
def test_ausgeschlossen_ohne_fundstelle(fundstelle):
    email = _ausgeschlossen(fundstelle=fundstelle)
    _ein_befund(STELLE_OHNE, email, "Fundstelle")


@pytest.mark.parametrize(
    "feld", ["an", "stellentitel", "kennzahl", "betreff", "text"]
)
def test_ausgeschlossen_mit_weiterem_feld(feld):
    email = _ausgeschlossen(**{feld: "x"})
    _ein_befund(STELLE_OHNE, email, feld, "null")


@pytest.mark.parametrize("feld", ["stellentitel", "betreff", "text"])
@pytest.mark.parametrize("wert", [None, "", " \n"])
def test_leeres_pflichtfeld(feld, wert):
    befunde = email_befunde(STELLE, _email(**{feld: wert}))
    assert f"E-Mail: {feld} ist leer." in befunde


def test_adresse_nicht_in_der_stelle():
    email = _email(an="bewerbung@beispielwerk.example")
    _ein_befund(STELLE, email, "Adresse", "Stelle")


@pytest.mark.parametrize("an", ["Beispielwerk", "a@@b", "jobs @beispielwerk"])
def test_an_ist_keine_adresse(an):
    stelle = STELLE + an + "\n"
    _ein_befund(stelle, _email(an=an), "keine Adresse")


def test_betreff_mehrzeilig():
    email = _email(
        betreff="Bewerbung als Fachkraft für\nLagerlogistik (m/w/d), "
        "Kennzahl BW-2026/017"
    )
    _ein_befund(STELLE, email, "Betreff", "mehrzeilig")


@pytest.mark.parametrize("feld", ["betreff", "an"])
@pytest.mark.parametrize("klammer", ["{{", "}}"])
def test_klammern_in_betreff_und_an(feld, klammer):
    email = _email()
    email[feld] = email[feld] + klammer
    stelle = STELLE + email["an"] + "\n"
    befunde = email_befunde(stelle, email)
    assert any("geschweifte Klammern" in b for b in befunde), befunde


@pytest.mark.parametrize(
    "platzhalter",
    ["{{link.ablauf}}", "{{kontakt.Name}}", "{{ kontakt.name }}", "{{frei.x}}"],
)
def test_fremder_platzhalter_im_text(platzhalter):
    email = _email(text=TEXT + platzhalter + "\n")
    _ein_befund(STELLE, email, platzhalter, "{{kontakt.FELD}}")


@pytest.mark.parametrize("rest", ["{{kontakt.name", "kontakt.name}}", "{{"])
def test_klammern_ohne_gegenstueck_im_text(rest):
    email = _email(text=TEXT + rest + "\n")
    _ein_befund(STELLE, email, "Gegenstück")


def test_email_text():
    assert email_text(_email()) == (
        "An: jobs@beispielwerk.example\n"
        "Betreff: Bewerbung als Fachkraft für Lagerlogistik (m/w/d), "
        "Kennzahl BW-2026/017\n"
        "\n" + TEXT
    )


def test_email_text_ohne_adresse():
    zeilen = email_text(_email(an=None)).split("\n")
    assert zeilen[0] == "An: "
    assert zeilen[1].startswith("Betreff: Bewerbung als")
    assert zeilen[2] == ""


def test_email_text_ausgeschlossen():
    assert email_text(_ausgeschlossen()) is None
