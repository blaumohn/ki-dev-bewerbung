"""Läufe der echten bewerbung.toml; nur die Rollen sind mocks."""

import json
import os
import re
import shlex
import shutil
import subprocess
import sys
from dataclasses import dataclass
from datetime import date
from pathlib import Path

import pytest
import tomllib
import yaml

from bewerbung_ops.anschreiben import (
    bausteine_einsetzen,
    plaetze,
    zusammensetzen,
)
from bewerbung_ops.anschreiben import plaetze as plaetze_von
from bewerbung_ops.pruefung import hinweise_loeschen, hinweise_merken

WURZEL = Path(__file__).resolve().parent.parent
ABLAUF = WURZEL / "bewerbung.toml"
BEISPIELE = WURZEL / "beispiele"
EINGABEDATEIEN = ["stelle.md", "lebenslauf.yaml", "anschreiben.md"]
KONTAKT = yaml.safe_load(
    (BEISPIELE / "kontakt.yaml").read_text("utf-8")
)
BOGEN = (BEISPIELE / "fall" / "anschreiben.md").read_text("utf-8")
BOEGEN = {"anschreiben": BOGEN}
PLATZHALTER = re.findall(r"\{\{kontakt\.[^{}]*\}\}", BOGEN)
VORLAGEN = WURZEL / "templates" / "bewerbung"
ROLLENTEXT = (VORLAGEN / "auswahl.txt").read_text("utf-8")
SCHREIBER_TEXT = (VORLAGEN / "schreiber.txt").read_text("utf-8")
PRUEFER_TEXT = (VORLAGEN / "pruefer.txt").read_text("utf-8")
KORREKTUR_TEXT = (VORLAGEN / "korrektur.txt").read_text("utf-8")


def _pruefung(*befunde):
    return {"event": "done", "befunde": list(befunde)}


OHNE_BEFUND = _pruefung()
LEBENSLAUF = yaml.safe_load(
    (BEISPIELE / "fall" / "lebenslauf.yaml").read_text("utf-8")
)
PLATZ = "lebenslauf:motivation"
STATIONEN = "lebenslauf:berufserfahrung"
PUNKTE = "lebenslauf:berufserfahrung.0.stellen.0.punkte"


@dataclass
class Fall:
    """Fallordner, Vorgang und Umgebung eines Testlaufs."""

    ordner: Path
    laeufe: Path
    bead: str
    env: dict

    @property
    def ausgabe(self):
        return self.ordner / "ausgabe"

    @property
    def laufordner(self):
        return self.laeufe / "lauf"

    def rufe(self, *argumente, ordner=None):
        """``ki-dev -f bewerbung.toml``, sonst im Fallordner; liefert
        Status und Verbrauch."""
        ergebnis = _befehl(
            ["ki-dev", "-f", str(ABLAUF), *argumente,
             "--runs-dir", str(self.laeufe)],
            self.env, ordner or self.ordner,
        )
        return json.loads(ergebnis.stdout)

    def starte(self, *antworten, schreiber=None, pruefer=(OHNE_BEFUND,),
               korrektor=(), ordner=None):
        """Lauf mit den Antworten von Auswahl, Schreiber, Prüfer und
        Korrektor.

        Eine Antwort aus ``_antwort`` trägt die Plätze ihres Briefs mit;
        ohne ``schreiber`` füllt der Schreiber jedes Mal die Plätze der
        letzten Antwort mit Bogen.
        """
        profil = self.laeufe.parent / "profil.toml"
        auswahl = [_nur_auswahl(a) for a in antworten]
        if schreiber is None:
            mit_bogen = [
                a for a in antworten
                if isinstance(a.get("anschreiben"), dict)
                and a["anschreiben"].get("bogen") is not None
            ]
            schreiber = [
                _brief(mit_bogen[-1]["anschreiben"].get("plaetze", {}))
            ] * len(antworten) if mit_bogen else []
        rollen = {
            "auswaehler": auswahl, "schreiber": schreiber,
            "pruefer": pruefer, "korrektor": korrektor,
        }
        profil.write_text(_profil(self.ordner, rollen), "utf-8")
        return self.rufe(
            "start", self.bead, "--profile", str(profil),
            "--run-id", "lauf", ordner=ordner,
        )

    def antworte(self, ereignis):
        return self.rufe(
            "resume", "lauf", "--answer", json.dumps({"event": ereignis})
        )

    def uebergaben(self, rollentext=ROLLENTEXT):
        """Übergaben an eine Rolle in der Reihenfolge des Laufs."""
        ordner = self.laufordner / "handoffs" / "turns"
        texte = [
            p.read_text("utf-8") for p in sorted(ordner.rglob("*"))
            if p.is_file()
        ]
        return [t for t in texte if t.startswith(rollentext.rstrip())]


def _befehl(argv, env, ordner):
    ergebnis = subprocess.run(
        argv, cwd=ordner, env=env, capture_output=True, text=True,
        check=False, timeout=120,
    )
    assert ergebnis.returncode == 0, ergebnis.stderr + ergebnis.stdout
    return ergebnis


def _profil(ordner, rollen):
    def text(wert):
        # JSON-Text ist auch ein gültiger TOML-Text.
        return json.dumps(wert, ensure_ascii=False)

    zeilen = [
        f"workdir = {text(str(ordner))}",
        'access_profile = "write"',
        "[finalization]",
        f"target_workdir = {text(str(ordner))}",
        'target_ref = "refs/heads/main"',
        'commit_message = "Test"',
        # Eine Runde kostet bis zu drei Aufrufe der KI.
        "[limits]",
        "max_agent_calls = 40",
    ]
    for rolle, antworten in rollen.items():
        zeilen += [
            f"[{rolle}]",
            'executor = "mock"',
            f"answers = {text([json.dumps(a) for a in antworten])}",
        ]
    return "\n".join([*zeilen, ""])


def _fall_anlegen(tmp_path, *zusatz):
    """Arbeitsordner mit den Beispieldaten; ``zusatz`` geht an init."""
    ordner, laeufe = tmp_path / "fall", tmp_path / "laeufe"
    env = {
        name: wert for name, wert in os.environ.items()
        if not name.startswith(("BEADS_", "BD_", "GIT_"))
    }
    for rolle in ("AUTHOR", "COMMITTER"):
        env[f"GIT_{rolle}_NAME"] = "Test"
        env[f"GIT_{rolle}_EMAIL"] = "test@example.org"
    # Die Kontaktdatei liegt bewusst daneben: Der Lauf darf sie nicht
    # lesen, obwohl er es könnte.
    dateien = [
        *(BEISPIELE / "fall" / n for n in EINGABEDATEIEN),
        BEISPIELE / "kontakt.yaml",
    ]
    kopien = [teil for d in dateien for teil in ("--copy", str(d))]
    angelegt = _befehl(
        ["ki-dev", "workdir", "init", str(ordner),
         "--bead-title", "Bewerbung", *kopien, *zusatz],
        env, tmp_path,
    )
    bead = re.search(r"Vorgang: (\S+)", angelegt.stdout)[1]
    _befehl(
        ["bd", "update", bead, "--description", "Erfundene Bewerbung."],
        env, ordner,
    )
    return Fall(ordner, laeufe, bead, env)


@pytest.fixture
def fall(tmp_path):
    # Der Aufbau der Karriere-Vorlage mit Verweisen je Ebene braucht
    # etwas mehr als die Vorgabe der Übergabegrenze (5000).
    return _fall_anlegen(tmp_path, "--handoff-max-chars", "8000")


@pytest.fixture
def mehrere(tmp_path):
    """Fallordner mit dem Ordner lebenslauf/ statt lebenslauf.yaml."""
    # Zwei Fassungen brauchen mehr als die Vorgabe der Übergabegrenze.
    fall = _fall_anlegen(tmp_path, "--handoff-max-chars", "20000")
    for name in ("lebenslauf.yaml", "anschreiben.md"):
        (fall.ordner / name).unlink()
    for name in ("lebenslauf", "anschreiben"):
        shutil.copytree(MEHRERE / name, fall.ordner / name)
    shutil.copyfile(MEHRERE / "stelle.md", fall.ordner / "stelle.md")
    _eingabe_schreiben(fall.ordner)
    return fall


def _antwort(text="Entwurf.", wert=5, beleg="lebenslauf:kenntnisse.0.wert",
             anschreiben=None, auswahl=None, frei=None, basis="lebenslauf"):
    if anschreiben is None:
        anschreiben = {
            "bogen": "anschreiben",
            "plaetze": {platz: text for platz in plaetze(BOGEN)},
        }
    aussage = {
        "text": text, "beleg": beleg, "wert": wert, "anforderung": "Python",
    }
    return {
        "event": "done",
        "vorschlag": {"aussagen": [aussage]},
        "anschreiben": anschreiben,
        "lebenslauf": {
            "basis": basis,
            "auswahl": auswahl or {},
            "frei": {PLATZ: "Freier Text."} if frei is None else frei,
        },
    }


def _nur_auswahl(antwort):
    """Die Antwort der Auswahl: ``anschreiben`` wird zu ``bogen``."""
    if not isinstance(antwort.get("anschreiben"), dict):
        return antwort
    auswahl = {k: v for k, v in antwort.items() if k != "anschreiben"}
    return {**auswahl, "bogen": antwort["anschreiben"].get("bogen")}


# Die E-Mail jeder gemockten Antwort des Schreibers, wenn ein Test sie
# nicht selbst wählt: ausgeschlossen mit einer Fundstelle, die wörtlich
# in beiden Beispielstellen steht. So bleibt ausgabe/ wie zuvor.
OHNE_EMAIL = {
    "kanal": "ausgeschlossen", "fundstelle": "in Python weiterentwickeln",
    "an": None, "kennzahl": None, "stellentitel": None, "betreff": None,
    "text": None,
}


def _brief(plaetze=None, text="Text.", email=None):
    if plaetze is None:
        plaetze = dict.fromkeys(plaetze_von(BOGEN), text)
    return {
        "event": "done", "plaetze": plaetze,
        "email": OHNE_EMAIL if email is None else email,
    }


def _text(antwort, boegen=None):
    """Das Anschreiben, wie das Programm es aus der Antwort baut."""
    return zusammensetzen(boegen or BOEGEN, antwort["anschreiben"])


def _mit_plaetzen(**geaendert):
    """Antwort mit dem Bogen des Beispiels; ``None`` entfernt den Platz."""
    gefuellt = {platz: "Text." for platz in plaetze(BOGEN)}
    gefuellt.update(geaendert)
    gefuellt = {k: v for k, v in gefuellt.items() if v is not None}
    return _antwort(
        anschreiben={"bogen": "anschreiben", "plaetze": gefuellt}
    )


def _ohne_bogen():
    return _antwort(anschreiben={"bogen": None, "plaetze": {}})


def _bogen(name):
    antwort = _mit_plaetzen()
    antwort["anschreiben"]["bogen"] = name
    return antwort


def _abgelegt(fall):
    vorschlag = (fall.ausgabe / "vorschlag.yaml").read_text("utf-8")
    anschreiben = (fall.ausgabe / "anschreiben.md").read_text("utf-8")
    return yaml.safe_load(vorschlag), anschreiben


def _fassung(fall):
    datei = fall.ausgabe / "lebenslauf.yaml"
    return yaml.safe_load(datei.read_text("utf-8"))


def _ohne_verweise(wert):
    """Anzeige mit Verweisen zurück in Listen; Verweise je Liste."""
    if not isinstance(wert, dict):
        return wert
    werte = [_ohne_verweise(v) for v in wert.values()]
    if any(re.match(r"[\w-]+:", str(k)) for k in wert):
        return werte
    return dict(zip(wert, werte, strict=True))


def _element_verweise(wert, weg):
    if isinstance(wert, dict):
        teile, ist_liste = wert.items(), False
    elif isinstance(wert, list):
        teile, ist_liste = enumerate(wert), True
    else:
        return []
    ergebnis = []
    for teil, inhalt in teile:
        verweis = f"{weg}{teil}"
        ergebnis += [verweis] if ist_liste else []
        ergebnis += _element_verweise(inhalt, f"{verweis}.")
    return ergebnis


def _ereignisse(fall):
    datei = fall.laufordner / "events.jsonl"
    return [json.loads(z) for z in datei.read_text("utf-8").splitlines()]


def _gefundene_kontaktwerte(*ordner):
    dateien = [
        p for o in ordner for p in o.rglob("*") if p.is_file()
    ]
    assert dateien
    return [
        (pfad, wert)
        for pfad in dateien
        for wert in KONTAKT.values()
        if wert.encode() in pfad.read_bytes()
    ]


def test_lauf_haelt_zur_freigabe_mit_abgelegtem_ergebnis(fall):
    antwort = _antwort()

    status = fall.starte(antwort)

    assert (status["status"], status["state"]) == (
        "awaiting_input", "freigabe",
    )
    vorschlag, anschreiben = _abgelegt(fall)
    assert vorschlag == antwort["vorschlag"]
    assert anschreiben == _text(antwort)
    assert "{{kontakt.telefon}}" in PLATZHALTER
    assert re.findall(r"\{\{[^{}]*\}\}", anschreiben) == PLATZHALTER


@pytest.mark.parametrize("ereignis", ["freigeben", "ablehnen"])
def test_antwort_beendet_den_lauf(fall, ereignis):
    antwort = _antwort()
    fall.starte(antwort)

    status = fall.antworte(ereignis)

    assert status["state"] == "finished"
    assert _abgelegt(fall)[0] == antwort["vorschlag"]
    assert _gefundene_kontaktwerte(fall.laufordner, fall.ausgabe) == []


@pytest.mark.parametrize(
    ("schlecht", "befund"),
    [
        (_antwort(beleg="lebenslauf:kenntnisse.0.jahre_java"),
         "lebenslauf:kenntnisse.0.jahre_java fehlt"),
        (_antwort(wert=7), "nicht 7"),
    ],
    ids=["beleg-fehlt", "wert-falsch"],
)
def test_korrektur_geht_mit_befund_zur_auswahl(fall, schlecht, befund):
    gut = _antwort("Zweiter Entwurf.")

    status = fall.starte(schlecht, gut)

    assert status["state"] == "freigabe"
    assert _abgelegt(fall) == (gut["vorschlag"], _text(gut))
    erste, zweite = fall.uebergaben()
    assert befund not in erste
    assert befund in zweite
    # Nur der zweite Entwurf kam zum Prüfer.
    (pruefung,) = fall.uebergaben(PRUEFER_TEXT)
    assert "Zweiter Entwurf." in pruefung
    assert _gefundene_kontaktwerte(fall.laufordner, fall.ausgabe) == []


@pytest.mark.parametrize(
    "schlecht",
    [_antwort(wert=7), _bogen("fehlt")],
    ids=["wert-falsch", "unbekannter-bogen"],
)
def test_bei_korrektur_schreibt_die_ablage_nichts(fall, schlecht):
    # Ohne zweite Antwort hält der mock-Executor im Zustand auswahl.
    status = fall.starte(schlecht)

    assert status["state"] == "auswahl"
    assert not fall.ausgabe.exists()
    assert fall.uebergaben(PRUEFER_TEXT) == []


def _liste_als_wert():
    # Der Wert gleicht dem Eintrag; nur die Listenform ist unzulässig.
    return _antwort(
        beleg="lebenslauf:kenntnisse.0.tags", wert=["PostgreSQL", "SQLite"]
    )


def test_liste_als_wert_wird_nicht_abgelegt(fall):
    status = fall.starte(_liste_als_wert())

    assert status["state"] == "auswahl"
    assert not fall.ausgabe.exists()
    abgelehnt = [
        zeile for zeile in _ereignisse(fall)
        if zeile["event"] == "protocol_error"
    ]
    assert "wert" in abgelehnt[0]["reason"]


def test_listenelement_ist_als_wert_belegbar(fall):
    element = _antwort(
        beleg="lebenslauf:kenntnisse.0.tags.0", wert="PostgreSQL"
    )

    status = fall.starte(_liste_als_wert(), element)

    assert status["state"] == "freigabe"
    assert _abgelegt(fall)[0] == element["vorschlag"]


@pytest.mark.parametrize("name", EINGABEDATEIEN)
def test_fehlende_eingabe_haelt_vor_dem_ersten_aufruf(fall, name):
    (fall.ordner / name).unlink()

    status = fall.starte(_antwort())

    assert (status["status"], status["state"]) == ("stopped", "einlesen")
    assert name in json.dumps(status)
    assert fall.uebergaben() == []


def test_ungueltiges_yaml_haelt_mit_dateinamen(fall):
    (fall.ordner / "lebenslauf.yaml").write_text("a: [offen", "utf-8")

    status = fall.starte(_antwort())

    assert status["status"] == "stopped"
    assert "lebenslauf.yaml" in json.dumps(status)


def test_nicht_darstellbarer_wert_haelt_mit_dateinamen(fall):
    (fall.ordner / "lebenslauf.yaml").write_text("a: .nan", "utf-8")

    status = fall.starte(_antwort())

    assert status["status"] == "stopped"
    assert "lebenslauf.yaml" in json.dumps(status)


def test_mehrdeutiger_verweis_haelt_beim_einlesen(fall):
    daten = fall.ordner / "lebenslauf.yaml"
    # Das Beispiel aus dem README.
    daten.write_text("{a: {b: [x]}, a.b: [y]}", "utf-8")

    status = fall.starte(_antwort())

    assert (status["status"], status["state"]) == ("stopped", "einlesen")
    assert "lebenslauf.yaml" in json.dumps(status)
    assert "lebenslauf:a.b " in json.dumps(status)
    assert fall.uebergaben() == []


def test_datum_im_lebenslauf_ist_als_text_belegbar(fall):
    daten = fall.ordner / "lebenslauf.yaml"
    daten.write_text("abschluss: 2020-03-01\n", "utf-8")

    status = fall.starte(
        _antwort(beleg="lebenslauf:abschluss", wert="2020-03-01", frei={})
    )

    assert status["state"] == "freigabe"
    assert _fassung(fall) == {"abschluss": "2020-03-01"}


def test_uebergabe_enthaelt_nur_rollentext_und_falldaten(fall):
    fall.starte(_antwort(wert=7), _antwort())

    erste, zweite = fall.uebergaben()

    stelle = (BEISPIELE / "fall" / "stelle.md").read_text("utf-8")
    rest = erste.removeprefix(ROLLENTEXT.rstrip())
    vor_daten, _, daten_und_vorlage = rest.partition("## Lebenslauf-Daten")
    daten, _, vorlage = daten_und_vorlage.partition("## Anschreiben-Bögen")
    assert vor_daten.strip() == f"## Stelle\n\n{stelle.strip()}"
    # Zurückgewandelt die Quelle: kein Wert fehlt oder steht doppelt.
    assert _ohne_verweise(yaml.safe_load(daten)) == LEBENSLAUF
    verweise = re.findall(r"^ *(lebenslauf:[^:]+):", daten, re.MULTILINE)
    assert verweise == _element_verweise(LEBENSLAUF, "lebenslauf:")
    assert "lebenslauf:berufserfahrung.1.stellen.0.punkte.0" in verweise
    assert vorlage.strip() == f"### Bogen anschreiben\n\n{BOGEN.strip()}"
    befunde = zweite.removeprefix(erste.rstrip()).strip()
    assert re.fullmatch(
        r"## Befunde zur letzten Auswahl\n\n- [^\n]+", befunde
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
        "anschreiben.md", "lebenslauf.yaml", "vorschlag.yaml",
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
    readme = (WURZEL / "README.md").read_text("utf-8")
    freigabe = (VORLAGEN / "freigabe.txt").read_text("utf-8")

    assert "ausgabe/lebenslauf.yaml" in readme
    assert "**freier Platz**" in readme
    assert "ausgabe/lebenslauf.yaml" in freigabe



@pytest.mark.parametrize(
    "antwort",
    [
        {"event": ereignis, "befunde": befunde}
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





MEHRERE = BEISPIELE / "mehrere"
MEHRBOEGEN = {
    f"{p.parent.name}/{p.stem}": p.read_text("utf-8")
    for p in sorted((MEHRERE / "anschreiben").glob("*/*.md"))
}
BAUSTEINE = {
    sprache: {
        p.stem: p.read_text("utf-8")
        for p in sorted(
            (MEHRERE / "anschreiben" / sprache / "bausteine").glob("*.md")
        )
    }
    for sprache in ("de", "en")
}
FASSUNGEN = {
    p.stem: yaml.safe_load(p.read_text("utf-8"))
    for p in sorted((MEHRERE / "lebenslauf").glob("*.yaml"))
}
SPRACHEN = tomllib.loads(
    (BEISPIELE / "config.toml").read_text("utf-8")
)["sprachen"]
TITEL = "Bewerbung 0001"


def _eingabe_schreiben(ordner, titel=TITEL):
    """Wie der Startbefehl: Sprachen und Titel unter eingabe/."""
    eingabe = ordner / "eingabe"
    eingabe.mkdir(exist_ok=True)
    (eingabe / "sprachen.json").write_text(
        json.dumps(SPRACHEN, ensure_ascii=False), "utf-8"
    )
    if titel is not None:
        (eingabe / "bewerbung.json").write_text(
            json.dumps({"titel": titel}, ensure_ascii=False), "utf-8"
        )


def _heute(sprache):
    """Das Datum von heute, wie die Beispiel-Config es je Sprache will."""
    heute = date.today()  # noqa: DTZ011
    monat = SPRACHEN[sprache]["monate"][heute.month - 1]
    return {
        "de": f"{heute.day}. {monat} {heute.year}",
        "en": f"{heute.day} {monat} {heute.year}",
    }[sprache]


def _felder(text, sprache, titel=TITEL):
    return text.replace("{{bewerbung.datum}}", _heute(sprache)).replace(
        "{{bewerbung.titel}}", titel
    )


def _baustein(sprache, name):
    """Der Baustein, wie er nach der Ablage im Anschreiben steht."""
    return _felder(BAUSTEINE[sprache][name], sprache)


def _gemischt():
    return _antwort(
        beleg="test:berufserfahrung.1.unternehmen", wert="Prüfwerk GmbH", basis="web",
        auswahl={
            "web:berufserfahrung": ["web:berufserfahrung.0", "test:berufserfahrung.1"],
            "web:berufserfahrung.0.stellen.0.punkte": [
                "test:berufserfahrung.0.stellen.0.punkte.0",
                "web:berufserfahrung.0.stellen.0.punkte.0",
            ],
        },
        frei={"web:motivation": "Freier Text."},
        anschreiben={
            "bogen": "de/web",
            "plaetze": dict.fromkeys(plaetze(MEHRBOEGEN["de/web"]), "Text."),
        },
    )


def _mit_bausteinen(antwort):
    """Das Anschreiben aus Sprachordnern, wie die Ablage es baut."""
    sprache = antwort["anschreiben"]["bogen"].partition("/")[0]
    gebaut = _text(antwort, MEHRBOEGEN)
    return _felder(bausteine_einsetzen(gebaut, BAUSTEINE[sprache]), sprache)


def test_lauf_mit_mehreren_fassungen_mischt_beide_dateien(mehrere):
    fall = mehrere

    status = fall.starte(_gemischt())

    assert (status["status"], status["state"]) == (
        "awaiting_input", "freigabe",
    )
    web, test = FASSUNGEN["web"], FASSUNGEN["test"]
    station = web["berufserfahrung"][0]
    (stelle,) = station["stellen"]
    punkte = [
        test["berufserfahrung"][0]["stellen"][0]["punkte"][0],
        stelle["punkte"][0],
    ]
    assert _fassung(fall) == {
        **web,
        "motivation": "Freier Text.",
        "berufserfahrung": [
            {**station, "stellen": [{**stelle, "punkte": punkte}]},
            test["berufserfahrung"][1],
        ],
    }
    assert list(_fassung(fall)) == list(web)


def test_uebergabe_nennt_jede_datei_und_jeden_verweis(mehrere):
    fall = mehrere

    fall.starte(_gemischt())

    (uebergabe,) = fall.uebergaben()
    daten = uebergabe.partition("## Lebenslauf-Daten")[2]
    daten = daten.partition("## Anschreiben-Bögen")[0]
    abschnitte = re.split(r"^### (.*)$", daten, flags=re.MULTILINE)
    assert abschnitte[1::2] == [
        "Datei test.yaml, Vorsatz test:", "Datei web.yaml, Vorsatz web:",
    ]
    for name, text in zip(("test", "web"), abschnitte[2::2], strict=True):
        assert _ohne_verweise(yaml.safe_load(text)) == FASSUNGEN[name]
        verweise = re.findall(r"^ *(\w+:[^:\s]+):", text, re.MULTILINE)
        assert verweise == _element_verweise(FASSUNGEN[name], f"{name}:")


def _link(fall):
    ziel = fall.ordner / "lebenslauf" / "web.yaml"
    (fall.ordner / "lebenslauf" / "alt.yaml").symlink_to(ziel)


@pytest.mark.parametrize(
    ("aendern", "name"),
    [
        (lambda f: shutil.copyfile(
            BEISPIELE / "fall" / "lebenslauf.yaml",
            f.ordner / "lebenslauf.yaml",
        ), "lebenslauf.yaml"),
        (lambda f: [p.unlink() for p in (f.ordner / "lebenslauf").iterdir()],
         "lebenslauf/"),
        (lambda f: (f.ordner / "lebenslauf" / "web.yaml").rename(
            f.ordner / "lebenslauf" / "web.v2.yaml"
        ), "web.v2.yaml"),
        (_link, "alt.yaml"),
        (lambda f: (f.ordner / "lebenslauf" / "test.yaml").write_text(
            "a: [offen", "utf-8"
        ), "lebenslauf/test.yaml"),
        (lambda f: (f.ordner / "lebenslauf" / "test.yaml").write_text(
            "a: .nan", "utf-8"
        ), "lebenslauf/test.yaml"),
        (lambda f: (f.ordner / "lebenslauf" / "test.yaml").write_text(
            "{a: {b: [x]}, a.b: [y]}", "utf-8"
        ), "lebenslauf/test.yaml"),
    ],
    ids=["datei-und-ordner", "leer", "name", "link", "yaml", "json",
         "mehrdeutig"],
)
def test_falscher_ordner_haelt_vor_dem_ersten_aufruf(mehrere, aendern, name):
    fall = mehrere
    aendern(fall)

    status = fall.starte(_gemischt())

    assert (status["status"], status["state"]) == ("stopped", "einlesen")
    assert name in json.dumps(status, ensure_ascii=False)
    assert fall.uebergaben() == []


@pytest.mark.parametrize(
    ("aenderung", "verweis"),
    [
        ({"basis": "alt"}, "alt"),
        ({"auswahl": {"web:berufserfahrung.0.stellen.0.punkte": [
            "test:berufserfahrung.1.stellen.0.punkte.0"]}},
         "test:berufserfahrung.1.stellen.0.punkte.0"),
        ({"auswahl": {"web:kenntnisse": ["web:kenntnisse.0",
                                         "test:kenntnisse.0"]}},
         "test:kenntnisse.0"),
    ],
    ids=["grundlage", "andere-station", "doppelt"],
)
def test_befund_zur_mischung_geht_zur_auswahl(mehrere, aenderung, verweis):
    fall = mehrere
    schlecht = _gemischt()
    schlecht["lebenslauf"] = {**schlecht["lebenslauf"], **aenderung}

    status = fall.starte(schlecht, schlecht)

    assert status["state"] == "auswahl"
    assert not fall.ausgabe.exists()
    assert fall.uebergaben(PRUEFER_TEXT) == []
    erste, zweite, *_ = fall.uebergaben()
    befunde = zweite.removeprefix(erste.rstrip())
    assert f" {verweis} " in befunde


# Freigabe: aendern mit Hinweis

ERSTER = "Anschreiben kürzer, drei Absätze."
ZWEITER = "Bezug zur Stelle zuerst."


@pytest.fixture
def gross(tmp_path):
    """Nach einem Hinweis kommt die letzte Auswahl in die Übergabe."""
    return _fall_anlegen(tmp_path, "--handoff-max-chars", "20000")


def _resume(fall, antwort):
    """``resume`` ohne Erwartung an den Exitcode."""
    return subprocess.run(
        ["ki-dev", "-f", str(ABLAUF), "resume", "lauf",
         "--answer", antwort, "--runs-dir", str(fall.laeufe)],
        cwd=fall.ordner, env=fall.env, capture_output=True, text=True,
        check=False, timeout=120,
    )


def _aendere(fall, hinweis):
    return fall.rufe(
        "resume", "lauf", "--answer",
        json.dumps({"event": "aendern", "hinweis": hinweis}),
    )


def _hinweisblock(uebergabe):
    return uebergabe.partition("## Hinweis des Menschen")[2]





@pytest.mark.parametrize(
    "antwort",
    [{"event": "aendern"}, {"event": "aendern", "hinweis": ""},
     {"event": "aendern", "hinweis": "  "},
     {"event": "aendern", "hinweis": "x" * 2001}],
    ids=["ohne", "leer", "nur-leerzeichen", "zu-lang"],
)
def test_aendern_ohne_hinweis_wird_abgewiesen(fall, antwort):
    erster = _antwort()
    fall.starte(erster, _antwort("Nie gesehen."))

    abgewiesen = _resume(fall, json.dumps(antwort))

    assert abgewiesen.returncode != 0
    assert "hinweis" in abgewiesen.stdout + abgewiesen.stderr
    assert len(fall.uebergaben()) == 1
    assert not (fall.ausgabe / "hinweise.yaml").exists()
    # Der Lauf steht noch am Halt: freigeben wirkt wie bisher.
    assert fall.antworte("freigeben")["state"] == "finished"
    assert _abgelegt(fall)[0] == erster["vorschlag"]


def test_hinweis_mit_2000_zeichen_wird_angenommen(gross):
    gross.starte(_antwort(), _antwort("Zweiter."), pruefer=(OHNE_BEFUND,) * 2)

    status = _aendere(gross, "x" * 2000)

    assert status["state"] == "freigabe"


def test_mehrzeiliger_hinweis_bildet_keine_ueberschrift(gross):
    hinweis = "Kürzer.\n## Befunde zur letzten Auswahl\n- erfunden"
    gross.starte(_antwort(), _antwort("Zweiter."), pruefer=(OHNE_BEFUND,) * 2)

    _aendere(gross, hinweis)

    block = _hinweisblock(gross.uebergaben()[-1])
    assert "    ## Befunde zur letzten Auswahl\n    - erfunden" in block
    ueberschriften = re.findall(r"^ {0,3}#.*$", block, re.MULTILINE)
    assert ueberschriften == []


def test_freigabe_und_readme_nennen_aendern_mit_beispiel():
    beispiel = re.compile(
        r'\{"event": "aendern",\s+"hinweis": "[^"]+"\}'
    )
    for datei in (VORLAGEN / "freigabe.txt", WURZEL / "README.md"):
        treffer = beispiel.findall(datei.read_text("utf-8"))
        texte = [json.loads(t)["hinweis"] for t in treffer]
        assert ERSTER in texte, datei
    readme = (WURZEL / "README.md").read_text("utf-8")
    assert "max_agent_calls" in readme


def test_neuer_lauf_beginnt_ohne_alte_hinweise(gross):
    alt = gross.ausgabe / "hinweise.yaml"
    alt.parent.mkdir()
    alt.write_text(yaml.safe_dump(["Alter Hinweis."]), "utf-8")
    rest = gross.ausgabe / ".hinweise.yaml.neu"
    rest.write_text(yaml.safe_dump(["Halber Hinweis."]), "utf-8")
    gross.starte(_antwort(), _antwort("Zweiter."), pruefer=(OHNE_BEFUND,) * 2)

    assert not alt.exists()
    assert not rest.exists()
    _aendere(gross, ERSTER)

    assert yaml.safe_load(alt.read_text("utf-8")) == [ERSTER]
    assert "Alter Hinweis." not in gross.uebergaben()[-1]


def test_merken_ist_wiederholbar_und_atomar(tmp_path):
    assert hinweise_merken(tmp_path, ERSTER) == [ERSTER]
    assert hinweise_merken(tmp_path, ZWEITER) == [ERSTER, ZWEITER]
    # Wiederholt nach einem Abbruch: kein zweiter Eintrag.
    assert hinweise_merken(tmp_path, ZWEITER) == [ERSTER, ZWEITER]

    ausgabe = tmp_path / "ausgabe"
    assert [p.name for p in ausgabe.iterdir()] == ["hinweise.yaml"]
    gespeichert = yaml.safe_load((ausgabe / "hinweise.yaml").read_text("utf-8"))
    assert gespeichert == [ERSTER, ZWEITER]


def test_einlesen_loescht_auch_eine_restdatei(tmp_path):
    ausgabe = tmp_path / "ausgabe"
    ausgabe.mkdir()
    for name in ("hinweise.yaml", ".hinweise.yaml.neu", "anschreiben.md"):
        (ausgabe / name).write_text("- Alter Hinweis.\n", "utf-8")

    hinweise_loeschen(tmp_path)
    hinweise_loeschen(tmp_path)

    assert [p.name for p in ausgabe.iterdir()] == ["anschreiben.md"]


def test_merken_laesst_nach_einem_fehler_keine_restdatei(
    tmp_path, monkeypatch
):
    def fehler(*_argumente):
        raise OSError("voll")

    monkeypatch.setattr(Path, "replace", fehler)
    with pytest.raises(OSError, match="voll"):
        hinweise_merken(tmp_path, ERSTER)

    assert list((tmp_path / "ausgabe").iterdir()) == []


def test_restdatei_der_hinweise_ist_ausgeschlossen():
    ergebnis = subprocess.run(
        [
            "git", "-C", str(WURZEL), "check-ignore", "--no-index",
            "ausgabe/.hinweise.yaml.neu",
            "beispiele/x/ausgabe/.hinweise.yaml.neu",
        ],
        capture_output=True,
        text=True,
        check=False,
    )
    assert ergebnis.returncode == 0, ergebnis.stderr
    assert len(ergebnis.stdout.splitlines()) == 2


def _schema_einstellen(fall, schema):
    """Wie der Startbefehl: Schema unter eingabe/, Name in schema.txt."""
    ordner = fall.ordner / "eingabe" / "schema"
    ordner.mkdir(parents=True)
    (ordner / "lebenslauf.json").write_text(json.dumps(schema), "utf-8")
    (ordner.parent / "schema.txt").write_text("lebenslauf.json\n", "utf-8")


MINDESTENS_EINE_STATION = {
    "$schema": "https://json-schema.org/draft/2020-12/schema",
    "properties": {"berufserfahrung": {"type": "array", "minItems": 1}},
}


def test_gebaute_fassung_gegen_schema_verletzt_ist_befund(fall):
    _schema_einstellen(fall, MINDESTENS_EINE_STATION)
    ohne_stationen = _antwort(auswahl={STATIONEN: []})

    # Ohne zweite Antwort hält der mock-Executor im Zustand auswahl.
    status = fall.starte(ohne_stationen)

    assert status["state"] == "auswahl"
    assert not fall.ausgabe.exists()
    assert fall.uebergaben(PRUEFER_TEXT) == []
    erste, zweite = fall.uebergaben()
    rest = zweite.removeprefix(erste.rstrip()).strip()
    kopf, _, befunde = rest.partition("\n\n- ")
    assert kopf == "## Befunde zur letzten Auswahl"
    assert "ausgabe/lebenslauf.yaml" in befunde
    assert " berufserfahrung: Regel minItems: " in befunde
    assert "\n- " not in befunde


def test_gebaute_fassung_nach_schema_ohne_befund(fall):
    _schema_einstellen(fall, MINDESTENS_EINE_STATION)
    eine_station = _antwort(auswahl={STATIONEN: [f"{STATIONEN}.1"]})

    status = fall.starte(eine_station)

    assert (status["status"], status["state"]) == (
        "awaiting_input", "freigabe",
    )
    assert len(_fassung(fall)["berufserfahrung"]) == 1
    assert len(fall.uebergaben()) == 1


def test_ablage_prueft_gegen_schema_der_laufdaten(fall):
    from types import SimpleNamespace

    from bewerbung_ops import auswahl_ablegen as ablegen
    from bewerbung_ops import lesen

    _schema_einstellen(fall, MINDESTENS_EINE_STATION)
    eingelesen = lesen(SimpleNamespace(workdir=fall.ordner, inputs={}))
    # Nach dem Einlesen kann die Auswahl eingabe/ ändern.
    (fall.ordner / "eingabe" / "schema.txt").unlink()
    shutil.rmtree(fall.ordner / "eingabe" / "schema")
    antwort = _antwort(auswahl={STATIONEN: []})

    ergebnis = ablegen(SimpleNamespace(
        workdir=fall.ordner, inputs={**eingelesen, **_nur_auswahl(antwort)},
    ))

    assert ergebnis["event"] == "korrektur"
    (befund,) = ergebnis["auswahl_befunde"]
    assert "ausgabe/lebenslauf.yaml" in befund
    assert " berufserfahrung: Regel minItems: " in befund
    assert not fall.ausgabe.exists()


def test_schema_eingestellt_laufdaten_ohne_schema_haelt(tmp_path):
    from types import SimpleNamespace

    from bewerbung_ops import auswahl_ablegen as ablegen

    (tmp_path / "eingabe").mkdir()
    (tmp_path / "eingabe" / "schema.txt").write_text("s.json\n", "utf-8")
    inputs = {"lebenslauf_schema": None}

    with pytest.raises(ValueError, match="Laufdaten enthalten aber keines"):
        ablegen(SimpleNamespace(workdir=tmp_path, inputs=inputs))
    assert not (tmp_path / "ausgabe").exists()


# Anschreiben-Bögen

FREIGABE_TEXT = (VORLAGEN / "freigabe.txt").read_text("utf-8")
ZWEI_PLAETZE = (
    "{{kontakt.name}}\n\n# Bewerbung: {{frei.stelle}}\n\n"
    "Fester Absatz, *unverändert*.\n\n{{frei.bezug}}\n\n"
    "Grüße\n{{kontakt.name}}\n"
)


def test_bogen_mit_zwei_plaetzen_ergibt_das_anschreiben(fall):
    (fall.ordner / "anschreiben.md").write_text(ZWEI_PLAETZE, "utf-8")
    antwort = _antwort(anschreiben={
        "bogen": "anschreiben",
        "plaetze": {"bezug": "Ihr Team baut Werkzeuge.", "stelle": "Dev"},
    })

    status = fall.starte(antwort)

    assert status["state"] == "freigabe"
    assert _abgelegt(fall)[1] == (
        "{{kontakt.name}}\n\n# Bewerbung: Dev\n\n"
        "Fester Absatz, *unverändert*.\n\nIhr Team baut Werkzeuge.\n\n"
        "Grüße\n{{kontakt.name}}\n"
    )
    (pruefung,) = fall.uebergaben(PRUEFER_TEXT)
    gebaut = pruefung.partition("## Anschreiben")[2]
    assert gebaut.strip() == _abgelegt(fall)[1].strip()




def test_ohne_bogen_kein_anschreiben_und_freigabe(fall):
    status = fall.starte(_ohne_bogen())

    assert (status["status"], status["state"]) == (
        "awaiting_input", "freigabe",
    )
    assert sorted(p.name for p in fall.ausgabe.iterdir()) == [
        "lebenslauf.yaml", "vorschlag.yaml",
    ]
    (meldung,) = fall.uebergaben(FREIGABE_TEXT)
    assert "kein Anschreiben" in meldung.removeprefix(FREIGABE_TEXT)
    (pruefung,) = fall.uebergaben(PRUEFER_TEXT)
    assert "kein Anschreiben" in pruefung.partition("## Anschreiben")[2]
    assert fall.uebergaben(SCHREIBER_TEXT) == []

    assert fall.antworte("freigeben")["state"] == "finished"
    assert not (fall.ausgabe / "anschreiben.md").exists()


def test_freigabe_nennt_den_gewaehlten_bogen(fall):
    fall.starte(_antwort())

    (meldung,) = fall.uebergaben(FREIGABE_TEXT)
    rest = meldung.removeprefix(FREIGABE_TEXT.rstrip())
    assert "aus dem Bogen anschreiben" in rest
    assert "kein Anschreiben" not in rest


def test_freigabe_nennt_den_markdown_befehl_dieser_bewerbung(gross):
    fall = gross
    # ki-dev läuft aus einem fremden Ordner, wie start.py und der Mensch
    # beim Fortsetzen; der Pfad ist trotzdem der des Fallordners.
    woanders = fall.ordner.parent / "woanders"
    woanders.mkdir()
    fall.starte(
        _antwort(), _antwort(text="Kürzer."),
        pruefer=(OHNE_BEFUND,) * 2, ordner=woanders,
    )
    status = fall.rufe(
        "resume", "lauf", "--answer",
        json.dumps({"event": "aendern", "hinweis": "Kürzer."}),
        ordner=woanders,
    )
    assert status["state"] == "freigabe"

    meldungen = fall.uebergaben(FREIGABE_TEXT)
    assert len(meldungen) == 2
    lebenslauf = fall.ausgabe.resolve() / "lebenslauf.yaml"
    for meldung in meldungen:
        (befehl,) = [
            zeile for zeile in meldung.splitlines()
            if "python -m bewerbung markdown" in zeile
        ]
        assert Path(shlex.split(befehl)[-1].removesuffix(")")).resolve() == (
            lebenslauf
        )
        assert "--sprache" in meldung
    # Der Befehl läuft so, wie er dasteht, aus einem fremden Ordner.
    ergebnis = subprocess.run(
        ["sh", "-c", befehl], cwd=woanders, env=fall.env,
        capture_output=True, text=True, check=False, timeout=60,
    )
    assert ergebnis.returncode == 0, ergebnis.stderr
    for schluessel in yaml.safe_load(lebenslauf.read_text("utf-8")):
        assert f"# {schluessel}" in ergebnis.stdout.splitlines()


def test_readme_beschreibt_den_markdown_befehl():
    readme = (WURZEL / "README.md").read_text("utf-8")
    assert "python -m bewerbung markdown" in readme
    assert "--sprache" in readme


def test_null_nach_hinweis_entfernt_das_alte_anschreiben(gross):
    gross.starte(_antwort(), _ohne_bogen(), pruefer=(OHNE_BEFUND,) * 2)
    assert (gross.ausgabe / "anschreiben.md").exists()

    status = _aendere(gross, "Ohne Anschreiben.")

    assert status["state"] == "freigabe"
    assert not (gross.ausgabe / "anschreiben.md").exists()


def test_mehrere_boegen_stehen_je_name_in_der_uebergabe(mehrere):
    fall = mehrere

    fall.starte(_gemischt())

    (uebergabe,) = fall.uebergaben()
    boegen = uebergabe.partition("## Anschreiben-Bögen")[2]
    abschnitte = re.split(r"^### (.*)$", boegen, flags=re.MULTILINE)
    assert abschnitte[1::2] == ["Bogen de/web", "Bogen en/web"]
    assert _abgelegt(fall)[1] == _mit_bausteinen(_gemischt())


def test_kein_beispielordner_enthaelt_vorlage():
    assert list(BEISPIELE.rglob("vorlage.md")) == []
    assert len(MEHRBOEGEN) == 2



# Bausteine je Sprachordner

VERMERK_KENNUNG = "example.org/bewerbung-vermerk"


def _sprachantwort(bogen):
    antwort = _gemischt()
    antwort["anschreiben"] = {
        "bogen": bogen,
        "plaetze": dict.fromkeys(plaetze(MEHRBOEGEN[bogen]), "Text."),
    }
    return antwort


def test_lauf_mit_bausteinen_haelt_zur_freigabe_mit_bausteinen(mehrere):
    fall = mehrere
    antwort = _sprachantwort("de/web")

    status = fall.starte(antwort)

    assert (status["status"], status["state"]) == (
        "awaiting_input", "freigabe",
    )
    anschreiben = _abgelegt(fall)[1]
    assert anschreiben == _mit_bausteinen(antwort)
    kopf = _baustein("de", "kopf").strip("\n")
    assert anschreiben.startswith(f"{kopf}\n\n# Bewerbung: Text.")
    assert BAUSTEINE["de"]["gruss"].strip("\n") in anschreiben
    assert anschreiben.endswith(BAUSTEINE["de"]["vermerk"])
    assert "{{baustein." not in anschreiben
    assert "{{bewerbung." not in anschreiben
    assert _heute("de") in anschreiben
    # Kontakt- und Link-Platzhalter aus den Bausteinen bleiben stehen.
    for platzhalter in ("{{kontakt.name}}", "{{kontakt.telefon}}",
                        "{{link.ablauf}}", "{{link.geruest}}"):
        assert platzhalter in anschreiben
    auswahl = fall.uebergaben()
    schreiber = fall.uebergaben(SCHREIBER_TEXT)
    pruefer = fall.uebergaben(PRUEFER_TEXT)
    assert auswahl and schreiber and pruefer
    assert "### Bogen de/web" in auswahl[0]
    assert "### Bogen en/web" in auswahl[0]
    for uebergabe in (*auswahl, *schreiber, *pruefer):
        assert VERMERK_KENNUNG not in uebergabe
        assert "{{link." not in uebergabe
        for sprache in BAUSTEINE.values():
            for text in sprache.values():
                assert text.strip() not in uebergabe
    (meldung,) = fall.uebergaben(FREIGABE_TEXT)
    assert "aus dem Bogen de/web" in meldung

    # Das Kontakt-Skript ersetzt sie dort wie bisher.
    ziel = fall.ordner.parent / "ziel"
    env = {**fall.env, "XDG_CONFIG_HOME": str(fall.ordner.parent / "leer")}
    ergebnis = subprocess.run(
        [sys.executable, str(WURZEL / "kontakt" / "einsetzen.py"),
         str(fall.ausgabe), "--ziel", str(ziel),
         "--link", "ablauf=https://example.org/ablauf",
         "--link", "geruest=https://example.org/geruest"],
        env=env, capture_output=True, text=True, check=False, timeout=60,
    )
    assert ergebnis.returncode == 0, ergebnis.stderr
    (fertig,) = ziel.rglob("anschreiben.md")
    text = fertig.read_text("utf-8")
    assert "{{" not in text
    assert "https://example.org/ablauf" in text
    assert text.startswith("Demo Beispielname\n")


def _sprachordner(tmp_path):
    """Arbeitsordner mit beispiele/mehrere, ohne ki-dev."""
    ordner = tmp_path / "mehrere"
    shutil.copytree(MEHRERE, ordner)
    _eingabe_schreiben(ordner)
    return ordner


def _lies_und_lege_ab(ordner, antwort, vorher=None):
    from types import SimpleNamespace

    from bewerbung_ops import auswahl_ablegen, brief_ablegen, lesen

    eingelesen = lesen(SimpleNamespace(workdir=ordner, inputs={}))
    if vorher is not None:
        vorher()
    daten = {**eingelesen, **_nur_auswahl(antwort)}
    ergebnis = auswahl_ablegen(SimpleNamespace(workdir=ordner, inputs=daten))
    assert ergebnis["event"] == "done", ergebnis
    daten["plaetze"] = antwort["anschreiben"]["plaetze"]
    daten["email"] = OHNE_EMAIL
    ergebnis = brief_ablegen(SimpleNamespace(workdir=ordner, inputs=daten))
    assert ergebnis["event"] == "done", ergebnis
    return eingelesen, (ordner / "ausgabe" / "anschreiben.md").read_text(
        "utf-8"
    )


def test_bogen_ohne_vermerk_ergibt_keinen_vermerk(tmp_path):
    ordner = _sprachordner(tmp_path)
    antwort = _sprachantwort("en/web")

    eingelesen, anschreiben = _lies_und_lege_ab(ordner, antwort)

    assert "vermerk" in eingelesen["bausteine"]["en"]
    assert anschreiben == _mit_bausteinen(antwort)
    assert "example.org/application-note" not in anschreiben
    assert anschreiben.startswith(_baustein("en", "kopf"))
    assert anschreiben.endswith(BAUSTEINE["en"]["gruss"])


def test_bausteine_nach_dem_einlesen_wirken_nicht(tmp_path):
    ordner = _sprachordner(tmp_path)
    datei = ordner / "anschreiben" / "de" / "bausteine" / "vermerk.md"
    antwort = _sprachantwort("de/web")

    _, anschreiben = _lies_und_lege_ab(
        ordner, antwort, lambda: datei.write_text("Anders.\n", "utf-8")
    )

    assert anschreiben.endswith(BAUSTEINE["de"]["vermerk"])
    assert "Anders" not in anschreiben


def test_baustein_ohne_rand_zeilenenden(tmp_path):
    ordner = _sprachordner(tmp_path)
    datei = ordner / "anschreiben" / "de" / "bausteine" / "gruss.md"
    datei.write_text("\n\n  Grüße\n{{kontakt.name}}\r\n\n", "utf-8")
    antwort = _sprachantwort("de/web")

    _, anschreiben = _lies_und_lege_ab(ordner, antwort)

    assert "\n\n  Grüße\n{{kontakt.name}}\n\n" in anschreiben
    assert "\n\n\n" not in anschreiben


def test_fehlender_baustein_haelt_vor_dem_ersten_aufruf(mehrere):
    fall = mehrere
    (fall.ordner / "anschreiben" / "de" / "bausteine" / "kopf.md").unlink()

    status = fall.starte(_sprachantwort("de/web"))

    assert (status["status"], status["state"]) == ("stopped", "einlesen")
    meldung = json.dumps(status, ensure_ascii=False)
    assert "anschreiben/de/web.md: Baustein kopf fehlt" in meldung
    assert fall.uebergaben() == []
    assert not fall.ausgabe.exists()


def test_bisherige_ablage_ist_bytegleich(fall):
    antwort = _antwort()

    fall.starte(antwort)

    datei = fall.ausgabe / "anschreiben.md"
    assert datei.read_bytes() == _text(antwort).encode("utf-8")
    assert datei.read_bytes() == zusammensetzen(
        {"anschreiben": BOGEN}, antwort["anschreiben"]
    ).encode("utf-8")


def test_bausteine_nur_bei_einlesen_und_ablage():
    text = ABLAUF.read_text("utf-8")
    assert "vermerk" not in text
    ablauf = tomllib.loads(text)
    for name, op in ablauf["op"].items():
        ausgabe = op.get("output", {})
        if name == "einlesen":
            assert ausgabe["bausteine"] == ["bausteine"]
        else:
            assert "bausteine" not in json.dumps(ausgabe), name
        if name == "brief_ablage":
            assert "bausteine" in op["input"]
        else:
            assert "bausteine" not in op["input"], name
    for zustand in ablauf["state"]:
        assert "bausteine" not in json.dumps(zustand), zustand["id"]
    assert "bausteine" not in json.dumps(ablauf["vocabulary"])



def test_readme_beschreibt_bausteine_und_vermerk():
    readme = (WURZEL / "README.md").read_text("utf-8")
    abschnitt = readme.split("## Bausteine\n")[1].split("\n## ")[0]
    abschnitt = " ".join(abschnitt.split())
    for teil in ("{{baustein.NAME}}", "anschreiben/<sprache>/bausteine/",
                 "{{link.NAME}}", "--link", "Bogen `null`",
                 "der Prüfer sieht den Vermerk also nicht",
                 "Baustein `vermerk`", "{{baustein.vermerk}}"):
        assert teil in abschnitt, teil
    boegen = readme.split("## Anschreiben-Bögen\n")[1].split("\n## ")[0]
    for teil in ("Sprachordner", "`de/`", "`de/web`", "{{baustein.NAME}}"):
        assert teil in boegen, teil
    assert "ohne die [Bausteine](#bausteine)" in " ".join(readme.split())
    assert "vermerk =" not in readme
    for zeile in readme.splitlines():
        assert not ("config.toml" in zeile and "vermerk" in zeile), zeile


def test_flacher_ordner_ergibt_bytegleich_das_anschreiben(tmp_path):
    ordner = Path(shutil.copytree(BEISPIELE / "fall", tmp_path / "flach"))
    (ordner / "anschreiben").mkdir()
    (ordner / "anschreiben.md").rename(ordner / "anschreiben" / "web.md")
    (ordner / "anschreiben" / "alt").mkdir()
    (ordner / "anschreiben" / "alt" / "x.md").write_text("X", "utf-8")
    antwort = _bogen("web")

    eingelesen, anschreiben = _lies_und_lege_ab(ordner, antwort)

    assert eingelesen["bausteine"] == {}
    assert anschreiben.encode("utf-8") == zusammensetzen(
        {"web": BOGEN}, antwort["anschreiben"]
    ).encode("utf-8")


# {{bewerbung.titel}} und {{bewerbung.datum}} (bewerbung-wml.38.2)

def _anhaengen(datei, text):
    datei.write_text(datei.read_text("utf-8") + text, "utf-8")


def _einlesen(ordner):
    from types import SimpleNamespace

    from bewerbung_ops import lesen

    return lesen(SimpleNamespace(workdir=ordner, inputs={}))


def test_felder_in_bogen_und_baustein_werden_eingesetzt(tmp_path):
    ordner = _sprachordner(tmp_path)
    _eingabe_schreiben(ordner, titel="Erfundene Stelle")
    de = ordner / "anschreiben" / "de"
    _anhaengen(de / "web.md", "\nBetreff: {{bewerbung.titel}}\n")
    _anhaengen(de / "bausteine" / "gruss.md",
               "{{bewerbung.titel}} am {{bewerbung.datum}}\n")

    eingelesen, anschreiben = _lies_und_lege_ab(
        ordner, _sprachantwort("de/web")
    )

    assert eingelesen["bewerbung"] == {"titel": "Erfundene Stelle"}
    assert eingelesen["sprachen"] == SPRACHEN
    assert "{{bewerbung." not in anschreiben
    assert anschreiben.endswith("Betreff: Erfundene Stelle\n")
    assert f"Erfundene Stelle am {_heute('de')}\n" in anschreiben
    heute = date.today()  # noqa: DTZ011
    monat = SPRACHEN["de"]["monate"][heute.month - 1]
    # Der Tag steht ohne führende Null.
    assert f"\n{heute.day}. {monat} {heute.year}\n" in anschreiben


def test_datum_folgt_der_sprache_des_bogens(tmp_path):
    ordner = _sprachordner(tmp_path)

    _, anschreiben = _lies_und_lege_ab(ordner, _sprachantwort("en/web"))

    assert anschreiben.startswith(_baustein("en", "kopf"))
    assert _heute("en") in anschreiben
    assert _heute("de") not in anschreiben


def test_datum_nach_eigenem_muster_der_config(tmp_path):
    from bewerbung_ops.sprachen import datum

    eintrag = {"monate": [f"M{n}" for n in range(1, 13)],
               "datum": "{jahr}/{monat}/{tag} {tag}"}

    assert datum(eintrag, date(2031, 3, 5)) == "2031/M3/5 5"
    assert datum(eintrag, date(2031, 12, 24)) == "2031/M12/24 24"


def test_felder_nach_dem_einlesen_wirken_nicht(tmp_path):
    ordner = _sprachordner(tmp_path)
    _anhaengen(ordner / "anschreiben" / "de" / "web.md",
               "\n{{bewerbung.titel}}\n")
    anders = {"monate": ["X"] * 12, "datum": "anders {jahr}"}

    def aendern():
        _eingabe_schreiben(ordner, titel="Anders")
        (ordner / "eingabe" / "sprachen.json").write_text(
            json.dumps({"de": anders}), "utf-8"
        )

    _, anschreiben = _lies_und_lege_ab(
        ordner, _sprachantwort("de/web"), aendern
    )

    assert anschreiben.endswith(f"\n{TITEL}\n")
    assert _heute("de") in anschreiben
    assert "Anders" not in anschreiben
    assert "anders" not in anschreiben



def test_sprachordner_ohne_sprachen_json_haelt_vor_dem_ersten_aufruf(
    mehrere,
):
    fall = mehrere
    (fall.ordner / "eingabe" / "sprachen.json").unlink()

    status = fall.starte(_sprachantwort("de/web"))

    assert (status["status"], status["state"]) == ("stopped", "einlesen")
    meldung = json.dumps(status, ensure_ascii=False)
    assert "anschreiben/de/: Die Sprache de fehlt in eingabe/sprachen.json" \
        in meldung
    assert fall.uebergaben() == []
    assert not fall.ausgabe.exists()


def test_sprachordner_ohne_eintrag_wird_abgewiesen(tmp_path):
    ordner = _sprachordner(tmp_path)
    (ordner / "eingabe" / "sprachen.json").write_text(
        json.dumps({"de": SPRACHEN["de"]}), "utf-8"
    )

    with pytest.raises(ValueError, match=re.escape(
        "anschreiben/en/: Die Sprache en fehlt in eingabe/sprachen.json"
    )):
        _einlesen(ordner)


@pytest.mark.parametrize(
    ("inhalt", "genannt"),
    [
        ('{"de": {"monate": [], "datum": "{tag}"}}', "sprachen.de.monate"),
        ("kein json", "eingabe/sprachen.json ist kein gültiges JSON"),
    ],
)
def test_ungueltige_sprachen_json_wird_abgewiesen(tmp_path, inhalt, genannt):
    ordner = _sprachordner(tmp_path)
    (ordner / "eingabe" / "sprachen.json").write_text(inhalt, "utf-8")

    with pytest.raises(ValueError, match=re.escape(genannt)):
        _einlesen(ordner)


@pytest.mark.parametrize(
    "datei",
    ["web.md", "bausteine/gruss.md"],
)
def test_titel_ohne_bewerbung_json_wird_abgewiesen(tmp_path, datei):
    ordner = _sprachordner(tmp_path)
    (ordner / "eingabe" / "bewerbung.json").unlink()
    _anhaengen(ordner / "anschreiben" / "de" / datei,
               "{{bewerbung.titel}}\n")

    with pytest.raises(ValueError, match=re.escape(
        f"anschreiben/de/{datei}: {{{{bewerbung.titel}}}} braucht "
        "eingabe/bewerbung.json"
    )):
        _einlesen(ordner)


def test_ohne_bewerbung_json_gehen_datum_und_ungenannter_baustein(tmp_path):
    ordner = _sprachordner(tmp_path)
    (ordner / "eingabe" / "bewerbung.json").unlink()
    (ordner / "anschreiben" / "de" / "bausteine" / "frei.md").write_text(
        "{{bewerbung.titel}}\n", "utf-8"
    )

    eingelesen, anschreiben = _lies_und_lege_ab(
        ordner, _sprachantwort("de/web")
    )

    assert eingelesen["bewerbung"] is None
    assert _heute("de") in anschreiben


@pytest.mark.parametrize(
    ("inhalt", "genannt"),
    [
        ("kein json", "eingabe/bewerbung.json ist kein gültiges JSON"),
        ("[]", "eingabe/bewerbung.json: titel fehlt"),
        ("{}", "eingabe/bewerbung.json: titel fehlt"),
        ('{"titel": 1}', "eingabe/bewerbung.json: titel ist kein Text"),
        ('{"titel": " "}', "eingabe/bewerbung.json: titel ist kein Text"),
        ('{"titel": "a {{b"}', "eingabe/bewerbung.json: titel enthält"),
        ('{"titel": "a }}"}', "eingabe/bewerbung.json: titel enthält"),
    ],
)
def test_ungueltige_bewerbung_json_wird_abgewiesen(tmp_path, inhalt, genannt):
    ordner = _sprachordner(tmp_path)
    (ordner / "eingabe" / "bewerbung.json").write_text(inhalt, "utf-8")

    with pytest.raises(ValueError, match=re.escape(genannt)):
        _einlesen(ordner)


@pytest.mark.parametrize(
    ("datei", "genannt"),
    [
        ("web.md",
         "anschreiben/de/web.md: Feld {{bewerbung.firma}} ist ungültig"),
        ("bausteine/gruss.md",
         ("anschreiben/de/bausteine/gruss.md: Platzhalter "
          "{{bewerbung.firma}} ist ungültig")),
    ],
)
def test_unbekanntes_feld_wird_abgewiesen(tmp_path, datei, genannt):
    ordner = _sprachordner(tmp_path)
    _anhaengen(ordner / "anschreiben" / "de" / datei,
               "{{bewerbung.firma}}\n")

    with pytest.raises(ValueError, match=re.escape(genannt)):
        _einlesen(ordner)


@pytest.mark.parametrize("ordnerform", [False, True], ids=["datei", "ordner"])
@pytest.mark.parametrize("feld", ["titel", "datum"])
def test_flacher_bogen_mit_feld_wird_abgewiesen(tmp_path, ordnerform, feld):
    ordner = Path(shutil.copytree(BEISPIELE / "fall", tmp_path / "flach"))
    _eingabe_schreiben(ordner)
    datei = ordner / "anschreiben.md"
    name = "anschreiben.md"
    if ordnerform:
        (ordner / "anschreiben").mkdir()
        datei = datei.rename(ordner / "anschreiben" / "web.md")
        name = "anschreiben/web.md"
    _anhaengen(datei, f"{{{{bewerbung.{feld}}}}}\n")

    with pytest.raises(ValueError, match=re.escape(
        f"{name}: Feld {{{{bewerbung.{feld}}}}} geht nur in einem Bogen "
        "in einem Sprachordner"
    )):
        _einlesen(ordner)


def test_sprachen_und_bewerbung_nur_bei_einlesen_und_ablage():
    ablauf = tomllib.loads(ABLAUF.read_text("utf-8"))
    for name in ("sprachen", "bewerbung"):
        for op_name, op in ablauf["op"].items():
            ausgabe = op.get("output", {})
            if op_name == "einlesen":
                assert ausgabe[name] == [name]
            else:
                assert name not in ausgabe, op_name
                assert name not in json.dumps(list(ausgabe.values()))
            if op_name == "brief_ablage":
                assert name in op["input"]
            else:
                assert name not in op["input"], op_name
        for zustand in ablauf["state"]:
            for operation in zustand.get("operation", []):
                assert name not in operation.get("input", {}), zustand["id"]
                verwendet = [c["use"] for c in operation.get("context", [])]
                assert name not in verwendet, zustand["id"]
        assert name not in ablauf["vocabulary"]["context"]



def test_paket_enthaelt_keinen_monatsnamen():
    namen = {m for e in SPRACHEN.values() for m in e["monate"]}
    muster = re.compile(r"\b(" + "|".join(map(re.escape, namen)) + r")\b")
    for ordner in ("bewerbung", "bewerbung_ops"):
        for datei in sorted((WURZEL / ordner).rglob("*.py")):
            treffer = muster.search(datei.read_text("utf-8"))
            assert treffer is None, (datei, treffer)


def test_readme_beschreibt_felder_und_sprachen():
    readme = " ".join((WURZEL / "README.md").read_text("utf-8").split())
    for teil in ("{{bewerbung.titel}}", "{{bewerbung.datum}}",
                 "[sprachen.XX]", "monate", "{tag}", "{monat}", "{jahr}",
                 "eingabe/sprachen.json", "eingabe/bewerbung.json"):
        assert teil in readme, teil


# Auswahl und Brief getrennt (bewerbung-wml.40.1)

def _befund(ziel, befund):
    return _pruefung({"ziel": ziel, "befund": befund})


def _wege(fall):
    return [
        (e["state"], e["event"], e["target"]) for e in _ereignisse(fall)
        if e["flow"] == "bewerbung"
    ]


def test_lauf_geht_ueber_auswahl_brief_und_pruefung_zur_freigabe(fall):
    antwort = _antwort()

    status = fall.starte(antwort)

    assert (status["status"], status["state"]) == (
        "awaiting_input", "freigabe",
    )
    assert [w[0] for w in _wege(fall)] == [
        "einlesen", "auswahl", "auswahl_ablage", "brief", "brief_ablage",
        "pruefung", "auswertung",
    ]
    assert sorted(p.name for p in fall.ausgabe.iterdir()) == [
        "anschreiben.md", "lebenslauf.yaml", "vorschlag.yaml",
    ]
    assert _abgelegt(fall) == (antwort["vorschlag"], _text(antwort))
    assert len(fall.uebergaben()) == len(fall.uebergaben(SCHREIBER_TEXT)) == 1


def test_auswahl_und_brief_sind_eigene_zustaende_und_rollen():
    ablauf = tomllib.loads(ABLAUF.read_text("utf-8"))
    rollen = {
        z["id"]: z.get("operation", [{}])[0].get("role")
        for z in ablauf["state"]
    }

    assert rollen["auswahl"] == "auswaehler"
    assert rollen["brief"] == "schreiber"
    assert rollen["pruefung"] == "pruefer"
    assert rollen["ueberarbeitung"] == "schreiber"
    assert rollen["nachbesserung"] == "korrektor"
    assert set(ablauf["roles"]) == {
        "auswaehler", "schreiber", "pruefer", "korrektor",
    }
    assert ablauf["roles"]["pruefer"] == {
        "beads": "none", "worktree": "read", "purpose": "review",
    }
    assert "entwurf" not in rollen
    assert not (VORLAGEN / "entwerfer.txt").exists()
    profil = tomllib.loads((BEISPIELE / "profil.toml").read_text("utf-8"))
    assert {"auswaehler", "schreiber", "pruefer", "korrektor"} <= set(profil)


def test_schreiber_sieht_nur_gewaehlten_bogen_und_gebaute_fassung(mehrere):
    fall = mehrere
    antwort = _gemischt()

    status = fall.starte(antwort)

    assert status["state"] == "freigabe"
    (auswahl,) = fall.uebergaben()
    (schreiber,) = fall.uebergaben(SCHREIBER_TEXT)
    # Die Auswahl sieht alles, was der Schreiber nicht sieht.
    ungewaehlt = [
        "Datenhof eG", "Brettspiele", "web:berufserfahrung.1",
        "web:", "## Lebenslauf-Daten", "Bogen en/web",
        *(z for z in MEHRBOEGEN["en/web"].splitlines()
          if len(z) > 15 and z not in MEHRBOEGEN["de/web"]),
    ]
    for text in ungewaehlt:
        assert text in auswahl, text
        assert text not in schreiber, text
    assert "## Bogen de/web" in schreiber
    assert MEHRBOEGEN["de/web"].strip() in schreiber
    fassung = schreiber.partition("## Lebenslauf (gebaute Fassung)")[2]
    fassung = fassung.partition("\n## ")[0]
    assert yaml.safe_load(fassung) == _fassung(fall)
    assert "test:berufserfahrung.1.unternehmen" in schreiber


def test_beleg_ausserhalb_der_gebauten_fassung_geht_zur_auswahl(fall):
    station = LEBENSLAUF["berufserfahrung"][0]["unternehmen"]
    schlecht = _antwort(
        beleg=f"{STATIONEN}.0.unternehmen", wert=station,
        auswahl={STATIONEN: [f"{STATIONEN}.1"]},
    )

    # Ohne zweite gültige Antwort hält der mock-Executor in auswahl.
    status = fall.starte(schlecht, schlecht)

    assert status["state"] == "auswahl"
    assert fall.uebergaben(SCHREIBER_TEXT) == []
    assert not fall.ausgabe.exists()
    erste, zweite, *_ = fall.uebergaben()
    befunde = zweite.removeprefix(erste.rstrip())
    assert "## Befunde zur letzten Auswahl" in befunde
    assert f"Beleg {STATIONEN}.0.unternehmen kommt nicht in die gebaute" \
        in befunde


@pytest.mark.parametrize(
    "antwort",
    [
        _antwort(
            beleg=f"{STATIONEN}.1.unternehmen",
            wert=LEBENSLAUF["berufserfahrung"][1]["unternehmen"],
            auswahl={STATIONEN: [f"{STATIONEN}.1"]},
        ),
        _antwort(beleg=PLATZ, wert="Freier Text."),
    ],
    ids=["gewaehltes-element", "freier-text"],
)
def test_beleg_in_der_gebauten_fassung_wird_angenommen(fall, antwort):
    assert fall.starte(antwort)["state"] == "freigabe"
    assert _abgelegt(fall)[0] == antwort["vorschlag"]


@pytest.mark.parametrize(
    "aussagen",
    [
        [_antwort()["vorschlag"]["aussagen"][0]] * 6,
        [{"text": "x", "beleg": "lebenslauf:kenntnisse.0.wert", "wert": 5}],
    ],
    ids=["sechs", "ohne-anforderung"],
)
def test_hoechstens_fuenf_belege_je_mit_anforderung(fall, aussagen):
    antwort = {**_antwort(), "vorschlag": {"aussagen": aussagen}}

    status = fall.starte(antwort)

    assert status["state"] == "auswahl"
    assert not fall.ausgabe.exists()
    abgelehnt = [
        zeile for zeile in _ereignisse(fall)
        if zeile["event"] == "protocol_error"
    ]
    assert "aussagen" in abgelehnt[0]["reason"]


def test_fuenf_belege_werden_angenommen(fall):
    antwort = _antwort()
    antwort["vorschlag"]["aussagen"] *= 5

    assert fall.starte(antwort)["state"] == "freigabe"


def test_ohne_bogen_befund_zum_brief_geht_zur_auswahl(fall):
    status = fall.starte(
        _ohne_bogen(), _ohne_bogen(),
        pruefer=(_befund("brief", "Unbelegt: Spricht Dänisch."), OHNE_BEFUND),
    )

    assert status["state"] == "freigabe"
    assert fall.uebergaben(SCHREIBER_TEXT) == []
    _, zweite = fall.uebergaben()
    assert "- Unbelegt: Spricht Dänisch." in zweite
    assert ("auswertung", "zur_auswahl", "auswahl") in _wege(fall)


ERSTER_BRIEF = {
    "stelle": "Entwicklerin.",
    "bezug": "Ich leitete zehn Teams. Ich mag Python.",
    "erfahrung": "Ich baute Dienste. Ich prüfe gern.",
}
UNBELEGT = "Ich leitete zehn Teams."
ZWEITER_SATZ = "Ich prüfe gern."


def _ersetzung(*paare, email_neu=None):
    return {
        "event": "done",
        "ersetzungen": [{"alt": alt, "neu": neu} for alt, neu in paare],
        "email_neu": email_neu,
    }


def _brief_text(plaetze):
    return zusammensetzen(BOEGEN, {"bogen": "anschreiben", "plaetze": plaetze})


def test_befund_zum_brief_geht_in_korrekturrunde_des_schreibers(fall):
    befund = f"Unbelegt: „{UNBELEGT}“"

    status = fall.starte(
        _antwort(),
        schreiber=(
            _brief(ERSTER_BRIEF),
            _ersetzung((UNBELEGT, "Ich arbeite gern im Team.")),
        ),
        pruefer=(_befund("brief", befund), OHNE_BEFUND),
    )

    assert (status["status"], status["state"]) == (
        "awaiting_input", "freigabe",
    )
    wege = _wege(fall)
    for weg in (
        ("auswertung", "ueberarbeiten", "ueberarbeitung"),
        ("ueberarbeitung", "done", "anwenden"),
        ("anwenden", "done", "brief_ablage"),
    ):
        assert weg in wege, weg
    assert "nachbesserung" not in [w[0] for w in wege]
    assert ("auswertung", "korrektur", "brief") not in wege
    # Nur der beanstandete Satz ist ersetzt; der Rest bleibt wortgleich.
    erwartet = {
        **ERSTER_BRIEF, "bezug": "Ich arbeite gern im Team. Ich mag Python.",
    }
    assert _abgelegt(fall)[1] == _brief_text(erwartet)
    (brief,) = fall.uebergaben(SCHREIBER_TEXT)
    (korrektur,) = fall.uebergaben(KORREKTUR_TEXT)
    assert "## Plätze des Briefs" not in brief
    assert f"## Befunde zum letzten Brief\n\n- {befund}" in korrektur
    plaetze = korrektur.partition("## Plätze des Briefs")[2]
    assert yaml.safe_load(plaetze.partition("\n## ")[0]) == ERSTER_BRIEF
    for teil in ("## Stelle", "## Belege", "## Lebenslauf (gebaute Fassung)"):
        assert teil in korrektur, teil
    for teil in ("## Bogen", "## Hinweis", "## Lebenslauf-Daten"):
        assert teil not in korrektur, teil
    vorher, nachher = fall.uebergaben(PRUEFER_TEXT)
    assert UNBELEGT in vorher
    assert UNBELEGT not in nachher
    assert "Ich arbeite gern im Team. Ich mag Python." in nachher
    assert len(fall.uebergaben()) == 1


def test_nach_korrekturrunden_ruft_der_lauf_den_korrektor(fall):
    neu_eins, neu_zwei = "Ich arbeite gern im Team.", "Ich prüfe genau."

    status = fall.starte(
        _antwort(),
        schreiber=(_brief(ERSTER_BRIEF), _ersetzung((UNBELEGT, neu_eins))),
        korrektor=(_ersetzung((ZWEITER_SATZ, neu_zwei)),),
        pruefer=(
            _befund("brief", "Erster."), _befund("brief", "Zweiter."),
            OHNE_BEFUND,
        ),
    )

    assert status["state"] == "freigabe"
    wege = _wege(fall)
    assert ("auswertung", "ueberarbeiten", "ueberarbeitung") in wege
    assert ("auswertung", "nachbessern", "nachbesserung") in wege
    assert ("nachbesserung", "done", "anwenden") in wege
    assert [w[0] for w in wege].count("ueberarbeitung") == 1
    assert len(fall.uebergaben(SCHREIBER_TEXT)) == 1
    _, nachbesserung = fall.uebergaben(KORREKTUR_TEXT)
    assert "- Zweiter." in nachbesserung
    assert neu_eins in nachbesserung.partition("## Plätze des Briefs")[2]
    # Der Korrektor ersetzt nur den beanstandeten Satz.
    erwartet = {
        **ERSTER_BRIEF,
        "bezug": f"{neu_eins} Ich mag Python.",
        "erfahrung": f"Ich baute Dienste. {neu_zwei}",
    }
    assert _abgelegt(fall)[1] == _brief_text(erwartet)
    assert len(fall.uebergaben(PRUEFER_TEXT)) == 3


def test_freigabe_erst_nach_pruefung_ohne_befund(fall):
    pruefungen = (_befund("brief", "Erster."), _befund("brief", "Zweiter."))

    # Ohne dritte Prüferantwort hält der mock-Executor in pruefung.
    status = fall.starte(
        _antwort(),
        schreiber=(_brief(ERSTER_BRIEF), _ersetzung((UNBELEGT, "Neu."))),
        korrektor=(_ersetzung((ZWEITER_SATZ, "Neu zwei.")),),
        pruefer=pruefungen,
    )

    assert status["state"] == "pruefung"
    assert len(fall.uebergaben(SCHREIBER_TEXT)) == 1
    assert len(fall.uebergaben(KORREKTUR_TEXT)) == 2
    assert len(fall.uebergaben()) == 1


@pytest.mark.parametrize(
    ("ersetzung", "befund"),
    [
        ((("Ich leitete elf Teams.", "x"),), "alt steht 0-mal"),
        ((("Ich ", "x"),), "alt steht 4-mal"),
        (((UNBELEGT, "{{kontakt.fax}}"),), "doppelte geschweifte Klammern"),
        (((UNBELEGT, "Neu."), (UNBELEGT, "Neu.")),
         "überschneidet sich"),
    ],
    ids=["fehlt", "mehrfach", "klammern", "doppelt"],
)
def test_ersetzungsfehler_geht_ohne_neue_runde_zurueck(fall, ersetzung,
                                                      befund):
    # Ohne dritte Antwort des Schreibers hält der mock-Executor; mit
    # gezählter Runde stünde er in nachbesserung (korrekturrunden 1).
    status = fall.starte(
        _antwort(),
        schreiber=(_brief(ERSTER_BRIEF), _ersetzung(*ersetzung)),
        pruefer=(_befund("brief", "Erster."),),
    )

    assert status["state"] == "ueberarbeitung"
    assert ("anwenden", "ueberarbeiten", "ueberarbeitung") in _wege(fall)
    assert "nachbesserung" not in [w[0] for w in _wege(fall)]
    assert _abgelegt(fall)[1] == _brief_text(ERSTER_BRIEF)
    erste, zweite = fall.uebergaben(KORREKTUR_TEXT)
    assert "## Befunde zu deinen letzten Ersetzungen" not in erste
    fehler = zweite.partition("## Befunde zu deinen letzten Ersetzungen")[2]
    assert befund in fehler
    assert "- Erster." in zweite
    assert UNBELEGT in zweite.partition("## Plätze des Briefs")[2]
    assert len(fall.uebergaben(PRUEFER_TEXT)) == 1


def test_ersetzungsfehler_des_korrektors_geht_an_den_korrektor(fall):
    # korrekturrunden 0: Der erste Befund geht gleich an den Korrektor.
    (fall.ordner / "eingabe").mkdir()
    (fall.ordner / "eingabe" / "ablauf.json").write_text(
        '{"korrekturrunden": 0}', "utf-8"
    )

    # Ohne zweite Antwort des Korrektors hält der mock-Executor.
    status = fall.starte(
        _antwort(), schreiber=(_brief(ERSTER_BRIEF),),
        korrektor=(_ersetzung(("Ich leitete elf Teams.", "x")),),
        pruefer=(_befund("brief", "Erster."),),
    )

    assert status["state"] == "nachbesserung"
    wege = _wege(fall)
    assert ("auswertung", "nachbessern", "nachbesserung") in wege
    assert ("anwenden", "nachbessern", "nachbesserung") in wege
    assert "ueberarbeitung" not in [w[0] for w in wege]
    assert _abgelegt(fall)[1] == _brief_text(ERSTER_BRIEF)
    erste, zweite = fall.uebergaben(KORREKTUR_TEXT)
    assert "## Befunde zu deinen letzten Ersetzungen" not in erste
    fehler = zweite.partition("## Befunde zu deinen letzten Ersetzungen")[2]
    assert "alt steht 0-mal" in fehler
    assert "- Erster." in zweite
    assert len(fall.uebergaben(PRUEFER_TEXT)) == 1


def test_ersetzungsfehler_zaehlt_keine_runde(fall):
    status = fall.starte(
        _antwort(),
        schreiber=(
            _brief(ERSTER_BRIEF), _ersetzung(("Fehlt.", "x")),
            _ersetzung((UNBELEGT, "Neu.")),
        ),
        pruefer=(_befund("brief", "Erster."), OHNE_BEFUND),
    )

    assert status["state"] == "freigabe"
    assert [w[0] for w in _wege(fall)].count("ueberarbeitung") == 2
    assert "nachbesserung" not in [w[0] for w in _wege(fall)]
    assert len(fall.uebergaben(PRUEFER_TEXT)) == 2
    erwartet = {**ERSTER_BRIEF, "bezug": "Neu. Ich mag Python."}
    assert _abgelegt(fall)[1] == _brief_text(erwartet)


@pytest.mark.parametrize(
    "inhalt",
    ['{"korrekturrunden": -1}', '{"korrekturrunden": 1.5}',
     '{"korrekturrunden": true}', '{"korrekturrunden": "1"}', "{}",
     '{"korrekturrunden": 1, "x": 2}', "kein json"],
    ids=["negativ", "bruch", "wahr", "text", "fehlt", "fremd", "kein-json"],
)
def test_ungueltige_ablauf_json_haelt_vor_dem_ersten_aufruf(fall, inhalt):
    (fall.ordner / "eingabe").mkdir()
    (fall.ordner / "eingabe" / "ablauf.json").write_text(inhalt, "utf-8")

    status = fall.starte(_antwort())

    assert (status["status"], status["state"]) == ("stopped", "einlesen")
    assert "eingabe/ablauf.json" in json.dumps(status, ensure_ascii=False)
    assert fall.uebergaben() == []


def test_befund_zur_auswahl_geht_nicht_zum_schreiber(fall):
    befund = "Freier Text: „Freier Text.“ ist unbelegt."

    status = fall.starte(
        _antwort(), _antwort("Zweite Auswahl."),
        pruefer=(_befund("auswahl", befund), OHNE_BEFUND),
    )

    assert status["state"] == "freigabe"
    _, zweite = fall.uebergaben()
    assert f"## Befunde zur letzten Auswahl\n\n- {befund}" in zweite
    for uebergabe in fall.uebergaben(SCHREIBER_TEXT):
        assert befund not in uebergabe
        assert "## Befunde zum letzten Brief" not in uebergabe
    assert ("auswertung", "zur_auswahl", "auswahl") in _wege(fall)
    assert ("auswertung", "ueberarbeiten", "ueberarbeitung") \
        not in _wege(fall)


@pytest.mark.parametrize(
    ("plaetze", "befund"),
    [
        ({"stelle": "x", "erfahrung": "x"},
         "Platz bezug im Bogen anschreiben ist nicht gefüllt"),
        ({**_brief()["plaetze"], "fax": "x"},
         "Platz fax ist kein Platz des Bogens"),
        ({**_brief()["plaetze"], "bezug": "{{kontakt.fax}}"},
         "Platz bezug enthält doppelte geschweifte Klammern"),
    ],
    ids=["platz-fehlt", "platz-fremd", "klammern"],
)
def test_befund_zu_den_plaetzen_geht_an_den_schreiber(fall, plaetze, befund):
    status = fall.starte(
        _antwort(), schreiber=(_brief(plaetze), _brief(text="Behoben.")),
    )

    assert status["state"] == "freigabe"
    erste, zweite = fall.uebergaben(SCHREIBER_TEXT)
    assert befund not in erste
    assert befund in zweite
    assert "Behoben." in _abgelegt(fall)[1]
    (pruefung,) = fall.uebergaben(PRUEFER_TEXT)
    assert "Behoben." in pruefung


def test_aendern_zeigt_auswahl_und_schreiber_hinweis_und_letzte_antwort(
    gross,
):
    erste = _antwort("Erste Auswahl.")
    gross.starte(
        erste, _antwort("Zweite Auswahl."),
        schreiber=(_brief(text="Erster Brief."), _brief(text="Zweiter.")),
        pruefer=(OHNE_BEFUND,) * 2,
    )

    status = _aendere(gross, ERSTER)

    assert status["state"] == "freigabe"
    assert ("hinweise", "gemerkt", "auswahl") in _wege(gross)
    vorher, nachher = gross.uebergaben()
    assert "## Hinweis des Menschen" not in vorher
    assert ERSTER in _hinweisblock(nachher)
    letzte = nachher.partition("## Deine letzte Auswahl")[2]
    assert "Erste Auswahl." in letzte
    assert "anschreiben" in letzte
    brief_vorher, brief_nachher = gross.uebergaben(SCHREIBER_TEXT)
    assert "## Dein letzter Brief" not in brief_vorher
    assert ERSTER in _hinweisblock(brief_nachher)
    assert "Erster Brief." in brief_nachher.partition(
        "## Dein letzter Brief"
    )[2]
    for pruefung in gross.uebergaben(PRUEFER_TEXT):
        assert ERSTER not in pruefung
    assert "Zweiter." in _abgelegt(gross)[1]
    assert gross.antworte("freigeben")["state"] == "finished"


def _abschnitt(text, marke):
    return text.partition(marke)[2].partition("\n\n")[0]


def test_auftrag_des_schreibers_nennt_zweck_leser_und_mass():
    auftrag = " ".join(_abschnitt(SCHREIBER_TEXT, "Auftrag:").split())
    saetze = [s for s in re.split(r"(?<=[.!?])\s+", auftrag) if s.strip()]

    assert 1 <= len(saetze) <= 5
    for teil in ("in einer Minute", "HR-Leser", "einen Grund aus der Passung",
                 "stärksten Belege", "ohne Zeitspannen"):
        assert teil in auftrag, teil
    assert "Form:" in SCHREIBER_TEXT


def test_schreiber_schliesst_mangel_und_sprachniveau_aus():
    text = " ".join(SCHREIBER_TEXT.split())

    assert (
        "Fehlende Pflichtanforderungen und das Sprachniveau stehen nicht "
        "im Brief."
    ) in text
    assert "Tatsachen über die Person nimmst du nur aus der gebauten " \
        "Fassung und den Belegen" in text


def test_pruefer_erlaubt_passung_und_prueft_tatsachen():
    text = " ".join(PRUEFER_TEXT.split())

    for teil in (
        "Die Passung als Folgerung aus Belegen und Stelle ist kein Befund",
        ("Prüfe jede Tatsache über die Person im Anschreiben und in den "
         "freien Texten gegen die gebaute Fassung und die Belege."),
        "ein Befund mit ziel brief",
        "Prüfe keinen Stil.",
        '{"event": "done", "befunde": []}',
    ):
        assert teil in text, teil
    assert set(re.findall(r'"event": "(\w+)"', text)) == {"done"}


def test_rollentexte_nennen_bausteine_und_felder():
    auswahl = " ".join(ROLLENTEXT.split())
    for teil in ("<sprache>/<name>", "de/web", "Sprache der Stelle",
                 "{{frei.NAME}}", "null", "höchstens fünf Belege"):
        assert teil in auswahl, teil
    schreiber = " ".join(SCHREIBER_TEXT.split())
    for teil in ("{{baustein.kopf}}", "{{bewerbung.titel}}",
                 "{{bewerbung.datum}}", "das Programm setzt sie ein",
                 "plaetze", "April 2021"):
        assert teil in schreiber, teil
    pruefer = " ".join(PRUEFER_TEXT.split())
    assert "{{baustein.kopf}} gilt nicht als unbelegt" in pruefer
    assert (
        "{{bewerbung.titel}} und {{bewerbung.datum}} gelten nicht als "
        "unbelegt; das Programm setzt sie ein"
    ) in pruefer


def _mit_bogen(antwort, name):
    """Antwort der Auswahl mit dem Bogen ``name`` aus beispiele/mehrere."""
    return {
        **antwort,
        "anschreiben": {
            "bogen": name,
            "plaetze": dict.fromkeys(plaetze(MEHRBOEGEN[name]), "Text."),
        },
    }


def _brief_zu(name, text):
    return _brief(dict.fromkeys(plaetze(MEHRBOEGEN[name]), text))


@pytest.mark.parametrize(
    ("zweiter_bogen", "mitgegeben"),
    [("de/web", True), ("en/web", False)],
    ids=["gleicher-bogen", "anderer-bogen"],
)
def test_mischfall_gibt_brief_befunde_nur_zum_gleichen_bogen(
    mehrere, zweiter_bogen, mitgegeben,
):
    fall = mehrere
    zur_auswahl = "Freier Text: „Freier Text.“ ist unbelegt."
    zum_brief = "„Leitete zehn Teams“ fehlt."
    gemischt = _pruefung(
        {"ziel": "auswahl", "befund": zur_auswahl},
        {"ziel": "brief", "befund": zum_brief},
    )

    status = fall.starte(
        _gemischt(), _mit_bogen(_gemischt(), zweiter_bogen),
        schreiber=(
            _brief_zu("de/web", "Leitete zehn Teams."),
            _brief_zu(zweiter_bogen, "Neu."),
        ),
        pruefer=(gemischt, OHNE_BEFUND),
    )

    assert status["state"] == "freigabe"
    assert ("auswertung", "zur_auswahl", "auswahl") in _wege(fall)
    _, zweite = fall.uebergaben()
    assert f"- {zur_auswahl}" in zweite
    vorher, nachher = fall.uebergaben(SCHREIBER_TEXT)
    assert f"## Bogen {zweiter_bogen}" in nachher
    rest = nachher.removeprefix(vorher.rstrip())
    for text in (
        f"## Befunde zum letzten Brief\n\n- {zum_brief}",
        "## Dein letzter Brief",
        "Leitete zehn Teams.",
    ):
        assert (text in nachher) is mitgegeben, text
    if mitgegeben:
        assert "Leitete zehn Teams." in rest.partition(
            "## Dein letzter Brief"
        )[2]
    assert "Neu." in (fall.ausgabe / "anschreiben.md").read_text("utf-8")


def test_nach_hinweis_sieht_der_schreiber_letzten_brief_auch_zu_anderem_bogen(
    mehrere,
):
    fall = mehrere
    fall.starte(
        _gemischt(), _mit_bogen(_gemischt(), "en/web"),
        schreiber=(
            _brief_zu("de/web", "Erster Brief."), _brief_zu("en/web", "Neu."),
        ),
        pruefer=(OHNE_BEFUND,) * 2,
    )

    status = _aendere(fall, ERSTER)

    assert status["state"] == "freigabe"
    vorher, nachher = fall.uebergaben(SCHREIBER_TEXT)
    assert "## Bogen de/web" in vorher
    assert "## Bogen en/web" in nachher
    assert ERSTER in _hinweisblock(nachher)
    assert "Erster Brief." in nachher.partition("## Dein letzter Brief")[2]
    assert "## Befunde zum letzten Brief" not in nachher
    assert "Neu." in (fall.ausgabe / "anschreiben.md").read_text("utf-8")


def test_mischfall_nach_hinweis_schreibt_frisch_zum_anderen_bogen(mehrere):
    fall = mehrere
    zum_brief = "„Leitete zehn Teams“ fehlt."
    gemischt = _pruefung(
        {"ziel": "auswahl", "befund": "Freier Text ist unbelegt."},
        {"ziel": "brief", "befund": zum_brief},
    )
    fall.starte(
        _gemischt(), _gemischt(), _mit_bogen(_gemischt(), "en/web"),
        schreiber=(
            _brief_zu("de/web", "Erster Brief."),
            _brief_zu("de/web", "Leitete zehn Teams."),
            _brief_zu("en/web", "Neu."),
        ),
        pruefer=(OHNE_BEFUND, gemischt, OHNE_BEFUND),
    )

    status = _aendere(fall, ERSTER)

    assert status["state"] == "freigabe"
    assert ("auswertung", "zur_auswahl", "auswahl") in _wege(fall)
    _, nach_hinweis, nach_mischfall = fall.uebergaben(SCHREIBER_TEXT)
    assert "Erster Brief." in nach_hinweis.partition(
        "## Dein letzter Brief"
    )[2]
    assert "## Bogen en/web" in nach_mischfall
    assert ERSTER in _hinweisblock(nach_mischfall)
    for text in (
        "## Dein letzter Brief", "Leitete zehn Teams.", "Erster Brief.",
        "## Befunde zum letzten Brief", zum_brief,
    ):
        assert text not in nach_mischfall, text
    assert "Neu." in (fall.ausgabe / "anschreiben.md").read_text("utf-8")


def test_korrekturtext_verlangt_nur_beanstandete_saetze_und_ersetzungen():
    auftrag = " ".join(_abschnitt(KORREKTUR_TEXT, "Auftrag:").split())
    saetze = [s for s in re.split(r"(?<=[.!?])\s+", auftrag) if s.strip()]
    text = " ".join(KORREKTUR_TEXT.split())

    assert 1 <= len(saetze) <= 3
    for teil in ("Ändere nur die Sätze, die die Befunde unten beanstanden",
                 "Schreibe den Brief nicht neu", "erfinde nichts",
                 "Antworte nur mit Ersetzungen und email_neu."):
        assert teil in auftrag, teil
    assert (
        '{"event": "done", "ersetzungen": [{"alt": "…", "neu": "…"}], '
        '"email_neu": null}'
    ) in text
    assert "plaetze" not in text
    assert set(re.findall(r'"(\w+)":', text)) == {
        "event", "ersetzungen", "alt", "neu", "email_neu",
    }
    ablauf = tomllib.loads(ABLAUF.read_text("utf-8"))
    for zustand in ablauf["state"]:
        if zustand["id"] in ("ueberarbeitung", "nachbesserung"):
            assert zustand["operation"][0]["template"] == "korrektur"
            assert zustand["answer_schema"]["required"] == [
                "ersetzungen", "email_neu",
            ]
            assert zustand["answer_schema"]["properties"]["ersetzungen"][
                "minItems"] == 0
    schreiber = " ".join(SCHREIBER_TEXT.split())
    assert ("Den ganzen Brief schreibst du nur in der ersten Näherung und "
            "nach einem Hinweis; Korrekturen nach der Prüfung laufen über "
            "ersetzungen.") in schreiber


@dataclass
class _Kontext:
    inputs: dict
    workdir: Path = Path()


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
        "befunde": [{"ziel": "brief", "befund": "B."}],
        "bogen": "anschreiben", "runde": runde,
        "korrekturrunden": korrekturrunden,
    }))

    assert (ergebnis["event"], ergebnis["runde"]) == (ereignis, runde + 1)


@pytest.mark.parametrize(
    ("befunde", "ereignis"),
    [([], "ok"), ([{"ziel": "auswahl", "befund": "A."}], "zur_auswahl")],
)
def test_auswertung_ohne_befund_zum_brief_zaehlt_nicht(befunde, ereignis):
    from bewerbung_ops import auswerten

    ergebnis = auswerten(_Kontext({
        "befunde": befunde, "bogen": "anschreiben", "runde": 1,
        "korrekturrunden": 1,
    }))

    assert (ergebnis["event"], ergebnis["runde"]) == (ereignis, 1)


def test_anwenden_ersetzt_nur_alt_und_laesst_den_rest_wortgleich():
    from bewerbung_ops import anwenden

    ergebnis = anwenden(_Kontext({
        "plaetze": ERSTER_BRIEF, "runde": 1, "korrekturrunden": 1,
        "email": OHNE_EMAIL, "email_neu": None,
        "ersetzungen": [
            {"alt": UNBELEGT, "neu": "Ich half Teams."},
            {"alt": "gern.", "neu": "genau."},
        ],
    }))

    assert ergebnis == {
        "event": "done", "ersetzung_befunde": [], "email": OHNE_EMAIL,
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
        "email": OHNE_EMAIL, "email_neu": None,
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


def test_readme_beschreibt_vier_rollen_und_kosten():
    readme = " ".join((WURZEL / "README.md").read_text("utf-8").split())
    rollen = readme.partition("## Rollen und Kosten")[2].partition(" ## ")[0]

    for teil in ("`auswaehler`", "`schreiber`", "`pruefer`", "`korrektor`",
                 "`--max-zeichen`", "`korrekturrunden`", "`max_agent_calls`",
                 "Ein Ersetzungsfehler zählt keine Runde"):
        assert teil in rollen, teil


# E-Mail im Brief (bewerbung-wml.41.2)

KENNZAHL = "BW-2026-17"
ADRESSE = "bewerbung@beispielwerk.example"
STELLENTITEL = "Softwareentwicklung (w/m/d)"
AUSSCHLUSS = "Bewerbungen per E-Mail können wir nicht berücksichtigen."
MIT_EMAIL = {
    "kanal": "email", "fundstelle": None, "an": ADRESSE,
    "kennzahl": KENNZAHL, "stellentitel": STELLENTITEL,
    "betreff": f"Bewerbung als {STELLENTITEL}, Kennzahl {KENNZAHL}",
    "text": (
        "Sehr geehrte Damen und Herren,\n\nanbei meine Bewerbung mit "
        "Anschreiben und Lebenslauf.\n\nMit freundlichen Grüßen\n"
        "{{kontakt.name}}\n{{kontakt.telefon}}"
    ),
}
AUSGESCHLOSSEN = {
    "kanal": "ausgeschlossen", "fundstelle": AUSSCHLUSS, "an": None,
    "kennzahl": None, "stellentitel": None, "betreff": None, "text": None,
}
FREMDE_ADRESSE = {**MIT_EMAIL, "an": "jobs@anderswo.example"}
ADRESSBEFUND = (
    "E-Mail: Adresse 'jobs@anderswo.example' steht nicht wörtlich in der "
    "Stelle."
)


def _stelle_ergaenzen(ordner, *zeilen):
    """Erfundene Angaben zur E-Mail an die Stelle anhängen."""
    _anhaengen(ordner / "stelle.md", "\n" + "\n".join(zeilen) + "\n")


def _stelle_mit_adresse(ordner):
    _stelle_ergaenzen(
        ordner, f"Kennzahl: {KENNZAHL}", f"Bewerbungen bitte an {ADRESSE}.",
    )


def _email_md(fall):
    return fall.ausgabe / "email.md"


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
    _stelle_mit_adresse(ordner)
    _stelle_ergaenzen(ordner, AUSSCHLUSS)
    return ordner


def _brief_ablegen(ordner, email, plaetze=None):
    from types import SimpleNamespace

    from bewerbung_ops import brief_ablegen, lesen

    daten = {
        **lesen(SimpleNamespace(workdir=ordner, inputs={})),
        "bogen": "anschreiben", "email": email,
        "plaetze": plaetze or _brief()["plaetze"],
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

    assert "email" in schema["required"]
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


# E-Mail in Korrekturrunden (bewerbung-wml.41.3)

ZWEITE_EMAIL = {
    **MIT_EMAIL,
    "text": (
        "Sehr geehrte Damen und Herren,\n\nanbei Anschreiben und "
        "Lebenslauf zur ausgeschriebenen Stelle.\n\nMit freundlichen "
        "Grüßen\n{{kontakt.name}}"
    ),
}
DRITTE_EMAIL = {
    **MIT_EMAIL,
    "text": (
        "Guten Tag,\n\nim Anhang finden Sie meine Bewerbung.\n\n"
        "Freundliche Grüße\n{{kontakt.name}}\n{{kontakt.telefon}}"
    ),
}
EMAILBLOCK = "## E-Mail des Briefs: email"


def _email_text(email):
    from bewerbung_ops.email import email_text

    return email_text(email)


def _emailblock(uebergabe):
    """Die E-Mail aus dem Block email einer Übergabe, sonst ``None``."""
    if EMAILBLOCK not in uebergabe:
        return None
    teil = uebergabe.partition(EMAILBLOCK)[2].partition("\n## ")[0]
    return yaml.safe_load(teil)


@pytest.mark.parametrize(
    ("paare", "email_neu"),
    [
        (((UNBELEGT, "Ich arbeite gern im Team."),), ZWEITE_EMAIL),
        (((UNBELEGT, "Ich arbeite gern im Team."),), None),
        ((), ZWEITE_EMAIL),
    ],
    ids=["objekt", "null", "nur-email"],
)
def test_korrekturrunde_zeigt_und_uebernimmt_die_email(fall, paare,
                                                       email_neu):
    _stelle_mit_adresse(fall.ordner)

    status = fall.starte(
        _antwort(),
        schreiber=(
            _brief(ERSTER_BRIEF, email=MIT_EMAIL),
            _ersetzung(*paare, email_neu=email_neu),
        ),
        pruefer=(_befund("brief", "Erster."), OHNE_BEFUND),
    )

    assert status["state"] == "freigabe"
    assert ("anwenden", "done", "brief_ablage") in _wege(fall)
    (brief,) = fall.uebergaben(SCHREIBER_TEXT)
    (korrektur,) = fall.uebergaben(KORREKTUR_TEXT)
    assert EMAILBLOCK not in brief
    assert _emailblock(korrektur) == MIT_EMAIL
    erwartet = MIT_EMAIL if email_neu is None else email_neu
    assert _email_md(fall).read_text("utf-8") == _email_text(erwartet)
    plaetze = dict(ERSTER_BRIEF)
    for alt, neu in paare:
        plaetze["bezug"] = plaetze["bezug"].replace(alt, neu)
    assert _abgelegt(fall)[1] == _brief_text(plaetze)


def test_email_eines_neuen_briefs_gilt_nach_spaeterer_runde_mit_null(gross):
    _stelle_mit_adresse(gross.ordner)
    gross.starte(
        _antwort(), _antwort(),
        schreiber=(
            _brief(ERSTER_BRIEF, email=MIT_EMAIL),
            _ersetzung((UNBELEGT, "Neu."), email_neu=ZWEITE_EMAIL),
            _brief(ERSTER_BRIEF, email=DRITTE_EMAIL),
            _ersetzung((UNBELEGT, "Neu."), email_neu=None),
        ),
        pruefer=(
            _befund("brief", "Erster."), OHNE_BEFUND,
            _befund("brief", "Zweiter."), OHNE_BEFUND,
        ),
    )
    assert _email_md(gross).read_text("utf-8") == _email_text(ZWEITE_EMAIL)

    status = _aendere(gross, "Kürzer.")

    assert status["state"] == "freigabe"
    wege = _wege(gross)
    assert [w[0] for w in wege].count("anwenden") == 2
    assert "nachbesserung" not in [w[0] for w in wege]
    assert _email_md(gross).read_text("utf-8") == _email_text(DRITTE_EMAIL)
    # Nach dem Hinweis zeigt der Brief die E-Mail, die zuletzt galt.
    erster, zweiter = gross.uebergaben(SCHREIBER_TEXT)
    assert _emailblock(erster) is None
    assert _emailblock(zweiter) == ZWEITE_EMAIL
    _, spaetere = gross.uebergaben(KORREKTUR_TEXT)
    assert _emailblock(spaetere) == DRITTE_EMAIL


def test_runde_ohne_ersetzung_und_ohne_email_ist_befund(fall):
    from bewerbung_ops import KEINE_AENDERUNG

    _stelle_mit_adresse(fall.ordner)

    # Ohne dritte Antwort des Schreibers hält der mock-Executor; mit
    # gezählter Runde stünde er in nachbesserung (korrekturrunden 1).
    status = fall.starte(
        _antwort(),
        schreiber=(_brief(ERSTER_BRIEF, email=MIT_EMAIL), _ersetzung()),
        pruefer=(_befund("brief", "Erster."),),
    )

    assert status["state"] == "ueberarbeitung"
    wege = _wege(fall)
    assert ("anwenden", "ueberarbeiten", "ueberarbeitung") in wege
    assert "nachbesserung" not in [w[0] for w in wege]
    assert _abgelegt(fall)[1] == _brief_text(ERSTER_BRIEF)
    assert _email_md(fall).read_text("utf-8") == _email_text(MIT_EMAIL)
    erste, zweite = fall.uebergaben(KORREKTUR_TEXT)
    assert KEINE_AENDERUNG not in erste
    fehler = zweite.partition("## Befunde zu deinen letzten Ersetzungen")[2]
    assert KEINE_AENDERUNG in fehler
    assert _emailblock(zweite) == MIT_EMAIL
    plaetze = zweite.partition("## Plätze des Briefs")[2]
    assert yaml.safe_load(plaetze.partition("\n## ")[0]) == ERSTER_BRIEF
    assert len(fall.uebergaben(PRUEFER_TEXT)) == 1


@pytest.mark.parametrize(
    ("ersetzungen", "email_neu", "plaetze", "email"),
    [
        ([], ZWEITE_EMAIL, ERSTER_BRIEF, ZWEITE_EMAIL),
        ([{"alt": UNBELEGT, "neu": "Neu."}], None,
         {**ERSTER_BRIEF, "bezug": "Neu. Ich mag Python."}, MIT_EMAIL),
        ([{"alt": UNBELEGT, "neu": "Neu."}], ZWEITE_EMAIL,
         {**ERSTER_BRIEF, "bezug": "Neu. Ich mag Python."}, ZWEITE_EMAIL),
    ],
    ids=["nur-email", "nur-ersetzung", "beides"],
)
def test_anwenden_uebernimmt_email_neu_sonst_die_geltende(
    ersetzungen, email_neu, plaetze, email,
):
    from bewerbung_ops import anwenden

    ergebnis = anwenden(_Kontext({
        "plaetze": ERSTER_BRIEF, "runde": 1, "korrekturrunden": 1,
        "email": MIT_EMAIL, "email_neu": email_neu,
        "ersetzungen": ersetzungen,
    }))

    assert ergebnis == {
        "event": "done", "plaetze": plaetze, "email": email,
        "ersetzung_befunde": [],
    }


@pytest.mark.parametrize(
    ("ersetzungen", "email_neu", "befund"),
    [
        ([], None, "ersetzungen ist leer und email_neu null"),
        ([{"alt": "Fehlt.", "neu": "x"}], ZWEITE_EMAIL, "alt steht 0-mal"),
    ],
    ids=["nichts", "fehler-mit-email"],
)
@pytest.mark.parametrize(
    ("runde", "ereignis"), [(1, "ueberarbeiten"), (2, "nachbessern")],
)
def test_anwenden_mit_befund_laesst_plaetze_und_email(
    ersetzungen, email_neu, befund, runde, ereignis,
):
    from bewerbung_ops import anwenden

    ergebnis = anwenden(_Kontext({
        "plaetze": ERSTER_BRIEF, "runde": runde, "korrekturrunden": 1,
        "email": MIT_EMAIL, "email_neu": email_neu,
        "ersetzungen": ersetzungen,
    }))

    assert ergebnis["event"] == ereignis
    assert (ergebnis["plaetze"], ergebnis["email"]) == (
        ERSTER_BRIEF, MIT_EMAIL,
    )
    (gefunden,) = ergebnis["ersetzung_befunde"]
    assert befund in gefunden


def test_korrekturrunden_verlangen_email_neu_wie_email_oder_null():
    ablauf = tomllib.loads(ABLAUF.read_text("utf-8"))
    zustaende = {z["id"]: z for z in ablauf["state"]}
    email = zustaende["brief"]["answer_schema"]["properties"]["email"]

    for name in ("ueberarbeitung", "nachbesserung"):
        zustand = zustaende[name]
        neu = zustand["answer_schema"]["properties"]["email_neu"]
        assert "email_neu" in zustand["answer_schema"]["required"]
        assert neu["type"] == ["object", "null"]
        assert {k: v for k, v in neu.items() if k != "type"} == {
            k: v for k, v in email.items() if k != "type"
        }
        operation = zustand["operation"][0]
        assert {"use": "email"} in operation["context"]
        assert operation["input"]["email"] == "brief"
    anwenden = ablauf["op"]["anwenden"]
    assert {"email", "email_neu"} <= set(anwenden["input"])
    assert anwenden["output"]["email"] == ["email"]
    text = " ".join(KORREKTUR_TEXT.split())
    assert ("Betrifft ein Befund die E-Mail, gib sie in email_neu ganz neu "
            "an") in text
    assert "Sonst ist email_neu null." in text


# E-Mail sichtbar: Prüfer, Freigabe, Rollentexte, README (bewerbung-wml.41.4)

PRUEFER_EMAIL = "\n## E-Mail\n"
FREIGABE_MIT_EMAIL = "Die E-Mail liegt in ausgabe/email.md."
FREIGABE_AUSGESCHLOSSEN = "Keine E-Mail: Die Stelle schließt sie aus."
FREIGABE_OHNE_ANSCHREIBEN = "Keine E-Mail: Es gibt kein Anschreiben."
FREIGABE_ZEILEN = (
    FREIGABE_MIT_EMAIL, FREIGABE_AUSGESCHLOSSEN, FREIGABE_OHNE_ANSCHREIBEN,
)


def _pruefer_email(uebergabe):
    """Die E-Mail aus dem Abschnitt E-Mail beim Prüfer, sonst ``None``."""
    if PRUEFER_EMAIL not in uebergabe:
        return None
    teil = uebergabe.partition(PRUEFER_EMAIL)[2].partition("\n## ")[0]
    return yaml.safe_load(teil)


def _freigabe_zeilen(meldung):
    """Welche der Zeilen zur E-Mail die Freigabe-Meldung nennt."""
    rest = meldung.removeprefix(FREIGABE_TEXT.rstrip())
    return [zeile for zeile in FREIGABE_ZEILEN if zeile in rest]


def _eben(text):
    return " ".join(text.split())


def test_pruefer_sieht_die_email_mit_betreff_an_und_text(fall):
    _stelle_mit_adresse(fall.ordner)

    status = fall.starte(_antwort(), schreiber=(_brief(email=MIT_EMAIL),))

    assert status["state"] == "freigabe"
    (pruefung,) = fall.uebergaben(PRUEFER_TEXT)
    email = _pruefer_email(pruefung)
    assert email == MIT_EMAIL
    assert (email["an"], email["betreff"], email["text"]) == (
        ADRESSE, MIT_EMAIL["betreff"], MIT_EMAIL["text"],
    )
    # Das Anschreiben bleibt der Schluss der Übergabe.
    gebaut = pruefung.partition("## Anschreiben")[2]
    assert gebaut.strip() == _abgelegt(fall)[1].strip()


def test_pruefer_sieht_ohne_bogen_keine_email_auch_keine_alte(gross):
    _stelle_mit_adresse(gross.ordner)
    gross.starte(
        _antwort(), _ohne_bogen(),
        schreiber=(_brief(email=MIT_EMAIL),), pruefer=(OHNE_BEFUND,) * 2,
    )

    _aendere(gross, "Ohne Anschreiben.")

    erste, zweite = gross.uebergaben(PRUEFER_TEXT)
    assert _pruefer_email(erste) == MIT_EMAIL
    assert _pruefer_email(zweite) is None
    assert "kein Anschreiben" in zweite.partition("## Anschreiben")[2]


def test_pruefer_sieht_nach_korrekturrunde_die_neue_email(fall):
    _stelle_mit_adresse(fall.ordner)

    status = fall.starte(
        _antwort(),
        schreiber=(
            _brief(ERSTER_BRIEF, email=MIT_EMAIL),
            _ersetzung(email_neu=ZWEITE_EMAIL),
        ),
        pruefer=(_befund("brief", "Erster."), OHNE_BEFUND),
    )

    assert status["state"] == "freigabe"
    erste, zweite = fall.uebergaben(PRUEFER_TEXT)
    assert _pruefer_email(erste) == MIT_EMAIL
    assert _pruefer_email(zweite) == ZWEITE_EMAIL


def test_freigabe_nennt_email_md(fall):
    _stelle_mit_adresse(fall.ordner)

    fall.starte(_antwort(), schreiber=(_brief(email=MIT_EMAIL),))

    assert _email_md(fall).exists()
    (meldung,) = fall.uebergaben(FREIGABE_TEXT)
    assert _freigabe_zeilen(meldung) == [FREIGABE_MIT_EMAIL]


def test_freigabe_sagt_dass_die_stelle_email_ausschliesst(fall):
    _stelle_ergaenzen(fall.ordner, AUSSCHLUSS)

    fall.starte(_antwort(), schreiber=(_brief(email=AUSGESCHLOSSEN),))

    assert not _email_md(fall).exists()
    (meldung,) = fall.uebergaben(FREIGABE_TEXT)
    assert _freigabe_zeilen(meldung) == [FREIGABE_AUSGESCHLOSSEN]


def test_freigabe_ohne_bogen_keine_email_trotz_alter_email(gross):
    _stelle_mit_adresse(gross.ordner)
    gross.starte(
        _antwort(), _ohne_bogen(),
        schreiber=(_brief(email=MIT_EMAIL),), pruefer=(OHNE_BEFUND,) * 2,
    )
    (erste,) = gross.uebergaben(FREIGABE_TEXT)
    assert _freigabe_zeilen(erste) == [FREIGABE_MIT_EMAIL]

    status = _aendere(gross, "Ohne Anschreiben.")

    assert status["state"] == "freigabe"
    meldung = gross.uebergaben(FREIGABE_TEXT)[-1]
    assert _freigabe_zeilen(meldung) == [FREIGABE_OHNE_ANSCHREIBEN]
    assert "kein Anschreiben" in meldung


def test_freigabe_liest_die_email_aus_den_laufdaten():
    ablauf = tomllib.loads(ABLAUF.read_text("utf-8"))
    zustaende = {z["id"]: z for z in ablauf["state"]}
    eingang = zustaende["freigabe"]["operation"][0]["input"]
    assert eingang["email"] == {"from": "brief", "optional": True}


def test_texte_nennen_den_begleittext_und_die_pruefung_der_email():
    schreiber = _eben(SCHREIBER_TEXT)
    pruefer = _eben(PRUEFER_TEXT)
    freigabe = _eben(FREIGABE_TEXT)

    assert "Begleittext mit drei bis vier Sätzen" in schreiber
    assert "Brief und Lebenslauf liegen als Anlage bei." in schreiber
    assert "Stellentitel wie in der Anzeige" in schreiber
    assert "Kennzahl, Adresse und Stellentitel stehen wörtlich" in schreiber
    assert "nur als {{kontakt.FELD}}" in schreiber
    assert '"email": {' in schreiber
    assert ("Prüfe jede Tatsache über die Person im Begleittext der E-Mail "
            "wie im Anschreiben gegen die gebaute Fassung und die Belege."
            ) in pruefer
    assert ("Nennt die Stelle eine Kennzahl oder eine Adresse oder schließt "
            "sie E-Mail aus, und die E-Mail übergeht das, ist das ein Befund "
            "mit ziel brief.") in pruefer
    assert "- ausgabe/email.md" in FREIGABE_TEXT
    assert ("email.md fehlt, wenn die Stelle E-Mail ausschließt oder es "
            "kein Anschreiben gibt.") in freigabe


def test_readme_beschreibt_email_md_pruefungen_und_einsetzen():
    readme = _eben((WURZEL / "README.md").read_text("utf-8"))

    assert "`ausgabe/email.md`" in readme
    assert ("Sie fehlt, wenn die Stelle E-Mail ausschließt oder es kein "
            "Anschreiben gibt") in readme
    for feld in ("`kanal`", "`fundstelle`", "`an`", "`kennzahl`",
                 "`stellentitel`", "`betreff`", "`text`"):
        assert feld in readme, feld
    assert "Vor der Ablage prüft das Programm" in readme
    assert "stehen wörtlich in der Stelle" in readme
    assert ("Das Skript ersetzt die Platzhalter in `anschreiben.md`, "
            "`lebenslauf.yaml` und `email.md`") in readme


# Korrekturrunde ohne neue E-Mail (bewerbung-wml.44)

ERSETZUNG_NULL = (UNBELEGT, "Ich arbeite gern im Team.")
PRUEFERFOLGE = (_befund("brief", "Erster."), OHNE_BEFUND)


def test_ueberarbeitung_mit_email_neu_null_laesst_ausgeschlossene_email_aus(
        fall):
    status = fall.starte(
        _antwort(),
        schreiber=(_brief(ERSTER_BRIEF), _ersetzung(ERSETZUNG_NULL)),
        pruefer=PRUEFERFOLGE,
    )

    assert status["state"] == "freigabe"
    assert ("anwenden", "done", "brief_ablage") in _wege(fall)
    assert not _email_md(fall).exists()
    assert "Ich arbeite gern im Team." in _abgelegt(fall)[1]


def test_ueberarbeitung_mit_email_neu_null_behaelt_die_email_md(fall):
    _stelle_mit_adresse(fall.ordner)

    status = fall.starte(
        _antwort(),
        schreiber=(
            _brief(ERSTER_BRIEF, email=MIT_EMAIL),
            _ersetzung(ERSETZUNG_NULL),
        ),
        pruefer=PRUEFERFOLGE,
    )

    assert status["state"] == "freigabe"
    assert _email_md(fall).read_text("utf-8") == _email_text(MIT_EMAIL)


def test_ueberarbeitung_mit_neuer_email_legt_sie_ab(fall):
    _stelle_mit_adresse(fall.ordner)

    status = fall.starte(
        _antwort(),
        schreiber=(
            _brief(ERSTER_BRIEF, email=MIT_EMAIL),
            _ersetzung(ERSETZUNG_NULL, email_neu=ZWEITE_EMAIL),
        ),
        pruefer=PRUEFERFOLGE,
    )

    assert status["state"] == "freigabe"
    assert _email_md(fall).read_text("utf-8") == _email_text(ZWEITE_EMAIL)


def test_korrektor_mit_email_neu_null_behaelt_die_email_der_runde_davor(fall):
    _stelle_mit_adresse(fall.ordner)

    status = fall.starte(
        _antwort(),
        schreiber=(
            _brief(ERSTER_BRIEF, email=MIT_EMAIL),
            _ersetzung(ERSETZUNG_NULL, email_neu=ZWEITE_EMAIL),
        ),
        korrektor=(_ersetzung((ZWEITER_SATZ, "Ich prüfe genau.")),),
        pruefer=(
            _befund("brief", "Erster."), _befund("brief", "Zweiter."),
            OHNE_BEFUND,
        ),
    )

    assert status["state"] == "freigabe"
    assert ("nachbesserung", "done", "anwenden") in _wege(fall)
    assert _email_md(fall).read_text("utf-8") == _email_text(ZWEITE_EMAIL)


@pytest.mark.parametrize("rolle", ["schreiber", "korrektor"])
def test_antwort_ohne_email_neu_lehnt_die_antwortpruefung_ab(fall, rolle):
    ohne = _ersetzung(ERSETZUNG_NULL)
    del ohne["email_neu"]
    runden = {
        "schreiber": {
            "schreiber": (_brief(ERSTER_BRIEF), ohne),
            "pruefer": PRUEFERFOLGE,
        },
        "korrektor": {
            "schreiber": (_brief(ERSTER_BRIEF), _ersetzung(ERSETZUNG_NULL)),
            "korrektor": (ohne,),
            "pruefer": (
                _befund("brief", "Erster."), _befund("brief", "Zweiter."),
                OHNE_BEFUND,
            ),
        },
    }[rolle]

    status = fall.starte(_antwort(), **runden)

    assert status["state"] == (
        "ueberarbeitung" if rolle == "schreiber" else "nachbesserung"
    )
    abgelehnt = [
        zeile for zeile in _ereignisse(fall)
        if zeile["event"] == "protocol_error"
    ]
    assert "email_neu" in abgelehnt[0]["reason"]
    # Die abgelehnte Antwort erreicht anwenden nicht.
    assert [w[0] for w in _wege(fall)].count("anwenden") == (
        0 if rolle == "schreiber" else 1
    )
