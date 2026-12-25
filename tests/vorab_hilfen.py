"""Testhilfen zu den Vorabfragen: gestellte Antworten und der Halt."""

import json
import re
import shlex
import subprocess

import yaml
from eingabe_hilfen import WURZEL


class VorabHalt:
    """Der Halt der Vorabfragen für ``Fall`` (mit ``rufe``)."""

    def beantworte_vorab(self, *antworten):
        """Am Halt der Vorabfragen; ohne ``antworten`` alles weggelassen."""
        return self.rufe(
            "resume", "lauf", "--answer",
            json.dumps({"event": "answered", "answers": list(antworten)}),
        )


def _vorab_antwort(ordner, *sources, **weitere):
    """Vorschlag der Vorabfragen; ohne ``sources`` zwei gültige Verweise."""
    sources = sources or _gueltige_sources(ordner)
    motivation = {
        "text": "Warum dieses Unternehmen?",
        "suggestions": [
            {"text": f"Ich nenne Grund {n}.", "source": source}
            for n, source in enumerate(sources, 1)
        ],
    }
    return {"event": "done", "proposal": {"motivation": motivation, **weitere}}


def _gueltige_sources(ordner):
    """Zwei Verweise auf die erste Fassung des Falls."""
    einzeln = ordner / "lebenslauf.yaml"
    fassungen = [einzeln] if einzeln.exists() else sorted(
        (ordner / "lebenslauf").glob("*.yaml")
    )
    try:
        datei = fassungen[0]
        schluessel = list(yaml.safe_load(datei.read_text("utf-8")))
    except (IndexError, yaml.YAMLError, UnicodeDecodeError):
        # Ein solcher Lauf hält schon beim Einlesen.
        return ("ungelesen:x", "ungelesen:y")
    return tuple(f"{datei.stem}:{k}" for k in (schluessel[0], schluessel[-1]))


def _mit_vorab(auswahl, ordner, vorab, nach):
    """Die Antworten auf den Frage-Aufruf hinter die Antwort der Auswahl.

    ``vorab`` wie bei ``Fall.starte``: ``None`` fügt nichts ein, eine Liste
    ersetzt die gültige Antwort. ``nach`` ist der Index der Antwort der
    Auswahl davor, ohne Angabe die erste mit Bogen.
    """
    if vorab is None:
        return auswahl
    fragen = vorab if isinstance(vorab, list) else [_vorab_antwort(ordner)]
    if nach is None:
        nach = next(
            (i for i, a in enumerate(auswahl) if a.get("bogen") is not None),
            None,
        )
    if nach is None:
        # Ohne Auswahl (revise) ist der Frage-Aufruf der erste.
        return auswahl or fragen
    return [*auswahl[:nach + 1], *fragen, *auswahl[nach + 1:]]


# Die Antwort auf den Frage-Aufruf in den Läufen über ``python -m bewerbung``.
VORAB = _vorab_antwort(WURZEL / "beispiele" / "fall")


def mit_vorab(anwender, argumente, lauf):
    """Der Befehl ``lauf`` eines Anwenders, samt Vorabfragen.

    Am Halt der Vorabfragen wird alles weggelassen; die Ausgabe endet dann
    mit dem Stand danach. Bei ``revise --hinweis`` ohne ``--lebenslauf``
    wäre der Frage-Aufruf der erste an den Auswähler; es gibt ihn nur zu
    einem Datensatz ohne ``pre_answers``.
    """
    profil = anwender.config / "profil.toml"
    vorher = profil.read_text("utf-8") if profil.is_file() else None
    fragt_zuerst = (
        argumente[:1] == ("revise",) and "--hinweis" in argumente
        and "--lebenslauf" not in argumente
    )
    if fragt_zuerst and vorher is not None:
        kopf = '[auswaehler]\nexecutor = "mock"\nanswers = ['
        antwort = json.dumps(json.dumps(VORAB), ensure_ascii=False)
        profil.write_text(
            vorher.replace(kopf, f"{kopf}{antwort}, "), "utf-8"
        )
    try:
        ergebnis = lauf()
    finally:
        if vorher is not None:
            profil.write_text(vorher, "utf-8")
    davor, klammer, stand = ergebnis.stdout.partition("\n{")
    # Nur start und revise enden mit dem Stand ihres Laufs.
    if argumente[:1] not in (("start",), ("revise",)) or not klammer or (
        json.loads(f"{{{stand}")["state"] != "pre_question"
    ):
        return ergebnis
    zeile = re.search(
        r"^Vorabfragen beantworten: (.*)$", davor, re.MULTILINE,
    )[1]
    befehl = shlex.split(zeile)
    befehl[befehl.index("--answer") + 1] = json.dumps(
        {"event": "answered", "answers": []}
    )
    weiter = subprocess.run(
        befehl, cwd=WURZEL, env=anwender.env, capture_output=True,
        text=True, check=False, timeout=180,
    )
    assert weiter.returncode == 0, weiter.stderr
    ergebnis.stdout = f"{davor}\n{weiter.stdout}"
    return ergebnis
