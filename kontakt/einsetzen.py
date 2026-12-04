"""Kontaktdaten in die fertige Ausgabe einer Bewerbung einsetzen; ohne KI.

Diese Datei steht für sich: Sie braucht nur Python ab 3.11 und PyYAML.
Führe eine eigene Kopie aus, die du vorher gelesen hast.
"""

import argparse
import errno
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
KONTAKT_DATEI = "kontakt.yaml"
EIGENER_ORDNER = "ki-dev-bewerbung"

DEMO_KONTAKT = {
    "name": "Demo Beispielname",
    "anschrift": "Demostraße 0, 00000 Demostadt",
    "telefon": "+49 000 0000000",
    "email": "demo@example.org",
}

_PLATZHALTER = re.compile(r"\{\{[^{}]*\}\}")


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
        help="Ordner mit anschreiben.md und/oder lebenslauf.yaml",
    )
    parser.add_argument(
        "--ziel",
        metavar="ORDNER",
        help="hier entsteht je Bewerbung ein eigener Unterordner",
    )
    parser.add_argument(
        "--ueberschreiben",
        action="store_true",
        help="bestehende Dateien im Ziel ersetzen",
    )
    return parser.parse_args()


def _ausfuehren(argumente):
    """Alles prüfen und ersetzen, erst danach schreiben."""
    ausgabe, bewerbung = _ausgabeordner(argumente.ausgabeordner)
    ziel = _zielordner(argumente.ziel, bewerbung)
    eingang = _eingang_lesen(ausgabe)
    werte = _platzhalterwerte(_kontakt_lesen())
    fertig = _ersetzen(ausgabe, eingang, werte)
    _bestand_pruefen(ziel, fertig, argumente.ueberschreiben)
    try:
        _schreiben(ziel, fertig)
    except OSError as fehler:
        raise Abbruch(
            f"Schreiben nach {ziel} fehlgeschlagen: {fehler.strerror}"
        ) from fehler
    for name in fertig:
        print(f"Geschrieben: {ziel / name}")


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
    wert = os.environ.get(variable, "")
    if os.path.isabs(wert):
        return Path(wert)
    try:
        return Path.home() / ersatz
    except RuntimeError as fehler:
        raise Abbruch(
            f"Weder {variable} noch das Heimverzeichnis ist bekannt."
        ) from fehler


def _eingang_lesen(ausgabe):
    """Vorhandene Eingänge: Anschreiben als Text, Lebenslauf als Daten."""
    eingang = {}
    anschreiben = _datei_lesen(ausgabe / ANSCHREIBEN_DATEI)
    if anschreiben is not None:
        eingang[ANSCHREIBEN_DATEI] = anschreiben
    pfad = ausgabe / LEBENSLAUF_DATEI
    lebenslauf = _datei_lesen(pfad)
    if lebenslauf is not None:
        eingang[LEBENSLAUF_DATEI] = _yaml_zuordnung(pfad, lebenslauf)
    if not eingang:
        raise Abbruch(
            f"In {ausgabe} fehlen {ANSCHREIBEN_DATEI} und {LEBENSLAUF_DATEI}."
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
    kontakt = _yaml_zuordnung(pfad, text).get("kontakt")
    if not isinstance(kontakt, dict):
        raise Abbruch(f"{pfad}: Das Feld kontakt ist keine Zuordnung.")
    for feld, wert in kontakt.items():
        if not isinstance(feld, str):
            raise Abbruch(f"{pfad}: Ein Feldname in kontakt ist kein Text.")
        if not isinstance(wert, str):
            raise Abbruch(
                f"{pfad}: Der Wert von kontakt.{feld} ist kein Text. "
                "Setze ihn in Anführungszeichen."
            )
    return kontakt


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
        raise Abbruch(
            f"{pfad} ist nicht lesbar: {fehler.strerror}"
        ) from fehler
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
        raise Abbruch(
            f"{pfad} ist nicht lesbar: {fehler.strerror}"
        ) from fehler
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
    """Werte je Platzhalter; ein leerer Wert zählt als fehlend."""
    return {
        "{{kontakt." + feld + "}}": wert
        for feld, wert in kontakt.items()
        if wert.strip()
    }


def _ersetzen(ausgabe, eingang, werte):
    """Fertiger Inhalt je Datei; ein fehlender Wert bricht ab."""
    fehlend = {}

    def einsetzen(text):
        # Ein Durchgang: Eingesetztes wird nicht noch einmal gelesen.
        def wert(treffer):
            name = treffer.group()
            if name not in werte:
                fehlend[name] = None
            return werte.get(name, name)

        return _PLATZHALTER.sub(wert, text)

    fertig = {}
    for name, inhalt in eingang.items():
        try:
            _klammern_pruefen(name, inhalt)
            if isinstance(inhalt, str):
                fertig[name] = einsetzen(inhalt)
                continue
            fertig[name] = yaml.safe_dump(
                _in_texten(inhalt, einsetzen),
                allow_unicode=True,
                sort_keys=False,
            )
        except Abbruch:
            raise
        # Auch ValueError, etwa bei einer Zahl mit tausenden Stellen.
        except Exception:  # noqa: BLE001
            # Ohne Ursache: Sie könnte Inhalt der Datei zitieren.
            raise Abbruch(
                f"{ausgabe / name} lässt sich nicht schreiben."
            ) from None
    if fehlend:
        # repr macht Steuerzeichen im Namen sichtbar.
        namen = ", ".join(repr(name) for name in fehlend)
        raise Abbruch(
            f"Kein Wert für Platzhalter: {namen} (fehlt oder ist leer)"
        )
    try:
        return {name: text.encode("utf-8") for name, text in fertig.items()}
    except UnicodeEncodeError:
        raise Abbruch(
            "Ein Text lässt sich nicht als UTF-8 schreiben."
        ) from None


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
                f"{pfad} besteht schon. "
                "Ersetzen geht nur mit --ueberschreiben."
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
