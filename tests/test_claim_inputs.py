"""Was ``start`` und ``revise`` aus der Ablage der Aussagen in den Lauf geben."""

import json

import pytest
import yaml
from ablage_hilfen import antwort, dokumente, git_ordner
from ablauf_hilfen import PRUEFER_TEXT, SCHREIBER_TEXT
from doku_hilfen import WURZEL
from objekt_hilfen import ablegen, gespeichert, mit_sqlite3
from projekt_hilfen import ANDERER_TEXT, BAU, NUTZUNG, projekt
from test_beispiel_lauf import absolute_pfade
from test_inherited_answers import _antworten_setzen, _uebergabe
from test_revise import _record, _revise
from test_start import ANTWORT as AUSWAHL
from test_start import PRUEFER, VORAB, Anwender, _rolle

from bewerbung.claim_inputs import collect
from bewerbung.daten import Orte, StartFehler, eingaben_kopieren, eingaben_pruefen

NEIN = "Er betreut 40 Server."
JA = "Er entwarf den Ablauf selbst."
OFFEN = "Er plant in Schritten."
ZITAT = "Ich will den Ablauf als Daten."


def _schreiben(daten, inhalte):
    """Objekte in den Bestand, alles andere als Datei unter seinem Namen."""
    objekte = [i for i in inhalte.values() if isinstance(i, dict) and "art" in i]
    ablegen(daten, *objekte)
    for name, inhalt in inhalte.items():
        if inhalt in objekte:
            continue
        pfad = daten / name
        pfad.parent.mkdir(parents=True, exist_ok=True)
        text = inhalt if isinstance(inhalt, str) else yaml.safe_dump(inhalt)
        pfad.write_text(text, "utf-8")


def _aussage(kennung, text, status, **felder):
    return {f"aussage:{kennung}": {
        "art": "aussage", "id": kennung, "text": text, "status": status, **felder,
    }}


ABGELEHNT = _aussage("zahl", NEIN, "abgelehnt")


class Daten:
    """Datenordner ohne ki-dev: sammeln und in den Arbeitsordner legen."""

    def __init__(self, wurzel):
        self.daten, self.arbeit = wurzel / "daten", wurzel / "arbeit"
        self.arbeit.mkdir()
        self.orte = Orte(wurzel / "config.toml", self.daten, config_fehlt=False)
        _schreiben(self.daten, {
            "stelle.md": "Stelle.", "lebenslauf.yaml": "titel: Entwickler\n",
            "anschreiben.md": "Guten Tag\n",
        })

    def lauf(self, **dateien):
        """Die ``ClaimInputs``; die Kopien liegen im Arbeitsordner."""
        _schreiben(self.daten, dateien)
        quellen = eingaben_pruefen(self.daten / "stelle.md", self.daten)
        ergebnis = collect(self.orte, quellen)
        eingaben_kopieren(quellen, self.arbeit)
        ergebnis.write(self.arbeit)
        return ergebnis

    def kopie(self, name):
        text = (self.arbeit / "eingabe" / name).read_text("utf-8")
        return yaml.safe_load(text)

    def texte(self, name):
        return [a["text"] for a in self.kopie(f"aussagen/{name}.yaml")]


@pytest.fixture
def daten(tmp_path):
    return Daten(tmp_path)


# Abgelehntes
def test_abgelehntes_fehlt_trotz_eingang(daten):
    daten.lauf(**ABGELEHNT, **{
        "confirmed/0001.yaml": [{"text": NEIN}, {"text": JA}],
        "antworten/0001.yaml": [
            antwort(NEIN), antwort("roh", wording=f"  {NEIN}\n"),
            antwort(f"{NEIN} Seit Jahren."), antwort("Ich mag Steine."),
        ],
    })

    assert daten.texte("belegt") == [JA]
    assert daten.texte("offen") == []
    assert [a["answer"] for a in daten.kopie("antworten/0001.yaml")] == [
        "Ich mag Steine.",
    ]
    for datei in (daten.arbeit / "eingabe").rglob("*.yaml"):
        assert "40 Server" not in datei.read_text("utf-8"), datei


def test_textstelle_mit_abgelehntem_fehlt_in_der_kopie(daten):
    inhalt = projekt("kiesel")
    umbruch = NUTZUNG.replace("Schichten in", "Schichten\nin")
    inhalt["passages"][0]["text"] = f"{umbruch}\n{BAU}"

    daten.lauf(**_aussage("nutzung", NUTZUNG, "abgelehnt"), **{
        "projekt:kiesel": inhalt,
    })

    (stelle,) = daten.kopie("projekte/kiesel.yaml")["passages"]
    assert stelle["text"] == ANDERER_TEXT
    assert gespeichert(daten.daten)["projekt:kiesel"] == inhalt


def test_ohne_abgelehntes_bleiben_die_kopien_byte_gleich(daten):
    antworten = "# Notiz\n" + yaml.safe_dump([antwort("Ich mag Steine.")])

    daten.lauf(**ABGELEHNT, **{
        "antworten/0001.yaml": antworten, "projekt:kiesel": projekt("kiesel"),
    })

    kopie = daten.arbeit / "eingabe/antworten/0001.yaml"
    assert kopie.read_text("utf-8") == antworten
    assert daten.kopie("projekte/kiesel.yaml") == projekt("kiesel")


def test_frueherer_wortlaut_einer_abgelehnten_gilt_als_abgelehnt(daten):
    daten.lauf(
        **_aussage("zahl", "Er betreut 4 Server.", "abgelehnt", frueher=[NEIN, JA]),
        # Diesen Wortlaut hat der Mensch danach selbst bestätigt.
        **_aussage("entwurf", JA, "bestaetigt"),
        **{"antworten/0001.yaml": [antwort(NEIN), antwort(JA)]},
    )

    assert daten.texte("belegt") == [JA]
    assert [a["answer"] for a in daten.kopie("antworten/0001.yaml")] == [JA]


def test_enthaltenes_abgelehntes_sperrt_in_jedem_status(daten):
    ergebnis = daten.lauf(
        **ABGELEHNT, **_aussage("lang", f"{NEIN} Das war 2019.", "bestaetigt"),
        **_aussage("frage", f"{NEIN} Bis heute.", "offen"),
        # Zwei Dateien mit demselben Text: Das Nein geht vor.
        **_aussage("zahl2", NEIN, "bestaetigt"),
        **_aussage("gut", JA, "bestaetigt"),
    )

    assert daten.texte("belegt") == [JA]
    assert daten.texte("offen") == []
    assert [n.partition(" enthält")[0] for n in ergebnis.notes] == [
        "Nicht im Lauf: aussage:frage (offen)",
        "Nicht im Lauf: aussage:lang (bestätigt)",
        "Nicht im Lauf: aussage:zahl2 (bestätigt)",
    ]
    for zeile in ergebnis.notes:
        assert "aussage:zahl (abgelehnt)" in zeile
        assert "40 Server" not in zeile


def test_quellenzitat_mit_abgelehntem_fehlt_in_der_kopie(daten):
    def quelle(kennung, zitat):
        return {f"quelle:{kennung}": {
            "art": "quelle", "id": kennung, "typ": "dokument", "titel": "Notiz",
            "fundstelle": "a.md:1", "zitat": zitat,
        }}

    daten.lauf(
        **ABGELEHNT, **quelle("mit", f"Er sagt: {NEIN}"), **quelle("ohne", ZITAT),
        **_aussage(
            "entwurf", JA, "bestaetigt", quellen=["quelle:mit", "quelle:ohne"],
        ),
    )

    (belegt,) = daten.kopie("aussagen/belegt.yaml")
    assert belegt["quellen"] == [
        {"titel": "Notiz", "fundstelle": "a.md:1"},
        {"titel": "Notiz", "fundstelle": "a.md:1", "zitat": ZITAT},
    ]


# Offenes und Quellen
def test_offenes_steht_nur_einmal_vor_dem_auswaehler(daten):
    daten.lauf(**{
        "angaben/0001.yaml": [{"text": OFFEN}, {"text": "Ich mag Steine."}],
        "antworten/0001.yaml": [antwort("Ich mag Steine.")],
    })

    assert daten.texte("belegt") == []
    (offen,) = daten.kopie("aussagen/offen.yaml")
    assert (offen["text"], offen["status"]) == (OFFEN, "offen")


def test_felder_und_quellen_der_ablage_stehen_im_lauf(daten):
    daten.lauf(**_aussage(
        "entwurf", JA, "bestaetigt", projekt="projekt:kiesel",
        umfang="grundentwurf", quellen=["quelle:lob", "projekt:kiesel"],
    ), **{"projekt:kiesel": projekt("kiesel"), "quelle:lob": {
        "art": "quelle", "id": "lob", "typ": "empfehlung", "titel": "Lob",
        "zitat": ZITAT, "gefunden": "2026-12-01",
    }})

    assert daten.kopie("aussagen/belegt.yaml") == [{
        "id": "entwurf", "text": JA, "status": "bestaetigt",
        "quellen": [{"titel": "Lob", "zitat": ZITAT}, {"titel": "Projekt kiesel"}],
        "projekt": "kiesel", "umfang": "grundentwurf",
    }]


@pytest.mark.parametrize("status", ["bestaetigt", "abgelehnt"])
def test_verweis_auf_eine_fehlende_quelle_haelt(daten, status):
    ablegen(
        daten.daten, {"art": "quelle", "id": "weg", "typ": "dokument", "titel": "x"},
        *_aussage("x", JA, status, quellen=["quelle:weg"]).values(),
    )
    mit_sqlite3(daten.daten, "DELETE FROM quelle")

    with pytest.raises(
        StartFehler, match=r"^aussage:x: quellen\.0: Verweis ins Leere$",
    ):
        daten.lauf()


# Fassung, Bogen und Baustein
def test_leitlinien_und_andere_dateien_halten_den_start_nicht(daten):
    (daten.daten / "anschreiben.md").unlink()

    daten.lauf(**ABGELEHNT, **{
        "anschreiben/de/web.md": "Guten Tag\n",
        "anschreiben/de/leitlinien-schreiber.md": f"Schreibe nie: {NEIN}\n",
    })

    assert daten.texte("belegt") == []


def _alles_ohne_uebernahme(anwender):
    ordner = [
        p for p in anwender.daten.iterdir()
        if p.name != "bewerbung.sqlite"
    ]
    return anwender.stand(*ordner)


@pytest.fixture
def anwender(tmp_path):
    return Anwender(tmp_path)


def test_abgelehntes_in_fassung_bogen_und_baustein_haelt_den_start(anwender):
    (anwender.daten / "anschreiben.md").unlink()
    (anwender.daten / "lebenslauf.yaml").rename(anwender.daten / "alt.yaml")
    _schreiben(anwender.daten, {
        **ABGELEHNT, "confirmed/0001.yaml": [{"text": JA}],
        "lebenslauf/web.yaml": "motivation: >\n  Er betreut\n  40 Server.\n",
        "lebenslauf/ohne.yaml": "motivation: x\n",
        "anschreiben/de/web.md": f"Hallo,\n{NEIN}\n",
        "anschreiben/de/bausteine/kopf.md": f"{NEIN}\n",
    })
    vorher = _alles_ohne_uebernahme(anwender)

    ergebnis = anwender.starte()

    assert ergebnis.returncode == 1
    for datei in ("lebenslauf/web.yaml", "anschreiben/de/web.md",
                  "anschreiben/de/bausteine/kopf.md"):
        assert f"aussage:zahl in {datei}" in ergebnis.stderr
    assert "ohne.yaml" not in ergebnis.stderr
    assert "40 Server" not in ergebnis.stdout + ergebnis.stderr
    assert _alles_ohne_uebernahme(anwender) == vorher
    # Die Übernahme davor bleibt.
    assert len(gespeichert(anwender.daten)) == 3


def test_verweis_ins_leere_haelt_vor_der_bewerbung(anwender):
    _schreiben(anwender.daten, {
        **_aussage("zahl", NEIN, "offen"), "confirmed/0001.yaml": [{"text": JA}],
    })
    mit_sqlite3(anwender.daten, "UPDATE aussage SET projekt = 'vielleicht'")
    vorher = anwender.stand()

    ergebnis = anwender.starte()

    assert ergebnis.returncode == 1
    assert "aussage:zahl: projekt: Verweis ins Leere" in ergebnis.stderr
    assert "vielleicht" not in ergebnis.stderr
    assert "Traceback" not in ergebnis.stderr
    assert anwender.stand() == vorher


# Ganze Läufe mit Testagent
def _angaben_block(uebergabe):
    """Der Abschnitt der bestätigten Angaben bis zur nächsten Überschrift."""
    _, titel, rest = uebergabe.partition("## Vom Menschen bestätigte Angaben")
    assert titel
    return rest.partition("\n## ")[0].strip()


def test_lauf_belegt_aus_der_ablage_eines_zweiten_datenordners(tmp_path):
    """Zwei Quellen; Schreiber und Prüfer bekommen denselben Verweis."""
    (tmp_path / "anwender").mkdir()
    anwender = Anwender(tmp_path / "anwender")
    kiesel = git_ordner(tmp_path / "repos/kiesel", {"a.md": f"{ZITAT}\n"})
    lauf = dokumente(tmp_path / "gespraeche", {"mai.md": "Erst planen.\n"})
    config = (anwender.config / "config.toml").read_text("utf-8")
    anwender.schreibe("config.toml", (
        f'{config}\n[quellen]\nkiesel = "{kiesel}"\ngespraeche = "{lauf}"\n'
    ))
    vorschlag = json.loads(json.dumps(VORAB))
    vorschlag["proposal"]["motivation"]["suggestions"][0]["source"] = OFFEN
    anwender.schreibe(
        "profil.toml", _rolle("auswaehler", AUSWAHL, vorschlag) + PRUEFER,
    )
    _schreiben(anwender.daten, {
        "confirmed/0001.yaml": [
            {"text": JA, "quelle": "/references/kiesel/a.md:1", "zitat": ZITAT},
            {"text": NEIN},
        ],
        "angaben/0002.yaml": [
            {"text": OFFEN, "quelle": "/references/gespraeche/mai.md:1",
             "zitat": "Erst planen."},
            {"text": NEIN},
        ],
        "angaben/0002-antwort.yaml": {"confirmed": [], "rejected": [2]},
    })
    vorher = _alles_ohne_uebernahme(anwender)

    ergebnis = anwender.starte()

    assert ergebnis.returncode == 0, ergebnis.stderr
    laufordner = anwender.daten / "laeufe/0001"
    uebergaben = [
        p.read_text("utf-8")
        for p in (laufordner / "handoffs/turns").rglob("*") if p.is_file()
    ]
    bloecke = {
        _angaben_block(u) for u in uebergaben
        if u.startswith((SCHREIBER_TEXT.rstrip(), PRUEFER_TEXT.rstrip()))
    }
    (block,) = bloecke
    assert "- eingabe/aussagen/belegt.yaml (1 Angaben, " in block
    assert JA not in block
    datei = anwender.daten / "bewerbungen/0001/eingabe/aussagen/belegt.yaml"
    (belegt,) = yaml.safe_load(datei.read_text("utf-8"))
    assert (belegt["text"], belegt["status"]) == (JA, "bestaetigt")
    assert belegt["quellen"] == [
        {"titel": "Fundstelle in kiesel", "fundstelle": "a.md:1", "zitat": ZITAT},
    ]
    (frage,) = _record(anwender, "0001")["data"]["pre_questions"]
    assert frage["suggestions"][0]["origin"] == "offene Aussage"
    arbeit = anwender.daten / "bewerbungen/0001"
    dateien = [p for p in arbeit.rglob("*") if p.is_file()]
    assert dateien
    for text in [*uebergaben, *(p.read_text("utf-8") for p in dateien)]:
        assert NEIN not in text
    nachher = _alles_ohne_uebernahme(anwender)
    assert {p: nachher[p] for p in vorher} == vorher


@pytest.mark.parametrize("status", ["abgelehnt", "offen"])
def test_revise_nimmt_offene_antworten_und_keine_abgelehnte(anwender, status):
    assert anwender.starte("--sprache", "de").returncode == 0
    frage = {"kind": "motivation", "question": "Warum?", "answer": JA,
             "confirmed": True}
    _antworten_setzen(anwender, [frage])
    _schreiben(anwender.daten, _aussage("grund", JA, status))
    alt = anwender.daten / "bewerbungen/0001"
    vorher = anwender.stand(alt)

    ergebnis = _revise(anwender)

    assert ergebnis.returncode == 0, ergebnis.stderr
    daten = _record(anwender, "0002")["data"]
    pruefung = _uebergabe(anwender, PRUEFER_TEXT)
    if status == "offen":
        # Nach dem Hinweis steht sie nicht im Entwurf: nur noch Angabe.
        assert daten["pre_answers"] == [
            {**frage, "confirmed": False, "former_wordings": [JA]},
        ]
        assert daten["confirmed_claims"] == [JA]
        assert JA in _angaben_block(pruefung)
    else:
        assert daten["pre_answers"] == [
            {**frage, "answer": None, "confirmed": False},
        ]
        assert daten["confirmed_claims"] == []
        for rolle in (PRUEFER_TEXT, SCHREIBER_TEXT):
            assert JA not in _uebergabe(anwender, rolle)
    assert anwender.stand(alt) == vorher


def test_im_paket_steht_kein_pfad_eines_nutzers():
    dateien = [
        p for ordner in ("bewerbung", "bewerbung_ops", "templates")
        for p in (WURZEL / ordner).rglob("*")
        if p.is_file() and p.suffix != ".pyc"
    ]

    assert dateien
    assert absolute_pfade([*dateien, WURZEL / "bewerbung.toml"], WURZEL) == []
