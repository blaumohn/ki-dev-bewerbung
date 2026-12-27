"""Befehle: ``python -m bewerbung`` mit ``start``, ``revise``, ``stand``,
``probe``, ``rat``, ``untersuchen``, ``bestaetigen``, ``projekte``, ``uebernehmen``,
``urteil``, ``objekte``, ``suchen``, ``zeigen``, ``pfad`` oder ``markdown``."""

import argparse
import sys

from bewerbung_ops.objects import CONFIRMED, KINDS, REJECTED, is_reference

from .config_schema import MAX_ZEICHEN
from .daten import StartFehler, orte_lesen


def main(argumente=None):
    optionen = _parser().parse_args(argumente)
    if optionen.befehl == "markdown":
        return _markdown(optionen.datei, optionen.sprache)
    try:
        orte = orte_lesen()
        # stdout von zeigen ist nur das YAML des Objekts.
        kopf = sys.stderr if optionen.befehl == "zeigen" else sys.stdout
        print(*orte.zeilen(), sep="\n", file=kopf, flush=True)
        if optionen.befehl == "pfad":
            return _pfad(orte)
        if optionen.befehl == "stand":
            return _stand(orte)
        if optionen.befehl == "probe":
            return _probe(orte, optionen.cases)
        if optionen.befehl == "rat":
            return _rat(orte, optionen)
        if optionen.befehl == "untersuchen":
            return _untersuchen(orte, optionen)
        if optionen.befehl == "bestaetigen":
            return _bestaetigen(orte, optionen)
        if optionen.befehl == "projekte":
            return _projekte(orte)
        if optionen.befehl == "uebernehmen":
            return _uebernehmen(orte)
        if optionen.befehl == "urteil":
            return _urteil(orte, optionen)
        if optionen.befehl == "objekte":
            return _objekte(orte)
        if optionen.befehl == "suchen":
            return _suchen(orte, optionen)
        if optionen.befehl == "zeigen":
            return _zeigen(orte, optionen)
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

    if optionen.max_zeichen is None:
        optionen.max_zeichen = orte.max_zeichen
    if optionen.befehl == "revise":
        frueher = frueher_lesen(
            orte, optionen.nummer, optionen.hinweis, optionen.sprache,
            optionen.lebenslauf, optionen.brief,
        )
        return starten(
            orte, frueher.stelle, frueher.titel, optionen.max_zeichen,
            frueher.sprache, frueher,
        )
    if len(optionen.stelle) == 1:
        return starten(
            orte, optionen.stelle[0], optionen.titel, optionen.max_zeichen,
            optionen.sprache,
        )
    if optionen.titel is not None:
        raise StartFehler("--titel gilt nur für eine einzelne STELLE")
    return _mehrere_starten(orte, optionen)


def _mehrere_starten(orte, optionen):
    """Eine Stelle nach der anderen, jede bis zu ihrem Halt.

    Scheitert eine, laufen die übrigen weiter; am Ende stehen die
    gescheiterten und die Übersicht. Exitcode 1, wenn eine scheitert.
    """
    from .start import starten

    gescheitert = []
    for stelle in optionen.stelle:
        print(f"\nStelle: {stelle}", flush=True)
        try:
            code = starten(
                orte, stelle, None, optionen.max_zeichen, optionen.sprache,
            )
        except (StartFehler, OSError) as fehler:
            gescheitert.append(f"{stelle}: {fehler}")
            continue
        if code != 0:
            gescheitert.append(f"{stelle}: ki-dev endet mit Exitcode {code}")
    _stand(orte)
    for meldung in gescheitert:
        print(f"Fehler: {meldung}", file=sys.stderr)
    return 1 if gescheitert else 0


def _stand(orte):
    from .overview import overview

    print(*overview(orte), sep="\n", flush=True)
    return 0


def _probe(orte, names):
    from .probe import probe

    return probe(orte, names)


def _rat(orte, optionen):
    from .advice import advise, resume

    if optionen.weiter is not None:
        return resume(orte, optionen.art, optionen.weiter)
    return advise(orte, optionen.art, optionen.ziel)


def _untersuchen(orte, optionen):
    from .investigate import investigate, resume

    if optionen.weiter is not None:
        return resume(orte, optionen.weiter)
    return investigate(orte, optionen.frage)


def _bestaetigen(orte, optionen):
    from .confirm import confirm

    return confirm(
        orte, optionen.nummer, optionen.confirmed, optionen.rejected,
    )


def _projekte(orte):
    from .projects import scan

    return scan(orte)


def _uebernehmen(orte):
    from .claim_import import import_claims

    return import_claims(orte)


def _urteil(orte, optionen):
    from .claim_judgement import judge, show

    if optionen.status is None and optionen.grund is None and optionen.text is None:
        return show(orte, optionen.id)
    return judge(
        orte, optionen.id, optionen.status, optionen.grund, optionen.text,
    )


def _objekte(orte):
    from .object_index import count

    return count(orte)


def _suchen(orte, optionen):
    from .object_index import search

    return search(orte, optionen.text, optionen.art, optionen.verweis)


def _zeigen(orte, optionen):
    from .object_index import show

    return show(orte, optionen.objekt)


def _parser():
    parser = argparse.ArgumentParser(prog="python -m bewerbung")
    befehle = parser.add_subparsers(dest="befehl", required=True)
    start = befehle.add_parser(
        "start", help="Bewerbung anlegen und Ablauf starten"
    )
    start.add_argument(
        "stelle", metavar="STELLE", nargs="+",
        help="Datei der Stelle; mehrere laufen nacheinander",
    )
    start.add_argument(
        "--titel",
        help="Titel der Bewerbung; gilt als Stellentitel, wenn die Stelle "
             "keinen nennt (nur bei einer STELLE)",
    )
    revise = befehle.add_parser(
        "revise", help="Eine frühere Bewerbung überarbeiten oder prüfen"
    )
    revise.add_argument(
        "nummer", metavar="NUMMER", help="Nummer der früheren Bewerbung"
    )
    einstieg = revise.add_mutually_exclusive_group(required=True)
    einstieg.add_argument("--hinweis", help="Was anders werden soll")
    einstieg.add_argument(
        "--nur-pruefen", action="store_true",
        help="Ohne neuen Entwurf nur die Kontrollen laufen lassen",
    )
    einstieg.add_argument(
        "--brief", metavar="DATEI",
        help="Von Hand geänderten Brief übernehmen und nur prüfen",
    )
    revise.add_argument(
        "--lebenslauf", action="store_true",
        help="Auch den Lebenslauf neu an die Stelle anpassen "
             "(nur mit --hinweis)",
    )
    for befehl in (start, revise):
        befehl.add_argument(
            "--max-zeichen", type=_positiv,
            help="Grenze der Übergabe in Zeichen (Vorgabe: max_zeichen aus "
                 f"config.toml, sonst {MAX_ZEICHEN})",
        )
        befehl.add_argument(
            "--sprache", metavar="XX",
            help="Sprache der Bewerbung, zwei Kleinbuchstaben wie de oder "
                 "en; braucht eine Datumsform (sprachen.toml, config.toml)",
        )
    befehle.add_parser(
        "stand", help="Offene Bewerbungen, Kosten und nächste Befehle"
    )
    befehle.add_parser("pfad", help="Pfade und Bewerbungen zeigen")
    probe = befehle.add_parser(
        "probe",
        help="Bemängelte Briefe aus faelle/ durch die Kontrollen schicken "
             "(echte KI)",
    )
    probe.add_argument(
        "cases", metavar="FALL", nargs="*",
        help="Name eines Falls ohne .toml; ohne Namen alle",
    )
    rat = befehle.add_parser(
        "rat",
        help="Auskunft zu einer Stelle oder einem fertigen Brief (echte "
             "KI); Ergebnis unter rat/",
    )
    rat.add_argument(
        "art", metavar="ART",
        help="Art der Auskunft: passung (Pflichtanforderungen der Stelle "
             "gegen deine Daten) oder lesung (zwei Leser ohne Vorwissen "
             "lesen den Brief)",
    )
    ziel_oder_lauf = rat.add_mutually_exclusive_group(required=True)
    ziel_oder_lauf.add_argument(
        "ziel", metavar="ZIEL", nargs="?",
        help="Datei der Stelle oder Nummer einer vorhandenen Bewerbung; "
             "lesung braucht die Nummer",
    )
    ziel_oder_lauf.add_argument(
        "--weiter", metavar="NNNN",
        help="Lauf des Rats NNNN lesen, etwa nach ki-dev resume; ist er "
             "fertig, entsteht rat/NNNN.md",
    )
    untersuchen = befehle.add_parser(
        "untersuchen",
        help="Frage zu einer Angabe über dich an die Quellen aus [quellen] "
             "(echte KI); Ergebnis unbestätigt unter angaben/",
    )
    frage_oder_lauf = untersuchen.add_mutually_exclusive_group(required=True)
    frage_oder_lauf.add_argument(
        "frage", metavar="FRAGE", nargs="?", help="Was untersucht werden soll",
    )
    frage_oder_lauf.add_argument(
        "--weiter", metavar="NNNN",
        help="Lauf der Untersuchung NNNN lesen, etwa nach ki-dev resume; "
             "ist er fertig, entsteht angaben/NNNN.yaml",
    )
    bestaetigen = befehle.add_parser(
        "bestaetigen",
        help="Aussagen aus angaben/NNNN.yaml nach Nummer bestätigen; die "
             "bestätigten gelten in jeder neuen Bewerbung",
    )
    bestaetigen.add_argument(
        "nummer", metavar="NNNN", help="Nummer der Untersuchung",
    )
    for liste, text in (("confirmed", "bestätigt"), ("rejected", "nicht bestätigt")):
        bestaetigen.add_argument(
            f"--{liste}", metavar="N,N", type=_nummern, default=[],
            help=f"Nummern der Aussagen, {text}, ab 1 mit Komma getrennt",
        )
    befehle.add_parser(
        "projekte",
        help="Git-Repos aus [quellen] ohne KI lesen (Stand HEAD); je Projekt "
             "entsteht das Objekt projekt:NAME für jede neue Bewerbung",
    )
    befehle.add_parser(
        "uebernehmen",
        help="Aussagen aus confirmed/, angaben/ und antworten/ ohne KI in die "
             "Datenbank übernehmen, mit Status und Quelle",
    )
    urteil = befehle.add_parser(
        "urteil",
        help="Eine Aussage zeigen oder ohne KI bestätigen oder ablehnen",
    )
    urteil.add_argument("id", metavar="ID", help="Kennung der Aussage")
    entscheidung = urteil.add_mutually_exclusive_group()
    for option, status in (("--bestaetigt", CONFIRMED), ("--abgelehnt", REJECTED)):
        entscheidung.add_argument(
            option, dest="status", action="store_const", const=status,
            help="Urteil über die Aussage; braucht --grund",
        )
    urteil.add_argument("--grund", help="Warum du so urteilst")
    urteil.add_argument(
        "--text", help="Neuer Wortlaut zum Urteil; die Kennung bleibt",
    )
    befehle.add_parser(
        "objekte",
        help="Objekte der Datenbank ohne KI prüfen und je Art zählen",
    )
    suchen = befehle.add_parser(
        "suchen",
        help="Objekte der Datenbank ohne KI finden; mehrere Angaben gelten "
             "zusammen",
    )
    suchen.add_argument(
        "text", metavar="TEXT", nargs="?",
        help="Text in einem Feld, ohne Groß- und Kleinschreibung",
    )
    suchen.add_argument("--art", choices=list(KINDS), help="Art des Objekts")
    suchen.add_argument(
        "--verweis", metavar="ART:ID", type=_verweis,
        help="Nur Objekte, die auf dieses verweisen, etwa projekt:kiesel",
    )
    zeigen = befehle.add_parser(
        "zeigen", help="Ein Objekt der Datenbank ohne KI als YAML ausgeben",
    )
    zeigen.add_argument(
        "objekt", metavar="ART:ID", type=_verweis,
        help="Das Objekt, etwa projekt:kiesel",
    )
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


def _verweis(text):
    if not is_reference(text):
        raise argparse.ArgumentTypeError(
            f"ART:ID erwartet, ART eine von {', '.join(KINDS)}"
        )
    return text


def _nummern(text):
    """``1,3`` als Liste; Wiederholungen bleiben für die Prüfung stehen."""
    return [int(teil) for teil in text.split(",")] if text.strip() else []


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
