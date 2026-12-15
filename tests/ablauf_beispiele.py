"""Gemeinsame Beispieldaten und Hilfen der Lauftests nach Thema."""

import json
import shutil
import tomllib
from dataclasses import dataclass
from datetime import date
from pathlib import Path

from ablauf_hilfen import (
    BEISPIELE,
    BOEGEN,
    OHNE_EMAIL,
    VORLAGEN,
    _ablauf_schreiben,
    _antwort,
    _ereignisse,
    _nur_auswahl,
    _pruefung,
    _text,
)

from bewerbung_ops.anschreiben import (
    bausteine_einsetzen,
    plaetze,
    zusammensetzen,
)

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


SPRACHEN = tomllib.loads(
    (BEISPIELE.parent / "bewerbung" / "sprachen.toml").read_text("utf-8")
)["sprachen"]


TITEL = "Bewerbung 0001"


def _eingabe_schreiben(ordner, titel=TITEL):
    """Wie der Startbefehl: Ablauf, Sprachen und Titel unter eingabe/."""
    _ablauf_schreiben(ordner)
    eingabe = ordner / "eingabe"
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


ERSTER = "Anschreiben kürzer, drei Absätze."


def _aendere(fall, hinweis):
    return fall.rufe(
        "resume", "lauf", "--answer",
        json.dumps({"event": "aendern", "hinweis": hinweis}),
    )


def _hinweisblock(uebergabe):
    return uebergabe.partition("## Hinweis des Menschen")[2]


FREIGABE_TEXT = (VORLAGEN / "freigabe.txt").read_text("utf-8")


def _sprachantwort(bogen):
    antwort = _gemischt()
    antwort["anschreiben"] = {
        "bogen": bogen,
        "plaetze": dict.fromkeys(plaetze(MEHRBOEGEN[bogen]), "Text."),
    }
    return antwort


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
    daten["runde"] = ergebnis["runde"]
    ergebnis = brief_ablegen(SimpleNamespace(workdir=ordner, inputs=daten))
    assert ergebnis["event"] == "done", ergebnis
    return eingelesen, (ordner / "ausgabe" / "anschreiben.md").read_text(
        "utf-8"
    )


def _anhaengen(datei, text):
    datei.write_text(datei.read_text("utf-8") + text, "utf-8")


def _befund(ziel, befund):
    return _pruefung({"ziel": ziel, "befund": befund})


def _wege(fall):
    return [
        (e["state"], e["event"], e["target"]) for e in _ereignisse(fall)
        if e["flow"] == "bewerbung"
    ]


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


@dataclass
class _Kontext:
    inputs: dict
    workdir: Path = Path()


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


def _stelle_ergaenzen(ordner, *zeilen):
    """Erfundene Angaben zur E-Mail an die Stelle anhängen."""
    _anhaengen(ordner / "stelle.md", "\n" + "\n".join(zeilen) + "\n")


def _stelle_mit_adresse(ordner):
    _stelle_ergaenzen(
        ordner, f"Kennzahl: {KENNZAHL}", f"Bewerbungen bitte an {ADRESSE}.",
    )


def _email_md(fall):
    return fall.ausgabe / "email.md"


ZWEITE_EMAIL = {
    **MIT_EMAIL,
    "text": (
        "Sehr geehrte Damen und Herren,\n\nanbei Anschreiben und "
        "Lebenslauf zur ausgeschriebenen Stelle.\n\nMit freundlichen "
        "Grüßen\n{{kontakt.name}}"
    ),
}
