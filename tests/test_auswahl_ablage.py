"""Ablage der Auswahl und Auswertung der Prüferantwort."""

import tomllib

import pytest
from ablauf_hilfen import (
    ABLAUF,
    LEBENSLAUF,
    PLATZ,
    PRUEFER_TEXT,
    PUNKTE,
    SCHREIBER_TEXT,
    STATIONEN,
    VORLAGEN,
    WURZEL,
    _antwort,
    _ereignisse,
    _fassung,
)
from projekt_hilfen import (
    ANDERE_FUNDSTELLE,
    BAU,
    projekt,
    projekt_schreiben,
    verweis,
)


def test_lauf_legt_gewaehlte_lebenslauf_fassung_ab(fall):
    antwort = _antwort(
        auswahl={
            STATIONEN: [f"{STATIONEN}.1", f"{STATIONEN}.0"],
            f"{PUNKTE}": [f"{PUNKTE}.2"],
        },
    )

    status = fall.starte(antwort)

    assert (status["status"], status["state"]) == (
        "awaiting_input", "freigabe",
    )
    assert sorted(p.name for p in fall.ausgabe.iterdir()) == [
        "anschreiben.md", "lebenslauf.yaml", "restliste.yaml", "vorschlag.yaml",
    ]
    erste, zweite = LEBENSLAUF["berufserfahrung"]
    (stelle,) = erste["stellen"]
    punkt = stelle["punkte"][2]
    assert _fassung(fall) == {
        **LEBENSLAUF,
        "motivation": "Freier Text.",
        "berufserfahrung": [
            zweite, {**erste, "stellen": [{**stelle, "punkte": [punkt]}]},
        ],
    }
    assert "kontakt" not in _fassung(fall)


@pytest.mark.parametrize(
    ("schlecht", "verweis"),
    [
        (_antwort(auswahl={"lebenslauf:hobbys": []}), "lebenslauf:hobbys"),
        (_antwort(auswahl={STATIONEN: [f"{STATIONEN}.7"]}),
         f"{STATIONEN}.7"),
        (_antwort(auswahl={STATIONEN: [f"{STATIONEN}.0"] * 2}),
         f"{STATIONEN}.0"),
        (_antwort(frei={}), PLATZ),
        (_antwort(frei={PLATZ: "x", "lebenslauf:hobby": "x"}),
         "lebenslauf:hobby"),
        (_antwort(frei={PLATZ: ""}), PLATZ),
        (_antwort(frei={PLATZ: "{{kontakt.name}}"}), PLATZ),
    ],
    ids=["liste", "fremd", "doppelt", "fehlt", "zuviel", "leer",
         "klammern"],
)
def test_befund_zur_auswahl_schreibt_nichts_und_geht_zur_auswahl(
    fall, schlecht, verweis
):
    # Ohne dritte Antwort hält der mock-Executor im Zustand auswahl.
    status = fall.starte(schlecht, schlecht)

    assert status["state"] == "auswahl"
    assert not fall.ausgabe.exists()
    assert fall.uebergaben(PRUEFER_TEXT) == []
    # Auch nach einer Korrektur zeigt die Übergabe die Daten der Quelle.
    erste, zweite, *_ = fall.uebergaben()
    rest = zweite.removeprefix(erste.rstrip()).strip()
    kopf, _, befunde = rest.partition("\n\n- ")
    assert kopf == "## Befunde zur letzten Auswahl"
    assert f" {verweis} " in befunde
    assert "\n- " not in befunde


def test_beleg_mit_unbekanntem_verweis_geht_befund_in_die_naechste_uebergabe(
    fall,
):
    verweis = "lebenslauf:kenntnisse.99.wert"
    schlecht = _antwort(beleg=verweis, wert=5)

    status = fall.starte(schlecht, schlecht)

    assert status["state"] == "auswahl"
    assert not fall.ausgabe.exists()
    erste, zweite, *_ = fall.uebergaben()
    assert "## Befunde zur letzten Auswahl" not in erste
    befunde = zweite.partition("## Befunde zur letzten Auswahl")[2]
    assert f" {verweis} " in befunde


# Zwei Datenordner mit verschiedenen Projektnamen.
@pytest.mark.parametrize("name", ["kiesel", "Werft_2"])
def test_projektbeleg_erreicht_schreiber_und_pruefer(fall, name):
    projekt_schreiben(fall.ordner, projekt(name), f"{name}.yaml")

    status = fall.starte(_antwort(beleg=verweis(name), wert=BAU))

    assert status["state"] == "freigabe", status
    assert (fall.ausgabe / "anschreiben.md").is_file()
    assert BAU not in (fall.ausgabe / "lebenslauf.yaml").read_text("utf-8")
    for rolle in (SCHREIBER_TEXT, PRUEFER_TEXT):
        belege = fall.uebergaben(rolle)[0].partition("## Belege\n")[2]
        assert f"beleg: {verweis(name)}\n" in belege
        assert f"wert: {BAU}\n" in belege


@pytest.mark.parametrize(("beleg", "wert"), [
    (verweis(), "Build läuft in Python."),
    (verweis(fundstelle=ANDERE_FUNDSTELLE), BAU),
    (verweis("moos"), BAU),
], ids=["wortlaut", "fundstelle", "projekt"])
def test_ungueltiger_projektbeleg_geht_an_den_auswaehler(fall, beleg, wert):
    projekt_schreiben(fall.ordner, projekt("kiesel"))
    schlecht = _antwort(beleg=beleg, wert=wert)

    status = fall.starte(schlecht, schlecht)

    assert status["state"] == "auswahl"
    assert not fall.ausgabe.exists()
    befunde = fall.uebergaben()[1].partition(
        "## Befunde zur letzten Auswahl"
    )[2]
    assert f"Beleg {beleg} " in befunde


def test_lebenslauf_beleg_muss_auch_mit_projektdatei_in_die_fassung(fall):
    projekt_schreiben(fall.ordner, projekt("kiesel"))
    schlecht = _antwort(
        auswahl={STATIONEN: [f"{STATIONEN}.1"]},
        beleg=f"{STATIONEN}.0.unternehmen",
        wert=LEBENSLAUF["berufserfahrung"][0]["unternehmen"],
    )

    status = fall.starte(schlecht, schlecht)

    assert status["state"] == "auswahl"
    assert "kommt nicht in die gebaute Fassung" in fall.uebergaben()[1]


@pytest.mark.parametrize(
    "lebenslauf",
    [
        None, {}, {"auswahl": {}}, {"frei": {}},
        {"auswahl": {}, "frei": {}},
        {"basis": "", "auswahl": {}, "frei": {}},
        {"auswahl": {STATIONEN: f"{STATIONEN}.0"}, "frei": {}},
        {"auswahl": {STATIONEN: [0]}, "frei": {}},
        {"auswahl": {}, "frei": {PLATZ: 1}},
    ],
)
def test_lebenslauf_der_antwort_hat_feste_form(fall, lebenslauf):
    antwort = {**_antwort(), "lebenslauf": lebenslauf}
    if lebenslauf is None:
        del antwort["lebenslauf"]

    status = fall.starte(antwort)

    assert status["state"] == "auswahl"
    assert not fall.ausgabe.exists()
    abgelehnt = [
        zeile for zeile in _ereignisse(fall)
        if zeile["event"] == "protocol_error"
    ]
    assert "lebenslauf" in abgelehnt[0]["reason"]


def test_texte_nennen_die_dritte_datei():
    readme = (WURZEL / "docs" / "daten.md").read_text("utf-8")
    freigabe = (VORLAGEN / "freigabe.txt").read_text("utf-8")

    assert "ausgabe/lebenslauf.yaml" in readme
    assert "**freier Platz**" in readme
    assert "ausgabe/lebenslauf.yaml" in freigabe


@pytest.mark.parametrize(
    "antwort",
    [
        {"event": ereignis, "befunde": befunde, "unsupported": []}
        for ereignis in ("ok", "korrektur")
        for befunde in ([], [{"ziel": "brief", "befund": "Unbelegt."}])
    ],
    ids=["ok-leer", "ok-befund", "korrektur-leer", "korrektur-befund"],
)
def test_ereignis_des_pruefers_ausser_done_wird_abgelehnt(fall, antwort):
    status = fall.starte(_antwort(), pruefer=(antwort,))

    assert status["state"] == "pruefung"
    abgelehnt = [
        zeile for zeile in _ereignisse(fall)
        if zeile["event"] == "protocol_error"
    ]
    assert "pruefung.event: enum" in abgelehnt[0]["reason"]
    assert len(fall.uebergaben()) == 1


def test_auswertung_ruft_kein_modell_auf():
    ablauf = tomllib.loads(ABLAUF.read_text("utf-8"))
    (zustand,) = (
        z for z in ablauf["state"] if z["id"] == "auswertung"
    )

    assert zustand == {
        "id": "auswertung",
        "kind": "work",
        "operation": [{"do": "auswerten", "repeatable": True}],
    }
    # Die Operation ist an eine Ablauffunktion gebunden, nicht an turn.
    assert ablauf["op"]["auswerten"]["do"] == "auswerten"


def test_pruefer_antwort_ohne_befunde_wird_abgelehnt(fall):
    status = fall.starte(_antwort(), pruefer=({"event": "done"},))

    assert status["state"] == "pruefung"
    abgelehnt = [
        zeile for zeile in _ereignisse(fall)
        if zeile["event"] == "protocol_error"
    ]
    assert "befunde" in abgelehnt[0]["reason"]
