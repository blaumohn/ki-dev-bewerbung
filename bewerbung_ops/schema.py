"""Lebenslauf-Daten gegen das eingestellte JSON-Schema prüfen; ohne KI.

Der Startbefehl legt das Schema und alle Dateien, auf die es über
relative ``$ref`` verweist, unter ``eingabe/schema/`` ab; Namen und
relative Lage bleiben. ``eingabe/schema.txt`` nennt die Datei des
Schemas relativ zu diesem Ordner. Ohne diese Datei prüft nichts.

``jsonschema`` und ``referencing`` werden erst geladen, wenn es ein
Schema gibt: Ohne Schema laufen die Ablauffunktionen wie bisher.
"""

import json
from pathlib import Path, PurePosixPath
from urllib.parse import unquote, urlsplit

SCHEMA_ORDNER = PurePosixPath("eingabe", "schema")
SCHEMA_ZEIGER = PurePosixPath("eingabe", "schema.txt")


def schema_laden(ordner):
    """Prüfer des Schemas im Arbeitsordner ``ordner`` oder ``None``.

    Wirft ``ValueError``, wenn das Schema fehlt, kein JSON oder kein
    gültiges Schema ist.
    """
    zeiger = Path(ordner, SCHEMA_ZEIGER)
    if not zeiger.exists():
        return None
    wurzel = Path(ordner, SCHEMA_ORDNER)
    name = _lesen(zeiger, SCHEMA_ZEIGER).strip()
    return _pruefer(wurzel, name)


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


def _pruefer(wurzel, name):
    from jsonschema.exceptions import SchemaError
    from jsonschema.validators import validator_for
    from referencing import Registry, Resource
    from referencing.exceptions import NoSuchResource
    from referencing.jsonschema import specification_with

    datei = _datei(wurzel, name)
    if datei is None:
        raise ValueError(f"Schema: {name} liegt nicht unter {SCHEMA_ORDNER}/")
    schema = _json(datei, f"{SCHEMA_ORDNER}/{name}")
    klasse = validator_for(schema)
    try:
        klasse.check_schema(schema)
    except SchemaError as fehler:
        raise ValueError(
            f"Schema: {name} ist kein gültiges Schema: {fehler.message}"
        ) from fehler
    sorte = specification_with(klasse.META_SCHEMA["$schema"])

    def holen(uri):
        # Nur Dateien unter eingabe/schema/, kein Netz. Die Wurzel hat
        # keine Adresse; relative Verweise bleiben darum relativ.
        teile = urlsplit(uri)
        ziel = None
        if not (teile.scheme or teile.netloc):
            ziel = _datei(wurzel, unquote(teile.path))
        if ziel is None:
            raise NoSuchResource(ref=uri)
        inhalt = _json(ziel, f"{SCHEMA_ORDNER}/{unquote(teile.path)}")
        return Resource.from_contents(inhalt, default_specification=sorte)

    return klasse(schema, registry=Registry(retrieve=holen))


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
