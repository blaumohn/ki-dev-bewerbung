"""Läufe der echten bewerbung.toml; nur die Rollen sind mocks."""

import json
import os
import re
import subprocess
from dataclasses import dataclass
from pathlib import Path

import pytest
import tomllib
import yaml

WURZEL = Path(__file__).resolve().parent.parent
ABLAUF = WURZEL / "bewerbung.toml"
BEISPIELE = WURZEL / "beispiele"
EINGABEDATEIEN = ["stelle.md", "lebenslauf.yaml", "vorlage.md"]
KONTAKT = yaml.safe_load(
    (BEISPIELE / "kontakt.yaml").read_text("utf-8")
)["kontakt"]
VORLAGE = (BEISPIELE / "fall" / "vorlage.md").read_text("utf-8")
PLATZHALTER = re.findall(r"\{\{[^{}]*\}\}", VORLAGE)
VORLAGEN = WURZEL / "templates" / "bewerbung"
ROLLENTEXT = (VORLAGEN / "entwerfer.txt").read_text("utf-8")
PRUEFER_TEXT = (VORLAGEN / "pruefer.txt").read_text("utf-8")


def _pruefung(*befunde):
    return {"event": "done", "befunde": list(befunde)}


OHNE_BEFUND = _pruefung()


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

    def rufe(self, *argumente):
        """``ki-dev -f bewerbung.toml``; liefert Status und Verbrauch."""
        ergebnis = _befehl(
            ["ki-dev", "-f", str(ABLAUF), *argumente,
             "--runs-dir", str(self.laeufe)],
            self.env, self.ordner,
        )
        return json.loads(ergebnis.stdout)

    def starte(self, *antworten, pruefer=(OHNE_BEFUND,)):
        """Lauf mit den Antworten des Entwerfers und des Prüfers."""
        profil = self.laeufe.parent / "profil.toml"
        rollen = {"entwerfer": antworten, "pruefer": pruefer}
        profil.write_text(_profil(self.ordner, rollen), "utf-8")
        return self.rufe(
            "start", self.bead, "--profile", str(profil),
            "--run-id", "lauf",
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
    ]
    for rolle, antworten in rollen.items():
        zeilen += [
            f"[{rolle}]",
            'executor = "mock"',
            f"answers = {text([json.dumps(a) for a in antworten])}",
        ]
    return "\n".join([*zeilen, ""])


@pytest.fixture
def fall(tmp_path):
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
         "--bead-title", "Bewerbung", *kopien],
        env, tmp_path,
    )
    bead = re.search(r"Vorgang: (\S+)", angelegt.stdout)[1]
    _befehl(
        ["bd", "update", bead, "--description", "Erfundene Bewerbung."],
        env, ordner,
    )
    return Fall(ordner, laeufe, bead, env)


def _antwort(text="Entwurf.", wert=5, beleg="profil.jahre_python",
             anschreiben=None):
    if anschreiben is None:
        anschreiben = re.sub(r"<[^<>]+>", text, VORLAGE)
    aussage = {"text": text, "beleg": beleg, "wert": wert}
    return {
        "event": "done",
        "vorschlag": {"aussagen": [aussage]},
        "anschreiben": anschreiben,
    }


def _ohne_telefon():
    return _antwort(
        anschreiben=VORLAGE.replace("{{kontakt.telefon}}", "")
    )


def _mit_fax():
    return _antwort(anschreiben=VORLAGE + "{{kontakt.fax}}\n")


def _abgelegt(fall):
    vorschlag = (fall.ausgabe / "vorschlag.yaml").read_text("utf-8")
    anschreiben = (fall.ausgabe / "anschreiben.md").read_text("utf-8")
    return yaml.safe_load(vorschlag), anschreiben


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


def test_lauf_haelt_zur_freigabe_mit_abgelegtem_entwurf(fall):
    antwort = _antwort()

    status = fall.starte(antwort)

    assert (status["status"], status["state"]) == (
        "awaiting_input", "freigabe",
    )
    vorschlag, anschreiben = _abgelegt(fall)
    assert vorschlag == antwort["vorschlag"]
    assert anschreiben == antwort["anschreiben"]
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
        (_antwort(beleg="profil.jahre_java"), "profil.jahre_java fehlt"),
        (_antwort(wert=7), "nicht 7"),
        (_ohne_telefon(), "fehlt der Platzhalter {{kontakt.telefon}}"),
        (_mit_fax(), "fremden Platzhalter {{kontakt.fax}}"),
    ],
    ids=["beleg-fehlt", "wert-falsch", "platzhalter-fehlt",
         "platzhalter-fremd"],
)
def test_korrektur_geht_mit_befund_zum_entwerfer(fall, schlecht, befund):
    gut = _antwort("Zweiter Entwurf.")

    status = fall.starte(schlecht, gut)

    assert status["state"] == "freigabe"
    assert _abgelegt(fall) == (gut["vorschlag"], gut["anschreiben"])
    erste, zweite = fall.uebergaben()
    assert befund not in erste
    assert befund in zweite
    # Nur der zweite Entwurf kam zum Prüfer.
    (pruefung,) = fall.uebergaben(PRUEFER_TEXT)
    assert "Zweiter Entwurf." in pruefung
    assert _gefundene_kontaktwerte(fall.laufordner, fall.ausgabe) == []


@pytest.mark.parametrize(
    "schlecht",
    [_antwort(wert=7), _ohne_telefon(), _mit_fax()],
    ids=["wert-falsch", "platzhalter-fehlt", "platzhalter-fremd"],
)
def test_bei_korrektur_schreibt_die_ablage_nichts(fall, schlecht):
    # Ohne zweite Antwort hält der mock-Executor im Zustand entwurf.
    status = fall.starte(schlecht)

    assert status["state"] == "entwurf"
    assert not fall.ausgabe.exists()
    assert fall.uebergaben(PRUEFER_TEXT) == []


def _liste_als_wert():
    # Der Wert gleicht dem Eintrag; nur die Listenform ist unzulässig.
    return _antwort(
        beleg="kenntnisse.datenbanken", wert=["PostgreSQL", "SQLite"]
    )


def test_liste_als_wert_wird_nicht_abgelegt(fall):
    status = fall.starte(_liste_als_wert())

    assert status["state"] == "entwurf"
    assert not fall.ausgabe.exists()
    abgelehnt = [
        zeile for zeile in _ereignisse(fall)
        if zeile["event"] == "protocol_error"
    ]
    assert "wert" in abgelehnt[0]["reason"]


def test_listenelement_ist_als_wert_belegbar(fall):
    element = _antwort(beleg="kenntnisse.datenbanken.0", wert="PostgreSQL")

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


def test_datum_im_lebenslauf_ist_als_text_belegbar(fall):
    daten = fall.ordner / "lebenslauf.yaml"
    daten.write_text("abschluss: 2020-03-01\n", "utf-8")

    status = fall.starte(_antwort(beleg="abschluss", wert="2020-03-01"))

    assert status["state"] == "freigabe"


def test_uebergabe_enthaelt_nur_rollentext_und_falldaten(fall):
    fall.starte(_antwort(wert=7), _antwort())

    erste, zweite = fall.uebergaben()

    stelle = (BEISPIELE / "fall" / "stelle.md").read_text("utf-8")
    lebenslauf = yaml.safe_load(
        (BEISPIELE / "fall" / "lebenslauf.yaml").read_text("utf-8")
    )
    rest = erste.removeprefix(ROLLENTEXT.rstrip())
    vor_daten, _, daten_und_vorlage = rest.partition("## Lebenslauf-Daten")
    daten, _, vorlage = daten_und_vorlage.partition("## Vorlage")
    assert vor_daten.strip() == f"## Stelle\n\n{stelle.strip()}"
    assert yaml.safe_load(daten) == lebenslauf
    assert vorlage.strip() == VORLAGE.strip()
    befunde = zweite.removeprefix(erste.rstrip()).strip()
    assert re.fullmatch(
        r"## Befunde zum letzten Entwurf\n\n- [^\n]+", befunde
    )


def test_befunde_des_pruefers_gehen_zum_entwerfer(fall):
    schlecht, gut = _antwort("Erfundenes."), _antwort("Zweiter Entwurf.")
    befunde = ["„Leitete zehn Teams“ fehlt.", "„Spricht Dänisch“ fehlt."]

    status = fall.starte(
        schlecht, gut, pruefer=(_pruefung(*befunde), OHNE_BEFUND)
    )

    assert (status["status"], status["state"]) == (
        "awaiting_input", "freigabe",
    )
    erste, zweite = fall.uebergaben()
    rest = zweite.removeprefix(erste.rstrip()).strip().splitlines()
    assert rest == [
        "## Befunde zum letzten Entwurf", "",
        *(f"- {befund}" for befund in befunde),
    ]
    _, zweite_pruefung = fall.uebergaben(PRUEFER_TEXT)
    assert "Zweiter Entwurf." in zweite_pruefung
    assert "Erfundenes." not in zweite_pruefung
    assert befunde[0] not in zweite_pruefung
    assert _abgelegt(fall) == (gut["vorschlag"], gut["anschreiben"])
    assert _gefundene_kontaktwerte(fall.laufordner, fall.ausgabe) == []


def test_freigabe_erst_nach_pruefung_ohne_befund(fall):
    entwuerfe = [_antwort(f"Entwurf {n}.") for n in (1, 2, 3)]
    pruefungen = (
        _pruefung("Erster Befund."),
        _pruefung("Zweiter Befund."),
    )

    # Ohne dritte Prüferantwort hält der mock-Executor in pruefung.
    status = fall.starte(*entwuerfe, pruefer=pruefungen)

    assert status["state"] == "pruefung"
    assert len(fall.uebergaben()) == 3
    assert "Entwurf 3." in fall.uebergaben(PRUEFER_TEXT)[-1]


@pytest.mark.parametrize(
    "antwort",
    [
        {"event": ereignis, "befunde": befunde}
        for ereignis in ("ok", "korrektur")
        for befunde in ([], ["Unbelegt."])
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


def test_pruefer_ist_eigene_rolle_und_liest_nur():
    ablauf = tomllib.loads(ABLAUF.read_text("utf-8"))
    (entwurf,), (pruefung,) = (
        zustand["operation"] for zustand in ablauf["state"]
        if zustand["id"] in ("entwurf", "pruefung")
    )

    assert entwurf["role"] == "entwerfer"
    assert pruefung["role"] == "pruefer"
    assert pruefung["session"] == "fresh"
    assert ablauf["roles"]["pruefer"] == {
        "beads": "none", "worktree": "read", "purpose": "review",
    }


def test_pruefer_uebergabe_enthaelt_nur_rollentext_und_entwurf(fall):
    antwort = _antwort()

    fall.starte(antwort)

    (uebergabe,) = fall.uebergaben(PRUEFER_TEXT)
    (entwerfer,) = fall.uebergaben()
    falldaten = entwerfer.removeprefix(ROLLENTEXT.rstrip()).strip()
    rest = uebergabe.removeprefix(PRUEFER_TEXT.rstrip()).strip()
    # Stelle, Lebenslauf-Daten und Vorlage wie beim Entwerfer.
    assert rest.startswith(falldaten)
    entwurf = rest.removeprefix(falldaten).strip()
    kopf, _, inhalt = entwurf.partition("## Entwurf: vorschlag")
    vorschlag, _, anschreiben = inhalt.partition("## Entwurf: anschreiben")
    assert kopf == ""
    assert yaml.safe_load(vorschlag) == antwort["vorschlag"]
    assert anschreiben.strip() == antwort["anschreiben"].strip()


def test_rollentext_des_pruefers_verlangt_befunde_und_nur_done(fall):
    fall.starte(_antwort())

    (uebergabe,) = fall.uebergaben(PRUEFER_TEXT)
    auftrag = " ".join(uebergabe.partition("## Stelle")[0].split())
    for satz in (
        (
            "besteht aus vorschlag und anschreiben. Prüfe beide nur gegen "
            "die Lebenslauf-Daten"
        ),
        (
            "vorschlag: Prüfe bei jeder Aussage, ob text zu beleg und wert "
            "passt."
        ),
        (
            "anschreiben: Prüfe, ob jede Aussage über die Person durch die "
            "Lebenslauf-Daten belegt ist."
        ),
        (
            "Jede unbelegte Aussage ist ein eigener Befund. Zitiere sie "
            "darin wörtlich."
        ),
        '{"event": "done", "befunde": []}',
        '{"event": "done", "befunde": ["…"]}',
    ):
        assert satz in auftrag
    assert set(re.findall(r'"event": "(\w+)"', auftrag)) == {"done"}
    assert not re.search(r"\b(ok|korrektur)\b", auftrag)
