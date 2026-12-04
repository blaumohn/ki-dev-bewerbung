"""Schema laden und prüfen; Dateien des Schemas für den Startbefehl."""

import json
import socket
import urllib.request

import pytest
from jsonschema import Draft7Validator, Draft202012Validator

from bewerbung.daten import StartFehler, schema_kopieren, schema_pruefen
from bewerbung_ops.schema import buendel_lesen, schema_laden, verstoesse

DRAFT_07 = "http://json-schema.org/draft-07/schema#"
DRAFT_2020 = "https://json-schema.org/draft/2020-12/schema"


def _schreibe(ordner, dateien):
    for name, inhalt in dateien.items():
        pfad = ordner / name
        pfad.parent.mkdir(parents=True, exist_ok=True)
        pfad.write_text(json.dumps(inhalt), "utf-8")


def _arbeitsordner(tmp_path, dateien, wurzel="wurzel.json"):
    _schreibe(tmp_path / "eingabe" / "schema", dateien)
    (tmp_path / "eingabe" / "schema.txt").write_text(f"{wurzel}\n", "utf-8")
    return tmp_path


@pytest.fixture
def ohne_netz(monkeypatch):
    def gesperrt(*_, **__):
        raise AssertionError("Netzzugriff")

    monkeypatch.setattr(socket, "socket", gesperrt)
    monkeypatch.setattr(socket, "create_connection", gesperrt)
    monkeypatch.setattr(urllib.request, "urlopen", gesperrt)


def _mit_nachbarn(dialekt):
    """Wurzel → teile/zahl.json → art.json; ``$ref`` mit Geschwister."""
    return {
        "wurzel.json": {
            "$schema": dialekt,
            "type": "object",
            "properties": {
                "wert": {"$ref": "teile/zahl.json", "type": "string"},
            },
        },
        "teile/zahl.json": {"$ref": "art.json#/$defs/zahl"},
        "teile/art.json": {"$defs": {"zahl": {"type": "integer"}}},
    }


@pytest.mark.parametrize(
    ("dialekt", "klasse", "verstoss"),
    [
        # Draft 07 übergeht Geschwister von $ref, 2020-12 prüft sie.
        (DRAFT_07, Draft7Validator, []),
        (DRAFT_2020, Draft202012Validator,
         [("wert", "type", "5 is not of type 'string'")]),
    ],
    ids=["draft-07", "2020-12"],
)
def test_ref_auf_nachbardatei_ohne_netz(
    tmp_path, ohne_netz, dialekt, klasse, verstoss
):
    ordner = _arbeitsordner(tmp_path, _mit_nachbarn(dialekt))

    pruefer = schema_laden(ordner)

    assert type(pruefer) is klasse
    assert verstoesse(pruefer, {"wert": 5}) == verstoss
    # Der mittelbare Verweis ist aufgelöst: Text ist keine Zahl.
    assert ("wert", "type", "'a' is not of type 'integer'") in (
        verstoesse(pruefer, {"wert": "a"})
    )


def test_ohne_zeiger_kein_schema(tmp_path):
    (tmp_path / "eingabe").mkdir()

    assert schema_laden(tmp_path) is None


@pytest.mark.parametrize(
    "ref",
    ["https://example.org/zahl.json", "../draussen.json", "fehlt.json"],
)
def test_verweis_nur_auf_dateien_im_ordner(tmp_path, ohne_netz, ref):
    (tmp_path / "eingabe").mkdir()
    (tmp_path / "eingabe" / "draussen.json").write_text("{}", "utf-8")
    ordner = _arbeitsordner(tmp_path, {
        "wurzel.json": {"$schema": DRAFT_07, "properties": {"a": {"$ref": ref}}},
    })

    # Schon das Einlesen scheitert, nicht erst die Prüfung.
    with pytest.raises(ValueError, match="nicht relativ|hinaus|nicht unter"):
        schema_laden(ordner)


def test_ungueltiges_schema_nennt_die_datei(tmp_path):
    ordner = _arbeitsordner(tmp_path, {"wurzel.json": {"type": 5}})

    with pytest.raises(ValueError, match="wurzel.json"):
        schema_laden(ordner)


def test_startbefehl_kopiert_schema_und_mittelbare_verweise(tmp_path):
    quelle, ziel = tmp_path / "quelle", tmp_path / "ziel"
    _schreibe(quelle, {**_mit_nachbarn(DRAFT_07), "fremd.json": {}})
    schema = quelle / "wurzel.json"

    namen = schema_pruefen(schema)
    ziel.mkdir()
    schema_kopieren(schema, namen, ziel)

    assert sorted(namen) == ["teile/art.json", "teile/zahl.json", "wurzel.json"]
    for name in namen:
        assert (ziel / "eingabe" / "schema" / name).read_bytes() == (
            (quelle / name).read_bytes()
        )
    assert not (ziel / "eingabe" / "schema" / "fremd.json").exists()
    assert (ziel / "eingabe" / "schema.txt").read_text("utf-8") == (
        "wurzel.json\n"
    )
    assert type(schema_laden(ziel)) is Draft7Validator


@pytest.mark.parametrize(
    ("aendern", "genannt"),
    [
        (lambda q: (q / "teile" / "art.json").unlink(), "art.json"),
        (lambda q: (q / "teile" / "art.json").write_text("{", "utf-8"),
         "kein gültiges JSON"),
        (lambda q: _schreibe(q, {"teile/zahl.json": {"$ref": "../../x.json"}}),
         "hinaus"),
        (lambda q: _schreibe(
            q, {"teile/zahl.json": {"$ref": "https://example.org/x.json"}}),
         "nicht relativ"),
    ],
    ids=["fehlt", "kein-json", "hinaus", "netz"],
)
def test_startbefehl_meldet_fehler_im_schema(tmp_path, aendern, genannt):
    _schreibe(tmp_path, _mit_nachbarn(DRAFT_07))
    aendern(tmp_path)

    with pytest.raises(StartFehler, match=genannt):
        schema_pruefen(tmp_path / "wurzel.json")


def test_ohne_dollar_schema_gilt_2020_12(tmp_path, ohne_netz):
    dateien = _mit_nachbarn(DRAFT_07)
    del dateien["wurzel.json"]["$schema"]
    ordner = _arbeitsordner(tmp_path, dateien)

    pruefer = schema_laden(ordner)

    assert type(pruefer) is Draft202012Validator
    # Nur 2020-12 prüft das Geschwister von $ref.
    assert verstoesse(pruefer, {"wert": 5}) == [
        ("wert", "type", "5 is not of type 'string'")
    ]


@pytest.mark.parametrize(
    ("dateien", "genannt"),
    [
        ({"wurzel.json": {"$schema": "https://example.org/eigen"}},
         "unbekannt"),
        ({"wurzel.json": {
            "$id": "https://example.org/wurzel.json",
            "properties": {"a": {"$ref": "teil.json"}},
        }, "teil.json": {}}, "absolut"),
    ],
    ids=["unbekanntes-schema", "absolute-id"],
)
def test_startbefehl_lehnt_ab(tmp_path, dateien, genannt):
    _schreibe(tmp_path, dateien)

    with pytest.raises(StartFehler, match=genannt):
        schema_pruefen(tmp_path / "wurzel.json")


def test_absolute_id_ohne_dateiverweis_geht(tmp_path):
    _schreibe(tmp_path, {"wurzel.json": {
        "$id": "https://example.org/wurzel.json",
        "$defs": {"z": {"type": "integer"}},
        "properties": {"a": {"$ref": "#/$defs/z"}},
    }})

    assert schema_pruefen(tmp_path / "wurzel.json") == ["wurzel.json"]


@pytest.mark.parametrize("stelle", ["const", "enum", "examples", "default"])
def test_ref_in_datenwerten_verhindert_den_start_nicht(tmp_path, stelle):
    wert = {"$ref": "fehlt.json"}
    daten = [wert] if stelle in ("enum", "examples") else wert
    _schreibe(tmp_path, {"wurzel.json": {
        "properties": {"a": {stelle: daten}, "b": {"$ref": "teil.json"}},
    }, "teil.json": {"type": "integer"}})

    namen = schema_pruefen(tmp_path / "wurzel.json")

    assert namen == ["wurzel.json", "teil.json"]
    ziel = tmp_path / "ziel"
    ziel.mkdir()
    schema_kopieren(tmp_path / "wurzel.json", namen, ziel)
    assert verstoesse(schema_laden(ziel), {"b": 1}) == []


def test_schemaordner_ohne_zeiger_haelt(tmp_path):
    _schreibe(tmp_path / "eingabe" / "schema", {"wurzel.json": {}})

    with pytest.raises(ValueError, match="schema.txt fehlt"):
        buendel_lesen(tmp_path)
