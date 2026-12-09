"""Kontaktdaten in die fertige Ausgabe einer Bewerbung einsetzen; ohne KI.

Diese Datei steht für sich: Sie braucht nur Python ab 3.11 und PyYAML,
mit --schema zusätzlich jsonschema. Führe eine eigene Kopie aus, die du
vorher gelesen hast. Sie bleibt trotz mehr als 400 Zeilen eine Datei
(Leitlinie Überschaubarkeit): Mehrere Dateien erschwerten das Lesen.

Eingänge im Ausgabeordner sind anschreiben.md, lebenslauf.yaml und
email.md; jeder darf fehlen, aber nicht alle.

Die Kontaktdatei hat den Aufbau von kontaktdaten.schema.json der
Karriere-Vorlage: name, ort, email, telefon, freiwillig linkedin. ort
darf Text oder eine Sprachkarte sein; eingesetzt wird default oder der
einzige Wert.

Link-Platzhalter wie {{link.ablauf}} brauchen keinen Wert: Ohne --link
bleiben sie stehen, das Skript nennt sie. --link NAME=URL ersetzt sie;
ein erneuter Aufruf mit --ueberschreiben ersetzt sie auch später.
"""

import argparse
import errno
import functools
import json
import os
import re
import stat
import sys
import tempfile
from pathlib import Path

try:
    import yaml
except ImportError:
    sys.exit(
        "Fehler: PyYAML fehlt. Installiere es mit "
        "„python3 -m pip install pyyaml“ oder als Paket python3-yaml."
    )

ANSCHREIBEN_DATEI = "anschreiben.md"
LEBENSLAUF_DATEI = "lebenslauf.yaml"
EMAIL_DATEI = "email.md"
KONTAKT_DATEI = "kontakt.yaml"
KONTAKTDATEN_DATEI = "kontaktdaten.yaml"
SPRACHKARTE = "ort"
EIGENER_ORDNER = "ki-dev-bewerbung"

DEMO_KONTAKT = {
    "name": "Demo Beispielname",
    "ort": "Demostadt",
    "email": "demo@example.org",
    "telefon": "+49 000 0000000",
    "linkedin": "https://www.linkedin.com/in/demo-beispiel",
}

_PLATZHALTER = re.compile(r"\{\{[^{}]*\}\}")
_LINK = re.compile(r"\{\{link\.([a-z0-9_]+)\}\}")
_LINKNAME = re.compile(r"[a-z0-9_]+")


class Abbruch(Exception):
    """Meldung für den Menschen; enthält nie einen Kontaktwert."""


def main():
    argumente = _argumente()
    try:
        _ausfuehren(argumente)
    except Abbruch as fehler:
        sys.exit(f"Fehler: {fehler}")
    except OSError as fehler:
        sys.exit(f"Fehler: {fehler.filename}: {fehler.strerror}")


def _argumente():
    parser = argparse.ArgumentParser(
        description="Platzhalter wie {{kontakt.telefon}} durch die "
        "eigenen Kontaktdaten ersetzen."
    )
    parser.add_argument(
        "ausgabeordner",
        metavar="AUSGABEORDNER",
        help="Ordner mit anschreiben.md, lebenslauf.yaml und/oder email.md",
    )
    parser.add_argument(
        "--ziel",
        metavar="ORDNER",
        help="hier entsteht je Bewerbung ein eigener Unterordner",
    )
    parser.add_argument(
        "--schema",
        metavar="PFAD",
        help="Kontaktdatei gegen dieses JSON-Schema prüfen (braucht jsonschema)",
    )
    parser.add_argument(
        "--ueberschreiben",
        action="store_true",
        help="bestehende Dateien im Ziel ersetzen",
    )
    parser.add_argument(
        "--link",
        action="append",
        default=[],
        metavar="NAME=URL",
        help="{{link.NAME}} durch URL ersetzen; wiederholbar",
    )
    return parser.parse_args()


def _ausfuehren(argumente):
    """Alles prüfen und ersetzen, erst danach schreiben."""
    ausgabe, bewerbung = _ausgabeordner(argumente.ausgabeordner)
    ziel = _zielordner(argumente.ziel, bewerbung)
    links = _links(argumente.link)
    eingang = _eingang_lesen(ausgabe)
    kontakt = _kontakt_lesen()
    if argumente.schema is not None:
        _schema_pruefen(argumente.schema, kontakt)
    werte = _platzhalterwerte(kontakt)
    fertig, offen = _ersetzen(ausgabe, eingang, werte, links)
    fertig[KONTAKTDATEN_DATEI] = _kontaktdaten(kontakt)
    _bestand_pruefen(ziel, fertig, argumente.ueberschreiben)
    try:
        _schreiben(ziel, fertig)
    except OSError as fehler:
        raise Abbruch(
            f"Schreiben nach {ziel} fehlgeschlagen: {fehler.strerror}"
        ) from fehler
    for name in fertig:
        print(f"Geschrieben: {ziel / name}")
    if offen:
        print("Stehen geblieben, ersetzen mit --link NAME=URL: " + ", ".join(offen))


def _links(angaben):
    """Wert je Link-Platzhalter aus den Angaben NAME=URL."""
    links = {}
    for angabe in angaben:
        name, gleich, url = angabe.partition("=")
        if not gleich or not _LINKNAME.fullmatch(name):
            raise Abbruch(
                f"--link {angabe!r}: Erwartet NAME=URL, NAME aus "
                "Kleinbuchstaben, Ziffern und Unterstrich."
            )
        if not url.strip():
            raise Abbruch(f"--link {name}: Die URL ist leer.")
        if "\n" in url or "\r" in url:
            raise Abbruch(f"--link {name}: Die URL enthält ein Zeilenende.")
        if "{{" in url or "}}" in url:
            raise Abbruch(
                f"--link {name}: Die URL enthält doppelte geschweifte Klammern."
            )
        platzhalter = "{{link." + name + "}}"
        if platzhalter in links:
            raise Abbruch(f"--link {name} ist doppelt angegeben.")
        links[platzhalter] = url
    return links


def _ausgabeordner(angabe):
    """Ausgabeordner und der Bewerbungsordner darüber, aufgelöst."""
    if not angabe:
        raise Abbruch("AUSGABEORDNER ist leer.")
    pfad = Path(angabe)
    if pfad.is_symlink():
        raise Abbruch(f"{pfad} ist ein symbolischer Link.")
    if not pfad.is_dir():
        raise Abbruch(f"{pfad} ist kein lesbarer Ordner.")
    ausgabe = _aufgeloest(pfad)
    bewerbung = ausgabe.parent
    if not bewerbung.name:
        raise Abbruch(f"{ausgabe} liegt in keinem Bewerbungsordner.")
    return ausgabe, bewerbung


def _zielordner(angabe, bewerbung):
    if angabe is None:
        basis = _xdg("XDG_DATA_HOME", ".local/share") / EIGENER_ORDNER
    elif angabe:
        basis = Path(angabe)
    else:
        raise Abbruch("--ziel ist leer.")
    ziel = _aufgeloest(basis) / bewerbung.name
    if ziel.is_symlink():
        # Sonst bekäme der fremde Ordner dahinter die Rechte 700.
        raise Abbruch(f"Das Ziel {ziel} ist ein symbolischer Link.")
    for ordner in (ziel, *ziel.parents):
        # samefile erkennt denselben Ordner auch unter anderem Namen.
        if ordner.exists() and ordner.samefile(bewerbung):
            raise Abbruch(f"Das Ziel {ziel} liegt im Bewerbungsordner.")
    if ziel.exists() and not ziel.is_dir():
        raise Abbruch(f"Das Ziel {ziel} ist kein Ordner.")
    return ziel


def _aufgeloest(pfad):
    try:
        return pfad.resolve()
    except (OSError, RuntimeError) as fehler:
        raise Abbruch(f"{pfad} lässt sich nicht auflösen.") from fehler


def _xdg(variable, ersatz):
    """Ordner aus der Variablen. Nur wenn sie fehlt oder leer ist, gilt
    ``ersatz`` im Heimverzeichnis (XDG-Standard); relativ ist ein Fehler."""
    wert = os.environ.get(variable, "")
    if wert and not os.path.isabs(wert):
        raise Abbruch(f"{variable} ist kein absoluter Pfad.")
    if wert:
        return Path(wert)
    try:
        return Path.home() / ersatz
    except RuntimeError as fehler:
        raise Abbruch(
            f"Weder {variable} noch das Heimverzeichnis ist bekannt."
        ) from fehler


def _eingang_lesen(ausgabe):
    """Vorhandene Eingänge: Anschreiben und E-Mail als Text, Lebenslauf
    als Daten."""
    eingang = {}
    for name in (ANSCHREIBEN_DATEI, EMAIL_DATEI):
        text = _datei_lesen(ausgabe / name)
        if text is not None:
            eingang[name] = text
    pfad = ausgabe / LEBENSLAUF_DATEI
    lebenslauf = _datei_lesen(pfad)
    if lebenslauf is not None:
        eingang[LEBENSLAUF_DATEI] = _yaml_zuordnung(pfad, lebenslauf)
    if not eingang:
        raise Abbruch(
            f"In {ausgabe} fehlen {ANSCHREIBEN_DATEI}, {LEBENSLAUF_DATEI} "
            f"und {EMAIL_DATEI}."
        )
    return eingang


def _kontakt_lesen():
    """Kontaktwerte je Feld; ohne Kontaktdatei die Demo-Daten."""
    pfad = _xdg("XDG_CONFIG_HOME", ".config") / EIGENER_ORDNER / KONTAKT_DATEI
    text = _datei_lesen(pfad, geheim=True)
    if text is None:
        print(
            f"ACHTUNG: {pfad} fehlt. Es werden DEMO-DATEN eingesetzt, "
            "keine echten Kontaktdaten.",
            file=sys.stderr,
        )
        return DEMO_KONTAKT
    kontakt = _yaml_zuordnung(pfad, text)
    for feld, wert in kontakt.items():
        _feld_pruefen(pfad, feld, wert)
    return kontakt


def _feld_pruefen(pfad, feld, wert):
    """Handprüfung, damit das Skript ohne jsonschema läuft (Ausnahme nach
    Technikleitlinie „Ausnahmen“)."""
    if not isinstance(feld, str):
        raise Abbruch(f"{pfad}: Ein Feldname ist kein Text.")
    if feld == SPRACHKARTE and isinstance(wert, dict):
        if not wert or not all(
            isinstance(k, str) and isinstance(v, str) for k, v in wert.items()
        ):
            raise Abbruch(
                f"{pfad}: Die Sprachkarte von {feld} braucht Text als "
                "Sprache und als Wert."
            )
    elif not isinstance(wert, str):
        raise Abbruch(
            f"{pfad}: Der Wert von {feld} ist kein Text. "
            "Setze ihn in Anführungszeichen."
        )


def _schema_pruefen(angabe, kontakt):
    """Kontaktwerte gegen das Schema; die Meldung nennt keinen Wert."""
    try:
        # Erst hier: jsonschema bleibt optional, die Kopie läuft ohne.
        import jsonschema
        import referencing
    except ImportError:
        raise Abbruch(
            "--schema braucht jsonschema. Installiere es mit "
            "„python3 -m pip install jsonschema“ oder als Paket "
            "python3-jsonschema."
        ) from None
    if not angabe:
        raise Abbruch("--schema ist leer.")
    schema = _aufgeloest(Path(angabe))
    inhalt = _json_lesen(schema)
    ordner = schema.parent

    def holen(uri):
        # Nur Dateien im Ordner des Schemas oder darunter, nicht ins Netz.
        pfad = _aufgeloest(ordner / uri.removeprefix("file://"))
        if ordner not in pfad.parents:
            raise Abbruch(f"{schema}: $ref {uri} liegt nicht im Ordner.")
        return referencing.Resource.from_contents(_json_lesen(pfad))

    registry = referencing.Registry(retrieve=holen)
    try:
        klasse = jsonschema.validators.validator_for(inhalt)
        klasse.check_schema(inhalt)
        fehler = sorted(
            klasse(inhalt, registry=registry).iter_errors(kontakt),
            key=lambda f: list(f.absolute_path),
        )
    except Abbruch:
        raise
    except Exception:  # noqa: BLE001
        raise Abbruch(f"{schema} ist kein gültiges Schema.") from None
    if fehler:
        raise Abbruch(
            "Die Kontaktdaten verletzen das Schema: "
            + "; ".join(_schemafehler(f) for f in fehler)
        )


def _json_lesen(pfad):
    text = _datei_lesen(pfad)
    if text is None:
        raise Abbruch(f"{pfad} fehlt.")
    try:
        return json.loads(text)
    except ValueError:
        raise Abbruch(f"{pfad} ist kein gültiges JSON.") from None


def _schemafehler(fehler):
    """Weg und Regel, bei required die fehlenden Felder; nie ein Wert."""
    weg = ".".join(map(str, fehler.absolute_path)) or "(Wurzel)"
    meldung = f"bei {weg}: Regel {fehler.validator}"
    if fehler.validator == "required" and isinstance(fehler.instance, dict):
        fehlend = [f for f in fehler.validator_value if f not in fehler.instance]
        meldung += f", es fehlt {', '.join(fehlend)}"
    return meldung


def _datei_lesen(pfad, *, geheim=False):
    """Text der Datei oder None, wenn sie fehlt; folgt keinem Link."""
    try:
        # O_NONBLOCK: Eine benannte Pipe soll das Öffnen nicht anhalten.
        nummer = os.open(pfad, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    except FileNotFoundError:
        return None
    except OSError as fehler:
        if fehler.errno == errno.ELOOP:
            raise Abbruch(f"{pfad} ist ein symbolischer Link.") from fehler
        raise Abbruch(f"{pfad} ist nicht lesbar: {fehler.strerror}") from fehler
    try:
        with os.fdopen(nummer, "rb") as datei:
            modus = os.fstat(datei.fileno()).st_mode
            if not stat.S_ISREG(modus):
                raise Abbruch(f"{pfad} ist keine gewöhnliche Datei.")
            if geheim and modus & (stat.S_IRWXG | stat.S_IRWXO):
                raise Abbruch(
                    f"{pfad} ist für Gruppe oder andere offen. "
                    "Setze die Rechte auf 600."
                )
            return datei.read().decode("utf-8")
    except OSError as fehler:
        raise Abbruch(f"{pfad} ist nicht lesbar: {fehler.strerror}") from fehler
    except UnicodeDecodeError:
        # Ohne Ursache: Sie enthielte den Inhalt der Datei.
        raise Abbruch(f"{pfad} ist kein gültiges UTF-8.") from None


def _yaml_zuordnung(pfad, text):
    try:
        daten = yaml.safe_load(text)
    # PyYAML wirft je nach Tag auch KeyError, IndexError und andere.
    except Exception as fehler:  # noqa: BLE001
        # Nur der Ort: Die Meldung von PyYAML zitiert den Inhalt.
        marke = getattr(fehler, "problem_mark", None)
        ort = f" (Zeile {marke.line + 1})" if marke else ""
        raise Abbruch(f"{pfad} ist kein gültiges YAML{ort}.") from None
    if not isinstance(daten, dict):
        raise Abbruch(f"{pfad} enthält keine YAML-Zuordnung.")
    return daten


def _platzhalterwerte(kontakt):
    """Werte je Platzhalter; ein leerer Wert zählt als fehlend.

    Von einer Sprachkarte gilt default, sonst ihr einziger Wert; mit
    mehreren Werten ohne default hat der Platzhalter keinen Wert.
    """
    werte = {}
    for feld, wert in kontakt.items():
        if isinstance(wert, dict):
            if "default" in wert:
                wert = wert["default"]
            elif len(wert) == 1:
                (wert,) = wert.values()
            else:
                continue
        if wert.strip():
            werte["{{kontakt." + feld + "}}"] = wert
    return werte


def _kontaktdaten(kontakt):
    """Die Kontaktwerte als eigene Datei für die Karriere-Vorlage."""
    try:
        return yaml.safe_dump(kontakt, allow_unicode=True, sort_keys=False).encode(
            "utf-8"
        )
    except UnicodeEncodeError:
        raise Abbruch("Ein Kontaktwert lässt sich nicht als UTF-8 schreiben.") from None


def _ersetzen(ausgabe, eingang, werte, links):
    """Fertiger Inhalt je Datei und die offenen Links; ein fehlender Wert
    bricht ab, ein Link ohne Platzhalter ebenso."""
    merk = {"fehlend": {}, "gesehen": {}, "offen": {}}
    einsetzen = functools.partial(
        _PLATZHALTER.sub, functools.partial(_wert, werte, links, merk)
    )
    fertig = {
        name: _datei_ersetzen(ausgabe, name, inhalt, einsetzen)
        for name, inhalt in eingang.items()
    }
    _vollstaendig_pruefen(links, merk)
    try:
        fertig = {name: text.encode("utf-8") for name, text in fertig.items()}
    except UnicodeEncodeError:
        raise Abbruch("Ein Text lässt sich nicht als UTF-8 schreiben.") from None
    return fertig, merk["offen"]


def _wert(werte, links, merk, treffer):
    """Ersatz für einen Platzhalter, in einem Durchgang: Eingesetztes wird
    nicht noch einmal gelesen. ``merk`` vermerkt, was auffiel."""
    name = treffer.group()
    if name in links:
        merk["gesehen"][name] = None
        return links[name]
    if _LINK.fullmatch(name):
        merk["offen"][name] = None
        return name
    if name not in werte:
        merk["fehlend"][name] = None
    return werte.get(name, name)


def _vollstaendig_pruefen(links, merk):
    if merk["fehlend"]:
        # repr macht Steuerzeichen im Namen sichtbar.
        namen = ", ".join(repr(name) for name in merk["fehlend"])
        raise Abbruch(
            f"Kein Wert für Platzhalter: {namen} (fehlt oder ist leer; "
            "eine Sprachkarte braucht default oder genau einen Wert)"
        )
    ohne = [name for name in links if name not in merk["gesehen"]]
    if ohne:
        raise Abbruch(
            f"Kein Platzhalter für --link: {', '.join(ohne)} steht in keiner Datei."
        )


def _datei_ersetzen(ausgabe, name, inhalt, einsetzen):
    try:
        _klammern_pruefen(name, inhalt)
        if isinstance(inhalt, str):
            return einsetzen(inhalt)
        return yaml.safe_dump(
            _in_texten(inhalt, einsetzen), allow_unicode=True, sort_keys=False
        )
    except Abbruch:
        raise
    # Auch ValueError, etwa bei einer Zahl mit tausenden Stellen.
    except Exception:  # noqa: BLE001
        # Ohne Ursache: Sie könnte Inhalt der Datei zitieren.
        raise Abbruch(f"{ausgabe / name} lässt sich nicht schreiben.") from None


def _klammern_pruefen(name, wert):
    """Kaputte Platzhalter im Eingang finden, auch in Schlüsseln."""
    if isinstance(wert, str):
        # split statt sub: Die Reste sollen nicht zusammenwachsen.
        for rest in _PLATZHALTER.split(wert):
            if "{{" in rest or "}}" in rest:
                raise Abbruch(
                    f"{name} enthält einen kaputten Platzhalter: "
                    "Doppelte geschweifte Klammern ohne Gegenstück."
                )
    elif isinstance(wert, dict):
        for teil in (*wert.keys(), *wert.values()):
            _klammern_pruefen(name, teil)
    elif isinstance(wert, list | tuple | set):
        for teil in wert:
            _klammern_pruefen(name, teil)


def _in_texten(wert, einsetzen):
    """Kopie mit ersetzten Texten; Schlüssel bleiben unverändert.

    Die Elemente eines YAML-Sets (!!set) sind Werte und werden ersetzt.
    """
    if isinstance(wert, str):
        return einsetzen(wert)
    if isinstance(wert, dict):
        return {k: _in_texten(v, einsetzen) for k, v in wert.items()}
    if isinstance(wert, list | tuple):
        return [_in_texten(v, einsetzen) for v in wert]
    if isinstance(wert, set | frozenset):
        return {_in_texten(v, einsetzen) for v in wert}
    return wert


def _bestand_pruefen(ziel, fertig, ueberschreiben):
    for name in fertig:
        pfad = ziel / name
        if not os.path.lexists(pfad):
            continue
        if not ueberschreiben:
            raise Abbruch(
                f"{pfad} besteht schon. Ersetzen geht nur mit --ueberschreiben."
            )
        if pfad.is_dir() and not pfad.is_symlink():
            raise Abbruch(f"{pfad} ist ein Ordner.")


def _schreiben(ziel, fertig):
    """Erst alle Dateien daneben schreiben, dann alle umbenennen."""
    _ordner_anlegen(ziel)
    bereit = {}
    try:
        for name, inhalt in fertig.items():
            # mkstemp legt die Datei schon mit den Rechten 600 an.
            nummer, bereit[name] = tempfile.mkstemp(dir=ziel)
            with os.fdopen(nummer, "wb") as datei:
                os.fchmod(datei.fileno(), 0o600)
                datei.write(inhalt)
        for name in fertig:
            os.replace(bereit[name], ziel / name)
            del bereit[name]
    finally:
        for rest in bereit.values():
            os.unlink(rest)


def _ordner_anlegen(ziel):
    """Fehlende Ordner mit 700 anlegen; bestehende darüber bleiben."""
    fehlend = [p for p in (ziel, *ziel.parents) if not p.exists()]
    for ordner in reversed(fehlend):
        ordner.mkdir(mode=0o700)
        ordner.chmod(0o700)
    ziel.chmod(0o700)


if __name__ == "__main__":
    main()
