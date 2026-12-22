"""Anschreiben-Bögen: Plätze prüfen und das Anschreiben zusammensetzen.

Ein Bogen ist fester Text mit freien Plätzen ``{{frei.NAME}}``. Die KI
wählt einen Bogen und füllt seine Plätze; das Programm setzt zusammen.
Kontakt-Platzhalter wie ``{{kontakt.name}}`` bleiben stehen.

Bögen in Sprachordnern binden Bausteine mit ``{{baustein.NAME}}`` ein,
etwa Kopf, Gruß und Vermerk. Ein Baustein kennt nur Kontakt- und
Link-Platzhalter, die stehen bleiben, und die Felder der Bewerbung; das
Programm setzt ihn erst in der Ablage ein.

In Bögen und Bausteinen von Sprachordnern gelten die Felder
``{{bewerbung.titel}}`` und ``{{bewerbung.datum}}``; die Ablage setzt sie
nach den Bausteinen ein.
"""

import re

PLATZ = re.compile(r"\{\{frei\.([a-z0-9_]+)\}\}")
_FREI = re.compile(r"\{\{\s*frei\b[^{}]*\}\}")
LINK = re.compile(r"\{\{link\.([a-z0-9_]+)\}\}")
KONTAKT = re.compile(r"\{\{kontakt\.([a-z0-9_]+)\}\}")
BAUSTEIN = re.compile(r"\{\{baustein\.([a-z0-9_]+)\}\}")
_BAUSTEIN = re.compile(r"\{\{\s*baustein\b[^{}]*\}\}")
BEWERBUNG = re.compile(r"\{\{bewerbung\.(titel|datum)\}\}")
_BEWERBUNG = re.compile(r"\{\{\s*bewerbung\b[^{}]*\}\}")
_KLAMMERN = re.compile(r"\{\{[^{}]*\}\}")
# Die Stellen eines Bogens, an denen ein fertiger Brief abweichen darf.
_OFFEN = re.compile(r"\{\{(?:frei\.([a-z0-9_]+)|bewerbung\.datum)\}\}")


def plaetze(bogen):
    """Namen der Plätze im Bogen, jeder einmal, in Reihenfolge."""
    return list(dict.fromkeys(PLATZ.findall(bogen)))


def bogen_pruefen(bogen, dateiname, bausteine=False):
    """Jeder Platz im Bogen hat einen gültigen Namen; sonst ValueError.

    Mit ``bausteine`` (Bogen in einem Sprachordner) hat auch jeder
    Baustein einen gültigen Namen, und jedes Feld der Bewerbung ist
    ``{{bewerbung.titel}}`` oder ``{{bewerbung.datum}}``; sonst ist jeder
    Baustein und jedes Feld ein Fehler.
    """
    for treffer in _FREI.finditer(bogen):
        if not PLATZ.fullmatch(treffer.group()):
            raise ValueError(
                f"{dateiname}: Platz {treffer.group()} ist ungültig; ein "
                "Platz heißt {{frei.NAME}}, NAME aus Kleinbuchstaben, "
                "Ziffern und Unterstrich."
            )
    for treffer in _BAUSTEIN.finditer(bogen):
        if not bausteine:
            raise ValueError(
                f"{dateiname}: Baustein {treffer.group()} geht nur in "
                "einem Bogen in einem Sprachordner wie anschreiben/de/."
            )
        if not BAUSTEIN.fullmatch(treffer.group()):
            raise ValueError(
                f"{dateiname}: Baustein {treffer.group()} ist ungültig; "
                "ein Baustein heißt {{baustein.NAME}}, NAME aus "
                "Kleinbuchstaben, Ziffern und Unterstrich."
            )
    for treffer in _BEWERBUNG.finditer(bogen):
        if not bausteine:
            raise ValueError(
                f"{dateiname}: Feld {treffer.group()} geht nur in einem "
                "Bogen in einem Sprachordner, anschreiben/<sprache>/."
            )
        if not BEWERBUNG.fullmatch(treffer.group()):
            raise ValueError(
                f"{dateiname}: Feld {treffer.group()} ist ungültig; es "
                "gibt nur {{bewerbung.titel}} und {{bewerbung.datum}}."
            )


def genannte_bausteine(bogen):
    """Namen der Bausteine im Bogen, jeder einmal, in Reihenfolge."""
    return list(dict.fromkeys(BAUSTEIN.findall(bogen)))


def befunde(boegen, anschreiben):
    """Wahl und Plätze prüfen; eine leere Liste heißt in Ordnung."""
    name, gefuellt = anschreiben["bogen"], anschreiben["plaetze"]
    if name is None:
        if gefuellt:
            fremd = ", ".join(gefuellt)
            return [f"Anschreiben: Ohne Bogen (null) gibt es keine Plätze; fremd: {fremd}."]
        return []
    return bogen_befunde(boegen, name) or plaetze_befunde(
        boegen, name, gefuellt
    )


def bogen_sprache_befunde(boegen, name, sprache):
    """Ein Bogen aus dem Sprachordner einer anderen Sprache ist ein Befund.

    Ein Bogen ohne Sprachordner ist sprachneutral. Gibt es zur Sprache der
    Bewerbung gar keinen Bogen, kann der Auswähler das nicht beheben: Dann
    hält der Lauf beim Menschen, bis der Ablauf übersetzen kann
    (bewerbung-wml.67).
    """
    ordner, schraeg, _ = (name or "").partition("/")
    if name not in boegen or not schraeg or ordner == sprache:
        return []
    passend = [b for b in boegen if b.startswith(f"{sprache}/")]
    if not passend:
        raise ValueError(
            f"Die Bewerbung ist in der Sprache {sprache}, unter "
            f"anschreiben/{sprache}/ fehlt aber ein Bogen"
        )
    return [(
        f"Bogen {name} ist nicht in der Sprache der Bewerbung ({sprache}); "
        f"möglich: {', '.join(passend)}."
    )]


def bogen_befunde(boegen, name):
    """Den Bogen ``name`` gibt es, oder ``name`` ist ``None``."""
    if name is None or name in boegen:
        return []
    bekannt = ", ".join(boegen)
    return [f"Anschreiben: Bogen {name} gibt es nicht; vorhanden: {bekannt}."]


def plaetze_befunde(boegen, name, gefuellt):
    """Jeder Platz des Bogens ``name`` gefüllt, kein anderer genannt."""
    erwartet = plaetze(boegen[name])
    ergebnis = [
        f"Anschreiben: Platz {platz} im Bogen {name} ist nicht gefüllt."
        for platz in erwartet
        if platz not in gefuellt
    ]
    for platz, text in gefuellt.items():
        if platz not in erwartet:
            ergebnis.append(
                f"Anschreiben: Platz {platz} ist kein Platz des Bogens "
                f"{name}."
            )
        elif not text.strip():
            ergebnis.append(f"Anschreiben: Platz {platz} ist leer.")
        elif "{{" in text or "}}" in text:
            ergebnis.append(
                f"Anschreiben: Platz {platz} enthält doppelte geschweifte "
                "Klammern."
            )
    return ergebnis


def zusammensetzen(boegen, anschreiben):
    """Fertiger Text oder ``None`` ohne Bogen; prüft nicht.

    Ein Durchgang: Eingesetzter Text wird nicht noch einmal gelesen.
    """
    name = anschreiben["bogen"]
    if name is None:
        return None
    gefuellt = anschreiben["plaetze"]
    return PLATZ.sub(
        lambda treffer: gefuellt.get(treffer[1], treffer[0]), boegen[name]
    )


def baustein_pruefen(text):
    """Text mit Inhalt, jeder Platzhalter ``{{kontakt.FELD}}``,
    ``{{link.NAME}}``, ``{{bewerbung.titel}}`` oder
    ``{{bewerbung.datum}}``; sonst ValueError mit dem fehlerhaften
    Platzhalter."""
    if not text.strip():
        raise ValueError("Der Baustein ist leer.")
    for treffer in _KLAMMERN.finditer(text):
        platzhalter = treffer.group()
        if not any(
            muster.fullmatch(platzhalter)
            for muster in (LINK, KONTAKT, BEWERBUNG)
        ):
            raise ValueError(
                f"Platzhalter {platzhalter} ist ungültig; in einem Baustein "
                "gelten nur {{kontakt.FELD}}, {{link.NAME}} (Namen aus "
                "Kleinbuchstaben, Ziffern und Unterstrich), "
                "{{bewerbung.titel}} und {{bewerbung.datum}}."
            )
    # split statt sub: Die Reste sollen nicht zusammenwachsen.
    for rest in _KLAMMERN.split(text):
        if "{{" in rest or "}}" in rest:
            raise ValueError(
                "Der Baustein enthält doppelte geschweifte Klammern ohne "
                "Gegenstück."
            )


def bausteine_einsetzen(anschreiben, bausteine):
    """Je ``{{baustein.NAME}}`` den Baustein ohne Rand-Zeilenenden.

    Ein Durchgang: Eingesetzter Text wird nicht noch einmal gelesen.
    """
    return BAUSTEIN.sub(
        lambda treffer: bausteine[treffer[1]].strip("\r\n"), anschreiben
    )


def felder(text):
    """Namen der Felder der Bewerbung im Text, jedes einmal."""
    return list(dict.fromkeys(BEWERBUNG.findall(text)))


def felder_einsetzen(anschreiben, werte):
    """Je ``{{bewerbung.NAME}}`` den Wert aus ``werte``; ``werte`` liefert
    den Text zu einem Namen (Aufruf), erst wenn das Feld vorkommt.

    Ein Durchgang: Eingesetzter Text wird nicht noch einmal gelesen.
    """
    return BEWERBUNG.sub(lambda treffer: werte(treffer[1]), anschreiben)


def brief_zuordnen(boegen, name, bausteine, titel, text):
    """Plätze des von Hand geänderten Briefs ``text`` zum Bogen ``name``.

    Der Brief hat die Form von ``ausgabe/anschreiben.md``: fester Text,
    Bausteine und Titel stehen wie im Bogen; das Datum ist beliebig, die
    Ablage setzt es neu. Passt er nicht, ``ValueError`` ohne Brieftext.
    """
    if name not in boegen:
        raise ValueError(f"Bogen {name} gibt es nicht")
    ordner = name.rpartition("/")[0]
    vorlage = bausteine_einsetzen(boegen[name], bausteine.get(ordner, {}))
    # Der Titel steht fest; das Datum bleibt als Platzhalter offen.
    vorlage = felder_einsetzen(
        vorlage,
        lambda feld: titel if feld == "titel" else "{{bewerbung.datum}}",
    )
    gefuellt = _plaetze_lesen(vorlage.rstrip("\n"), text.rstrip("\n"), name)
    gefunden = plaetze_befunde(boegen, name, gefuellt)
    if gefunden:
        raise ValueError(" ".join(gefunden))
    return gefuellt


def _plaetze_lesen(vorlage, text, name):
    """Text je Platz: Der feste Text der ``vorlage`` trennt die Plätze.

    Jeder Platz endet beim ersten Vorkommen des folgenden festen Texts,
    der letzte vor dem Schluss des Briefs; so bleibt die Suche linear.
    Grenzen Plätze nur mit Leerraum aneinander, kann der Brief mehrere
    Grenzen haben: Das ist ein Fehler, keine Vermutung.
    """
    teile = _OFFEN.split(vorlage)
    feste, offene = teile[::2], teile[1::2]
    abweichung = f"Der Brief passt nicht zum Bogen {name}: "
    if not text.startswith(feste[0]) or (not offene and text != feste[0]):
        raise ValueError(abweichung + "Der feste Anfang ist geändert.")
    gefuellt, ab = {}, len(feste[0])
    for nummer, (platz, fest) in enumerate(zip(offene, feste[1:]), 1):
        stelle = "dem Datum" if platz is None else f"dem Platz {platz}"
        if nummer == len(offene):
            bis = len(text) - len(fest) if text.endswith(fest) else -1
        else:
            erstes = len(text) - len(text[ab:].lstrip())
            bis = text.find(fest, erstes + 1)
            _nachbarn_pruefen(
                text, erstes, (feste, offene), nummer - 1, abweichung
            )
        if bis <= ab:
            raise ValueError(
                f"{abweichung}Der feste Text nach {stelle} fehlt oder ist "
                "geändert."
            )
        inhalt = text[ab:bis]
        if platz is None and "\n" in inhalt:
            raise ValueError(abweichung + "Die Zeile des Datums ist geändert.")
        if platz is not None and gefuellt.setdefault(platz, inhalt) != inhalt:
            raise ValueError(
                f"{abweichung}Der Platz {platz} steht mehrfach im Bogen, "
                "aber mit verschiedenem Text."
            )
        ab = bis + len(fest)
    return gefuellt


def _nachbarn_pruefen(text, erstes, vorlage, nummer, abweichung):
    """Fehler, wenn die Grenze zwischen aneinandergrenzenden Plätzen offen ist.

    Plätze, zwischen denen nur Leerraum steht, bilden eine Reihe; geprüft
    wird an ihrem Anfang. Hat der Brief dort mehr Trennstellen (der Leerraum
    nach dem ersten Platz) als der Bogen Grenzen, kann das Einlesen nicht
    sagen, wo ein Platz endet; es nennt die Plätze statt zu raten.
    ``nummer`` zählt die Plätze ab 0; ``vorlage`` ist (feste, offene).
    """
    feste, offene = vorlage
    if nummer and _grenzt_an(feste, offene, nummer - 1):
        return
    reihe = _reihe(feste, offene, nummer)
    if len(reihe) < 2:
        return
    schluss = feste[reihe[-1] + 1]
    if reihe[-1] == len(offene) - 1:
        ende = len(text) - len(schluss) if text.endswith(schluss) else -1
    else:
        ende = text.find(schluss, erstes + 1)
    trenner = feste[nummer + 1]
    grenzen = sum(1 for platz in reihe[:-1] if feste[platz + 1] == trenner)
    if ende > erstes and text[erstes:ende].strip().count(trenner) > grenzen:
        namen = " und ".join(offene[platz] for platz in reihe)
        raise ValueError(
            f"{abweichung}Die Plätze {namen} grenzen aneinander; wo einer "
            "endet, ist nicht zu erkennen. Der Bogen braucht festen Text "
            "zwischen ihnen."
        )


def _reihe(feste, offene, nummer):
    """Nummern der Plätze ab ``nummer``, die nur mit Leerraum aneinandergrenzen."""
    reihe = [nummer]
    while _grenzt_an(feste, offene, reihe[-1]):
        reihe.append(reihe[-1] + 1)
    return reihe


def _grenzt_an(feste, offene, nummer):
    """Folgt auf Platz ``nummer`` nur Leerraum und dann ein weiterer Platz?"""
    return (
        nummer + 1 < len(offene)
        and None not in (offene[nummer], offene[nummer + 1])
        and not feste[nummer + 1].strip()
    )
