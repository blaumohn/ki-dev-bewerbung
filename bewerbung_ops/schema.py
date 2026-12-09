"""Lebenslauf-Daten gegen das eingestellte JSON-Schema prüfen; ohne KI.

Der Startbefehl legt das Schema und alle Dateien, auf die es über
relative ``$ref`` verweist, unter ``eingabe/schema/`` ab; Namen und
relative Lage bleiben. ``eingabe/schema.txt`` nennt die Datei des
Schemas relativ zu diesem Ordner.

Das Einlesen legt das Schema samt verwiesener Dateien als Bündel in
die Laufdaten (``{"datei": …, "dateien": {Name: Inhalt}}``); die Ablage
prüft nur gegen dieses Bündel, nicht gegen ``eingabe/``.

Ohne ``$schema`` gilt 2020-12; ein unbekanntes ``$schema`` ist ein
Fehler. ``$ref`` zählen nur an Stellen, die selbst Schema sind, nicht
in Datenwerten wie ``const``, ``enum``, ``examples`` oder ``default``.

``jsonschema`` ist Pflicht: Das Einlesen der Eingabedateien
(``inputs``) lädt es beim Import des Pakets, auch ohne Schema für den
Lebenslauf. Nur ``referencing`` und die Bündelung hier folgen erst,
wenn es ein Schema gibt.
"""

import json
import posixpath
from pathlib import Path, PurePosixPath
from urllib.parse import unquote, urlsplit

SCHEMA_ORDNER = PurePosixPath("eingabe", "schema")
SCHEMA_ZEIGER = PurePosixPath("eingabe", "schema.txt")
VORGABE = "https://json-schema.org/draft/2020-12/schema"


def eingestellt(ordner):
    """Ob der Startbefehl im Arbeitsordner ein Schema abgelegt hat."""
    return any(
        Path(ordner, teil).exists() for teil in (SCHEMA_ZEIGER, SCHEMA_ORDNER)
    )


def buendel_lesen(ordner):
    """Schema samt verwiesener Dateien aus ``eingabe/`` oder ``None``.

    Wirft ``ValueError``, wenn das Schema unvollständig, kein JSON oder
    kein gültiges Schema ist.
    """
    zeiger = Path(ordner, SCHEMA_ZEIGER)
    wurzel = Path(ordner, SCHEMA_ORDNER)
    if not zeiger.exists():
        if wurzel.exists():
            raise ValueError(
                f"{SCHEMA_ORDNER}/ liegt vor, aber {SCHEMA_ZEIGER} fehlt; "
                "ohne sie prüft nichts"
            )
        return None
    name = _lesen(zeiger, SCHEMA_ZEIGER).strip()
    dateien, offen = {}, [name]
    while offen:
        name_jetzt = offen.pop(0)
        if name_jetzt in dateien:
            continue
        datei = _datei(wurzel, name_jetzt)
        if datei is None or not datei.is_file():
            raise ValueError(
                f"Schema: {name_jetzt} liegt nicht unter {SCHEMA_ORDNER}/"
            )
        inhalt = _json(datei, f"{SCHEMA_ORDNER}/{name_jetzt}")
        dateien[name_jetzt] = inhalt
        offen += [
            verwiesen(name_jetzt, verweis)
            for verweis in verweise(inhalt, name_jetzt)
        ]
    buendel = {"datei": name, "dateien": dateien}
    pruefer(buendel)
    return buendel


def schema_laden(ordner):
    """Prüfer des Schemas unter ``eingabe/`` oder ``None``."""
    buendel = buendel_lesen(ordner)
    return None if buendel is None else pruefer(buendel)


def pruefer(buendel):
    """Prüfer zum Bündel aus den Laufdaten.

    Wirft ``ValueError``, wenn das Schema kein gültiges Schema ist.
    """
    from jsonschema.exceptions import SchemaError
    from jsonschema.validators import Draft202012Validator, validator_for
    from referencing import Registry, Resource
    from referencing.exceptions import NoSuchResource

    name, dateien = buendel["datei"], buendel["dateien"]
    if name not in dateien:
        raise ValueError(f"Schema: {name} fehlt in den Laufdaten")
    schema = dateien[name]
    sorte = dialekt(schema, name)
    klasse = validator_for(schema, default=Draft202012Validator)
    try:
        klasse.check_schema(schema)
    except SchemaError as fehler:
        raise ValueError(
            f"Schema: {name} ist kein gültiges Schema: {fehler.message}"
        ) from fehler

    def holen(uri):
        # Nur Dateien des Bündels, kein Netz. Die Wurzel hat keine
        # Adresse; relative Verweise bleiben darum relativ.
        teile = urlsplit(uri)
        ziel = posixpath.normpath(unquote(teile.path)) if teile.path else ""
        if teile.scheme or teile.netloc or ziel not in dateien:
            raise NoSuchResource(ref=uri)
        inhalt = dateien[ziel]
        return Resource.from_contents(inhalt, default_specification=sorte)

    return klasse(schema, registry=Registry(retrieve=holen))


def verstoesse(pruefer, daten):
    """Verstöße als (Weg, Regel, Meldung), in der Reihenfolge der Prüfung.

    Der Weg ist der Punktweg der Verweise, ``(Wurzel)`` für das ganze
    Dokument. Ein Verweis, der nicht auflösbar ist, wirft ``ValueError``.
    """
    from referencing.exceptions import Unresolvable

    try:
        fehler = list(pruefer.iter_errors(daten))
    except Unresolvable as grund:
        raise ValueError(f"Schema: Verweis nicht auflösbar: {grund}") from grund
    return [
        (_weg(f.absolute_path), f.validator, f.message) for f in fehler
    ]


def beschreiben(weg, regel, meldung):
    return f"bei {weg}: Regel {regel}: {meldung}"


def dialekt(inhalt, name):
    """Sorte des Schemas nach ``$schema``; ohne das Feld 2020-12.

    Ein unbekanntes ``$schema`` wirft ``ValueError``.
    """
    from referencing.jsonschema import specification_with

    uri = inhalt.get("$schema", VORGABE) if isinstance(inhalt, dict) else (
        VORGABE
    )
    try:
        return specification_with(uri)
    except Exception as fehler:
        raise ValueError(
            f"{name}: $schema {uri!r} ist unbekannt; ohne $schema gilt "
            "2020-12"
        ) from fehler


def verweise(inhalt, name):
    """``$ref`` mit Dateiteil an Schema-Stellen, in Reihenfolge.

    Wirft ``ValueError`` bei unbekanntem ``$schema`` oder wenn ein
    absolutes ``$id`` über einem relativen Verweis auf eine Datei
    steht: Zur Laufzeit zeigte der Verweis sonst auf diese Adresse.
    """
    from referencing import Resource

    sorte = dialekt(inhalt, name)
    gefunden = []

    def gehen(resource, absolut):
        teil = resource.contents
        kennung = resource.id()
        if kennung is not None and _absolut(kennung):
            absolut = kennung
        if isinstance(teil, dict) and isinstance(teil.get("$ref"), str):
            verweis = teil["$ref"]
            if absolut is not None and urlsplit(verweis).path:
                raise ValueError(
                    f"{name}: $id {absolut} ist absolut; der relative "
                    f"$ref {verweis} wäre dann keine Datei neben dem "
                    "Schema. Entferne $id oder mache es relativ"
                )
            if urlsplit(verweis).path or _absolut(verweis):
                gefunden.append(verweis)
        for unter in resource.subresources():
            gehen(unter, absolut)

    gehen(Resource.from_contents(inhalt, default_specification=sorte), None)
    return gefunden


def verwiesen(name, verweis):
    """Name der Datei hinter ``verweis`` aus der Datei ``name``."""
    teile = urlsplit(verweis)
    if _absolut(verweis):
        raise ValueError(
            f"$ref {verweis} ist nicht relativ; nur Dateien neben dem "
            "Schema gehen"
        )
    ziel = posixpath.normpath(
        posixpath.join(posixpath.dirname(name), unquote(teile.path))
    )
    if ziel == ".." or ziel.startswith("../"):
        raise ValueError(
            f"$ref {verweis} führt aus dem Ordner des Schemas hinaus"
        )
    return ziel


def _absolut(uri):
    teile = urlsplit(uri)
    return bool(teile.scheme or teile.netloc or teile.path.startswith("/"))


def _datei(wurzel, name):
    """Datei ``name`` unter ``wurzel`` oder ``None``, wenn sie hinaus führt."""
    if not name or PurePosixPath(name).is_absolute():
        return None
    datei = (wurzel / name).resolve()
    if not datei.is_relative_to(wurzel.resolve()):
        return None
    return datei


def _lesen(pfad, name):
    try:
        return pfad.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError) as fehler:
        raise ValueError(f"{name} nicht lesbar: {fehler}") from fehler


def _json(pfad, name):
    try:
        return json.loads(_lesen(pfad, name))
    except json.JSONDecodeError as fehler:
        raise ValueError(f"{name} ist kein gültiges JSON: {fehler}") from fehler


def _weg(teile):
    return ".".join(map(str, teile)) or "(Wurzel)"
