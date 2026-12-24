"""Gemeinsame Hilfen der Lauftests: Fallordner, Läufe und Antworten."""

import json
import os
import re
import subprocess
from dataclasses import dataclass
from pathlib import Path

import yaml
from blind_hilfen import OHNE_EINDRUCK
from eingabe_hilfen import _ablauf_schreiben, _sprachen_schreiben
from vorab_hilfen import VORAB, VorabHalt, _mit_vorab, mit_vorab  # noqa: F401

from bewerbung_ops.anschreiben import (
    plaetze,
    zusammensetzen,
)
from bewerbung_ops.anschreiben import (
    plaetze as plaetze_von,
)
from bewerbung_ops.letter_check import read_letter_questions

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


def _pruefung(*befunde, unsupported=()):
    return {
        "event": "done", "befunde": list(befunde),
        "unsupported": list(unsupported),
    }


def _unsupported(target, quote):
    return {"target": target, "quote": quote}


OHNE_BEFUND = _pruefung()


def _letter_check(*alarme, zitat="."):
    """Antwort des Brief-Lesers: Alarm bei den ``alarme`` (ids), sonst
    keiner. Ein yes zitiert ``zitat``; es muss in einem Platz stehen."""
    antworten = []
    for frage in read_letter_questions():
        alarm_antwort = frage["alarm_on"]
        ruhig = "no" if alarm_antwort == "yes" else "yes"
        antwort = alarm_antwort if frage["id"] in alarme else ruhig
        antworten.append({
            "id": frage["id"], "answer": antwort,
            "quote": zitat if antwort == "yes" else "",
        })
    return {"event": "done", "letter_answers": antworten}


# Genug Antworten für jeden Durchgang eines Tests, in dem niemand die
# Fragenliste beachtet.
OHNE_ALARM = (_letter_check(),) * 6


LEBENSLAUF = yaml.safe_load(
    (BEISPIELE / "fall" / "lebenslauf.yaml").read_text("utf-8")
)


PLATZ = "lebenslauf:motivation"


STATIONEN = "lebenslauf:berufserfahrung"


PUNKTE = "lebenslauf:berufserfahrung.0.stellen.0.punkte"


@dataclass
class Fall(VorabHalt):
    """Fallordner, Vorgang und Umgebung eines Testlaufs."""

    ordner: Path
    laeufe: Path
    bead: str
    env: dict

    @property
    def ausgabe(self):
        return self.ordner / "ausgabe"

    @property
    def confirmed_file(self):
        """Wie der Startbefehl: die Datei dieser Bewerbung im Datenordner."""
        return self.ordner.parent / "confirmed" / "0001.yaml"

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
               korrektor=(), uebersetzer=(), letter_checker=OHNE_ALARM,
               blind_reader=OHNE_EINDRUCK, ordner=None, vorab=True,
               vorab_nach=None):
        """Lauf mit den Antworten von Auswahl, Schreiber, Prüfer,
        Korrektor, Brief-Leser (ohne Angabe ohne Alarm) und Leser ohne
        Vorwissen.

        Die Vorabfragen (``vorab``, ``vorab_nach``: ``_mit_vorab``) gehen
        mit allem weggelassen weiter; nur bei ``vorab=True``.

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
        auswahl = _mit_vorab(auswahl, self.ordner, vorab, vorab_nach)
        rollen = {
            "auswaehler": auswahl, "schreiber": schreiber,
            "pruefer": pruefer, "korrektor": korrektor, "uebersetzer": uebersetzer,
            "letter_checker": letter_checker,
            "blind_reader": blind_reader,
        }
        profil.write_text(_profil(self.ordner, rollen), "utf-8")
        status = self.rufe(
            "start", self.bead, "--profile", str(profil),
            "--run-id", "lauf", ordner=ordner,
        )
        if vorab is True and status["state"] == "pre_question":
            return self.beantworte_vorab()
        return status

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
    # ki-dev trägt --runs-dir unter XDG_DATA_HOME ein: nie in den Ordner des
    # Benutzers.
    env["XDG_DATA_HOME"] = str(tmp_path / "xdg")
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
    _ablauf_schreiben(ordner)
    _sprachen_schreiben(ordner)
    return Fall(ordner, laeufe, bead, env)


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
    """Die Antwort der Auswahl: ``anschreiben`` wird zu ``bogen``.

    Ohne eigene ``sprache`` gilt die des Bogens, sonst ``de``.
    """
    if not isinstance(antwort.get("anschreiben"), dict):
        return antwort
    auswahl = {k: v for k, v in antwort.items() if k != "anschreiben"}
    bogen = antwort["anschreiben"].get("bogen")
    ordner, schraeg, _ = str(bogen).partition("/")
    return {
        "sprache": ordner if schraeg else "de", **auswahl, "bogen": bogen,
    }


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
