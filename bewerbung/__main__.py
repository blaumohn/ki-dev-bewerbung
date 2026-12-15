"""Befehle: ``python -m bewerbung start``, ``revise``, ``pfad``, ``markdown``."""

import argparse
import sys

from .daten import StartFehler, orte_lesen


def main(argumente=None):
    optionen = _parser().parse_args(argumente)
    if optionen.befehl == "markdown":
        return _markdown(optionen.datei, optionen.sprache)
    try:
        orte = orte_lesen()
        print(*orte.zeilen(), sep="\n", flush=True)
        if optionen.befehl == "pfad":
            return _pfad(orte)
        return _starten(orte, optionen)
    except (StartFehler, OSError) as fehler:
        print(f"Fehler: {fehler}", file=sys.stderr)
        return 1
    except KeyboardInterrupt:
        print("Abgebrochen.", file=sys.stderr)
        return 130


def _starten(orte, optionen):
    from .previous import frueher_lesen
    from .start import starten

    if optionen.befehl == "revise":
        frueher = frueher_lesen(
            orte, optionen.nummer, optionen.hinweis, optionen.sprache
        )
        return starten(
            orte, frueher.stelle, frueher.titel, optionen.max_zeichen,
            frueher.sprache, frueher,
        )
    return starten(
        orte, optionen.stelle, optionen.titel, optionen.max_zeichen,
        optionen.sprache,
    )


def _parser():
    parser = argparse.ArgumentParser(prog="python -m bewerbung")
    befehle = parser.add_subparsers(dest="befehl", required=True)
    start = befehle.add_parser(
        "start", help="Bewerbung anlegen und Ablauf starten"
    )
    start.add_argument("stelle", metavar="STELLE", help="Datei der Stelle")
    start.add_argument("--titel", help="Titel der Bewerbung")
    revise = befehle.add_parser(
        "revise", help="Eine frühere Bewerbung mit Hinweis überarbeiten"
    )
    revise.add_argument(
        "nummer", metavar="NUMMER", help="Nummer der früheren Bewerbung"
    )
    revise.add_argument(
        "--hinweis", required=True, help="Was anders werden soll"
    )
    for befehl in (start, revise):
        befehl.add_argument(
            "--max-zeichen", type=_positiv, default=60000,
            help="Grenze der Übergabe in Zeichen (Vorgabe %(default)s)",
        )
        befehl.add_argument(
            "--sprache", metavar="XX",
            help="Sprache der Bewerbung, zwei Kleinbuchstaben wie de oder "
                 "en; braucht eine Datumsform (sprachen.toml, config.toml)",
        )
    befehle.add_parser("pfad", help="Pfade und Bewerbungen zeigen")
    markdown = befehle.add_parser(
        "markdown", help="Lebenslauf-YAML als Markdown nach stdout"
    )
    markdown.add_argument(
        "datei", metavar="DATEI",
        help="Lebenslauf-YAML, etwa ausgabe/lebenslauf.yaml",
    )
    markdown.add_argument(
        "--sprache",
        help="Sprachkürzel wie de oder en; ohne gilt default",
    )
    return parser


def _positiv(text):
    zahl = int(text)
    if zahl < 1:
        raise ValueError(text)
    return zahl


def _markdown(datei, sprache):
    """Nur Python und PyYAML: weder Config noch ki-dev."""
    import yaml

    from .markdown import datei_lesen, markdown

    try:
        text = markdown(datei_lesen(datei), sprache)
    except (OSError, ValueError, TypeError, yaml.YAMLError) as fehler:
        print(f"Fehler: {datei}: {fehler}", file=sys.stderr)
        return 1
    sys.stdout.write(text)
    return 0


def _pfad(orte):
    print(f"Läufe: {orte.laeufe}")
    for nummer in orte.nummern(orte.bewerbungen):
        print(f"Bewerbung {nummer}: {orte.bewerbungen / nummer}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
