"""Befehle: ``python -m bewerbung_ops start`` und ``pfad``."""

import argparse
import sys

from .daten import StartFehler, orte_lesen


def main(argumente=None):
    optionen = _parser().parse_args(argumente)
    try:
        orte = orte_lesen()
        print(*orte.zeilen(), sep="\n", flush=True)
        if optionen.befehl == "pfad":
            return _pfad(orte)
        from .start import starten

        return starten(
            orte, optionen.stelle, optionen.titel, optionen.max_zeichen
        )
    except (StartFehler, OSError) as fehler:
        print(f"Fehler: {fehler}", file=sys.stderr)
        return 1
    except KeyboardInterrupt:
        print("Abgebrochen.", file=sys.stderr)
        return 130


def _parser():
    parser = argparse.ArgumentParser(prog="python -m bewerbung_ops")
    befehle = parser.add_subparsers(dest="befehl", required=True)
    start = befehle.add_parser(
        "start", help="Bewerbung anlegen und Ablauf starten"
    )
    start.add_argument("stelle", metavar="STELLE", help="Datei der Stelle")
    start.add_argument("--titel", help="Titel der Bewerbung")
    start.add_argument(
        "--max-zeichen", type=_positiv, default=60000,
        help="Grenze der Übergabe in Zeichen (Vorgabe %(default)s)",
    )
    befehle.add_parser("pfad", help="Pfade und Bewerbungen zeigen")
    return parser


def _positiv(text):
    zahl = int(text)
    if zahl < 1:
        raise ValueError(text)
    return zahl


def _pfad(orte):
    print(f"Läufe: {orte.laeufe}")
    for nummer in orte.nummern(orte.bewerbungen):
        print(f"Bewerbung {nummer}: {orte.bewerbungen / nummer}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
