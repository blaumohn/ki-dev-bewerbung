"""Daten im Speicher gegen JSON Schema prüfen; ohne Ein- und Ausgabe.

Alle Verträge des Pakets nutzen diese eine Prüfung
(``Draft202012Validator``). Eine Meldung nennt den Feldpfad, nie den Wert.
"""

from jsonschema import Draft202012Validator, validators


def pruefen(schema, daten, wurzel=""):
    """``daten`` erfüllen ``schema``; sonst ``ValueError`` mit Feldpfaden.

    ``wurzel`` ist der Name der Daten selbst und beginnt jeden Feldpfad.
    Die Meldungen enthalten keine Werte, nur Feldpfad und Vertrag.
    """
    fehler = sorted(
        _VALIDATOR(schema).iter_errors(daten),
        key=lambda f: ([str(t) for t in f.absolute_path], f.validator),
    )
    # Fehlen mehrere Pflichtfelder, nennt jeder Fehler alle: einmal zeigen.
    meldungen = list(dict.fromkeys(
        m for f in fehler for m in _meldungen(f, wurzel)
    ))
    if meldungen:
        raise ValueError("; ".join(meldungen))


def _meldungen(fehler, wurzel):
    """Meldungen eines Validator-Fehlers: ``Feldpfad: Vertrag``."""
    pfad = [wurzel, *map(str, fehler.absolute_path)]
    if fehler.validator == "required":
        namen = [n for n in fehler.validator_value if n not in fehler.instance]
        return [_zeile([*pfad, name], "fehlt") for name in namen]
    if fehler.validator == "additionalProperties":
        bekannt = fehler.schema.get("properties", {})
        # YAML kennt auch Schlüssel wie 1 oder true.
        namen = sorted(str(n) for n in set(fehler.instance) - set(bekannt))
        return [_zeile([*pfad, name], "unbekanntes Feld") for name in namen]
    if "propertyNames" in fehler.schema_path:
        pfad.append(str(fehler.instance))
    return [_zeile(pfad, fehler.schema.get("description", "ungültiger Wert"))]


def _zeile(pfad, vertrag):
    feldpfad = ".".join(teil for teil in pfad if teil)
    return f"{feldpfad}: {vertrag}" if feldpfad else vertrag


# ``integer`` ist nur ein ``int``: Der Startbefehl und der alte Leser
# wiesen ``1.0`` ab, Draft 2020-12 nennt es eine ganze Zahl.
_VALIDATOR = validators.extend(
    Draft202012Validator,
    type_checker=Draft202012Validator.TYPE_CHECKER.redefine(
        "integer", lambda _, wert: type(wert) is int
    ),
)
