"""Befehl ``uebernehmen`` als eigener Prozess mit erfundenem Datenordner."""

import json
import re
from datetime import date

import pytest
from ablage_hilfen import ZITAT, Ablage, antwort, dokumente, git_ordner
from doku_hilfen import WURZEL
from objekt_hilfen import ablegen, mit_sqlite3
from test_object_index import GEHEIM, PROJEKT, _zahlen

from bewerbung_ops.project_git import head

ENTWURF = {
    "text": "Er entwarf den Ablauf selbst.", "projekt": "kiesel",
    "quelle": "/references/kiesel/docs/a.md:3-4", "zitat": ZITAT,
    "umfang": "grundentwurf",
}
UMBRUCH = {
    "text": "Er plant in Schritten.", "projekt": "Moos",
    "quelle": "/references/gespraeche/lauf.jsonl:2", "zitat": "Erst planen, dann bauen.",
    "umfang": "wiederkehrende_rolle",
}
ZAHL = {"text": "Er betreut 40 Server.", "projekt": "Moos", "quelle": "Gespräch im Mai"}
EIGEN = {"text": "Er spricht Dänisch."}
EINGANG = {
    "confirmed/0001.yaml": [EIGEN, ENTWURF],
    "angaben/0001.yaml": [ENTWURF, UMBRUCH, ZAHL],
    "angaben/0001-antwort.yaml": {"confirmed": [1], "rejected": [3]},
    "antworten/0001.yaml": [
        antwort("Ich mag Steine."),
        antwort("roh", wording="Steine begeistern mich.", title=None),
    ],
}


def _heute():
    return date.today().isoformat()  # noqa: DTZ011


@pytest.fixture
def ablage(tmp_path):
    zeile = json.dumps({"text": "Regel: Erst planen,\ndann bauen."})
    return Ablage(
        tmp_path / "kiesel", EINGANG, [PROJEKT],
        kiesel=git_ordner(tmp_path / "repos/kiesel", {"docs/a.md": f"a\n\n{ZITAT}\n"}),
        transkripte=dokumente(
            tmp_path / "gespraeche", {"lauf.jsonl": f'{{"a": 1}}\n{zeile}\n'},
        ),
    )


def _status(ablage):
    return {a["text"]: a["status"] for a in ablage.objekte("aussage").values()}


def test_eingang_wird_zu_gueltigen_aussagen_mit_quelle(ablage):
    vorher = ablage.stand()

    ausgabe = ablage.gut("uebernehmen")

    assert _status(ablage) == {
        EIGEN["text"]: "bestaetigt", ENTWURF["text"]: "bestaetigt",
        UMBRUCH["text"]: "offen", ZAHL["text"]: "abgelehnt",
        "Ich mag Steine.": "offen", "Steine begeistern mich.": "offen",
    }
    assert all(a["quellen"] for a in ablage.objekte("aussage").values())
    assert "Neue Aussagen: 6 (offen 3, bestätigt 2, abgelehnt 1)" in ausgabe
    assert not any(text in ausgabe for text in _status(ablage))
    assert _zahlen(ablage.rufe("objekte"))["aussage"] == 6
    ablage.gut("objekte")
    # Der Eingang bleibt, wie er war; dazu kommt keine Datei.
    del vorher["bewerbung.sqlite"], (nachher := ablage.stand())["bewerbung.sqlite"]
    assert nachher == vorher


def test_felder_der_aussage_und_ihrer_quellen(ablage, tmp_path):
    ablage.gut("uebernehmen")

    entwurf = ablage.aussage(ENTWURF["text"])
    assert (entwurf["umfang"], entwurf["projekt"]) == ("grundentwurf", "projekt:kiesel")
    # Derselbe Eintrag in confirmed/ und angaben/ ist eine Quelle.
    (quelle,) = ablage.quellen(ENTWURF["text"])
    commit, _tag = head(tmp_path / "repos/kiesel")
    assert quelle == {
        "art": "quelle", "id": quelle["id"], "typ": "projekt",
        "titel": "Fundstelle in kiesel", "ordner": "kiesel",
        "fundstelle": "docs/a.md:3-4", "zitat": ZITAT, "projekt": "projekt:kiesel",
        "gefunden": _heute(), "commit": commit,
    }
    (umbruch,) = ablage.quellen(UMBRUCH["text"])
    assert umbruch == {
        "art": "quelle", "id": umbruch["id"], "typ": "dokument",
        "titel": "Fundstelle in transkripte zu Moos", "ordner": "transkripte",
        "fundstelle": "lauf.jsonl:2", "zitat": UMBRUCH["zitat"], "gefunden": _heute(),
    }
    assert "projekt" not in ablage.aussage(UMBRUCH["text"])
    (frei,) = ablage.quellen(ZAHL["text"])
    assert (frei["typ"], frei["fundstelle"]) == ("aeusserung", ZAHL["quelle"])
    assert not {"ordner", "gefunden"} & set(frei)
    (eigen,) = ablage.quellen(EIGEN["text"])
    assert (eigen["typ"], eigen["fundstelle"]) == ("aeusserung", "confirmed/0001.yaml")
    (vorab,) = ablage.quellen("Ich mag Steine.")
    assert vorab == {
        "art": "quelle", "id": vorab["id"], "typ": "aeusserung",
        "titel": "Erste Bewerbung", "frage": "Warum diese Stelle?",
        "fundstelle": "antworten/0001.yaml",
    }


def test_gleicher_text_aus_mehreren_dateien_ist_eine_aussage(ablage):
    ablage.lege("antworten/0002.yaml", [antwort("Er  spricht\nDänisch.")])

    ablage.gut("uebernehmen")

    assert [q["fundstelle"] for q in ablage.quellen(EIGEN["text"])] == [
        "confirmed/0001.yaml", "antworten/0002.yaml",
    ]


def test_zweiter_aufruf_aendert_nichts(ablage):
    ablage.gut("uebernehmen")
    vorher = ablage.stand()

    ausgabe = ablage.gut("uebernehmen")

    assert "Neue Aussagen: 0 " in ausgabe
    assert ablage.stand() == vorher


def test_neue_angaben_kommen_dazu_beurteilte_bleiben(ablage):
    ablage.gut("uebernehmen")
    for text, option in ((ZAHL["text"], "--bestaetigt"), (EIGEN["text"], "--abgelehnt")):
        ablage.gut("urteil", ablage.aussage(text)["id"], option, "--grund", "Geprüft.")
    vorher = ablage.objekte("aussage")
    ablage.lege("angaben/0002.yaml", [{"text": "Er leitet Schulungen."}, ZAHL, EIGEN])

    ausgabe = ablage.gut("uebernehmen")

    assert "Neue Aussagen: 1 (offen 1, " in ausgabe
    assert _status(ablage)["Er leitet Schulungen."] == "offen"
    nachher = ablage.objekte("aussage")
    assert {k: nachher[k] for k in vorher} == vorher


def test_offene_aussage_wird_durch_confirmed_bestaetigt(ablage):
    ablage.gut("uebernehmen")
    (alte,) = ablage.quellen(UMBRUCH["text"])
    # Ein früherer Fund: Tag und Commit gehören nicht zur Kennung der Quelle.
    ablegen(ablage.daten, {**alte, "gefunden": "2026-01-02"})
    ablage.lege("confirmed/untersuchung-0001.yaml", [UMBRUCH])
    ablage.lege("confirmed/lauf.yaml", [{"text": "Ich mag Steine."}])

    ausgabe = ablage.gut("uebernehmen")

    assert "Vorhandene, jetzt bestätigt: 2\n" in ausgabe
    assert _status(ablage)[UMBRUCH["text"]] == "bestaetigt"
    assert ablage.quellen(UMBRUCH["text"]) == [{**alte, "gefunden": "2026-01-02"}]
    assert _status(ablage)["Ich mag Steine."] == "bestaetigt"
    assert [q["fundstelle"] for q in ablage.quellen("Ich mag Steine.")] == [
        "antworten/0001.yaml", "confirmed/lauf.yaml",
    ]


def test_spaeter_abgelehnte_nummer_ist_danach_abgelehnt(ablage):
    (ablage.daten / "angaben/0001-antwort.yaml").unlink()
    ablage.gut("uebernehmen")
    assert _status(ablage)[ZAHL["text"]] == "offen"
    ablage.lege("angaben/0001-antwort.yaml", {"confirmed": [1, 2], "rejected": [3]})

    ausgabe = ablage.gut("uebernehmen")

    assert _status(ablage)[ZAHL["text"]] == "abgelehnt"
    assert "Vorhandene, jetzt abgelehnt: 1\n" in ausgabe


@pytest.mark.parametrize("vorher_uebernommen", [False, True])
def test_bestaetigt_und_abgelehnt_gilt_abgelehnt(ablage, vorher_uebernommen):
    if vorher_uebernommen:
        ablage.gut("uebernehmen")
    ablage.lege("angaben/0002.yaml", [EIGEN])
    ablage.lege("angaben/0002-antwort.yaml", {"confirmed": [], "rejected": [1]})

    ausgabe = ablage.gut("uebernehmen")

    assert _status(ablage)[EIGEN["text"]] == "abgelehnt"
    kennung = ablage.aussage(EIGEN["text"])["id"]
    assert (
        f"Widerspruch: aussage:{kennung}: bestätigt in confirmed/0001.yaml, "
        "abgelehnt in angaben/0002-antwort.yaml; es gilt abgelehnt\n"
    ) in ausgabe
    assert "Widersprüchlich: 1\n" in ausgabe
    assert EIGEN["text"] not in ausgabe

    ablage.gut("urteil", kennung, "--bestaetigt", "--grund", "Stimmt doch.")

    assert "Widersprüchlich: 0\n" in ablage.gut("uebernehmen")
    assert _status(ablage)[EIGEN["text"]] == "bestaetigt"


def test_vorhandene_aussage_mit_eigener_kennung_zaehlt_ueber_den_text(ablage):
    steine = {
        "art": "aussage", "id": "steine", "text": "Ich mag\nSteine.", "status": "offen",
    }
    ablegen(ablage.daten, steine)

    ablage.gut("uebernehmen")

    assert ablage.objekte("aussage")["steine"] == steine
    assert "Ich mag Steine." not in _status(ablage)


@pytest.mark.parametrize(("quelle", "ordner"), [
    ("/references/kiesel/docs/a.md", "kiesel"),
    ("/references/kiesel/docs/a.md Zeilen 3-4", None),
    ("/references/kiesel/../kiesel/docs/a.md", None),
    ("/references/fremd/docs/a.md", None),
    ("/references/kiesel", None),
    ("docs/a.md:3", None),
])
def test_nur_die_form_unter_references_nennt_einen_ordner(ablage, quelle, ordner):
    ablage.lege("confirmed/0001.yaml", [{**ENTWURF, "quelle": quelle}])
    ablage.lege("angaben/0001.yaml", [EIGEN])
    (ablage.daten / "angaben/0001-antwort.yaml").unlink()

    ablage.gut("uebernehmen")

    (gespeichert,) = ablage.quellen(ENTWURF["text"])
    assert gespeichert.get("ordner") == ordner
    assert ("gefunden" in gespeichert) is (ordner is not None)
    if ordner is None:
        assert (gespeichert["typ"], gespeichert["fundstelle"]) == ("aeusserung", quelle)


def test_doppelter_ordnername_nennt_keinen_ordner(tmp_path):
    ablage = Ablage(
        tmp_path / "daten", {"confirmed/a.yaml": [ENTWURF]},
        eins=dokumente(tmp_path / "eins/kiesel", {"a.md": ZITAT}),
        zwei=dokumente(tmp_path / "zwei/kiesel", {"a.md": ZITAT}),
    )

    ablage.gut("uebernehmen")

    (quelle,) = ablage.quellen(ENTWURF["text"])
    assert quelle["fundstelle"] == ENTWURF["quelle"]
    assert "ordner" not in quelle


def test_zitat_steht_nicht_an_der_fundstelle(ablage):
    ablage.lege("confirmed/0001.yaml", [{**ENTWURF, "zitat": "Nie gesagt."}])

    ausgabe = ablage.gut("uebernehmen")

    quelle = ablage.quellen(ENTWURF["text"])[0]
    assert quelle["ordner"] == "kiesel"
    assert not {"gefunden", "commit"} & set(quelle)
    assert "Zitat nicht geprüft" not in ausgabe


@pytest.mark.parametrize(("quelle", "grund"), [
    ("/references/kiesel/weg.md", "git cat-file endet mit Exitcode"),
    ("/references/fehlt/a.md", "Ordner fehlt: "),
])
def test_nicht_lesbare_quelle_steht_mit_kennung_in_der_ausgabe(tmp_path, quelle, grund):
    ablage = Ablage(
        tmp_path / "daten", {"confirmed/a.yaml": [{**ENTWURF, "quelle": quelle}]},
        kiesel=git_ordner(tmp_path / "kiesel", {"a.md": ZITAT}),
        fehlt=tmp_path / "fehlt",
    )

    ausgabe = ablage.gut("uebernehmen")

    (gespeichert,) = ablage.quellen(ENTWURF["text"])
    assert "gefunden" not in gespeichert
    kennung = ablage.aussage(ENTWURF["text"])["id"]
    assert re.search(
        rf"^Zitat nicht geprüft: aussage:{kennung}: quelle:{gespeichert['id']}: {grund}",
        ausgabe, re.MULTILINE,
    )


@pytest.mark.parametrize(("datei", "inhalt", "meldung"), [
    ("confirmed/z.yaml", [{"text": "a", "rolle": GEHEIM}],
     "confirmed/z.yaml: confirmed.0.rolle: unbekanntes Feld"),
    ("angaben/0002.yaml", [{"projekt": GEHEIM}],
     "angaben/0002.yaml: angaben.0.text: fehlt"),
    ("antworten/z.yaml", [{**antwort("a"), "kind": GEHEIM}],
     "antworten/z.yaml: antworten.0.kind: eines von"),
    ("angaben/0001-antwort.yaml", {"confirmed": [], "rejected": [GEHEIM]},
     "angaben/0001-antwort.yaml: rejected.0: ganze Zahl"),
    ("angaben/0001-antwort.yaml", {"rejected": [1]},
     "angaben/0001-antwort.yaml: confirmed: fehlt"),
    ("angaben/0001-antwort.yaml", {"confirmed": [], "rejected": [1, 4]},
     "angaben/0001-antwort.yaml: rejected.1: diese Nummer gibt es nicht"),
    ("angaben/0007-antwort.yaml", {"confirmed": [], "rejected": []},
     "angaben/0007-antwort.yaml: angaben/0007.yaml fehlt"),
    ("confirmed/z.yaml", f"- [{GEHEIM}", "confirmed/z.yaml ist kein gültiges YAML"),
])
def test_ungueltige_datei_nennt_feldpfad_und_schreibt_nichts(
        ablage, datei, inhalt, meldung):
    ablage.lege(datei, inhalt)
    vorher = ablage.stand()

    ergebnis = ablage.rufe("uebernehmen")

    assert ergebnis.returncode == 1
    assert ergebnis.stderr.startswith(f"Fehler: {meldung}")
    assert "nichts geschrieben" in ergebnis.stderr
    assert ablage.stand() == vorher


def test_zweiter_datenordner_ohne_aenderung_am_paket(ablage, tmp_path):
    notiz = {"text": "Er pflegt Moos.", "quelle": "/references/notizen/m.yaml",
             "zitat": "Moos braucht Schatten"}
    code = {"text": "Er baut Pumpen.", "quelle": "/references/pumpe/README.md:1",
            "zitat": "Pumpe"}
    zweiter = Ablage(
        tmp_path / "moos", {"confirmed/a.yaml": [notiz], "angaben/0001.yaml": [code]},
        garten=dokumente(
            tmp_path / "notizen", {"m.yaml": 'a: "Moos braucht\\nSchatten"\n'}),
        pumpe=git_ordner(tmp_path / "pumpe", {"README.md": "Pumpe\n"}),
    )

    zweiter.gut("uebernehmen")
    ablage.gut("uebernehmen")

    assert _status(zweiter) == {notiz["text"]: "bestaetigt", code["text"]: "offen"}
    for text, name in ((notiz["text"], "garten"), (code["text"], "pumpe")):
        (quelle,) = zweiter.quellen(text)
        assert (quelle["ordner"], quelle["gefunden"]) == (name, _heute())
    assert not _status(zweiter).keys() & _status(ablage).keys()


def test_leerer_datenordner(tmp_path):
    leer = Ablage(tmp_path / "leer", {})

    assert "Neue Aussagen: 0 " in leer.gut("uebernehmen")
    assert leer.stand() == {}


def test_paket_nennt_keinen_pfad_eines_nutzers():
    pfade = [p for ordner in ("bewerbung", "bewerbung_ops")
             for p in (WURZEL / ordner).rglob("*.py")]
    assert pfade
    for pfad in pfade:
        assert not re.search(r"/(?:Users|home)/\w", pfad.read_text("utf-8")), pfad


def test_abbruch_beim_schreiben_laesst_keinen_verweis_ins_leere(ablage):
    # Die Datenbank scheitert nach der ersten geschriebenen Aussage.
    mit_sqlite3(ablage.daten, """
        CREATE TRIGGER abbruch BEFORE INSERT ON aussage
        WHEN (SELECT count(*) FROM aussage) = 1
        BEGIN SELECT RAISE(ABORT, 'Platte voll'); END
    """)
    vorher = ablage.stand()

    ergebnis = ablage.rufe("uebernehmen")

    assert ergebnis.returncode == 1
    assert "Platte voll; nichts geschrieben" in ergebnis.stderr
    assert ablage.stand() == vorher
    assert ablage.objekte("aussage") == ablage.objekte("quelle") == {}
    mit_sqlite3(ablage.daten, "DROP TRIGGER abbruch")
    assert "Neue Aussagen: 6 " in ablage.gut("uebernehmen")
    ablage.gut("objekte")


def test_verweis_ins_leere_einer_vorhandenen_aussage_haelt(ablage):
    ablage.gut("uebernehmen")
    kennung = ablage.aussage(UMBRUCH["text"])["id"]
    mit_sqlite3(
        ablage.daten, "UPDATE aussage SET projekt = 'weg' WHERE id = ?", kennung,
    )
    ablage.lege("confirmed/neu.yaml", [{"text": "Er malt."}, UMBRUCH])
    vorher = ablage.stand()

    ergebnis = ablage.rufe("uebernehmen")

    assert ergebnis.returncode == 1
    assert ergebnis.stderr == (
        f"Fehler: aussage:{kennung}: projekt: Verweis ins Leere; nichts geschrieben\n"
    )
    assert ablage.stand() == vorher
