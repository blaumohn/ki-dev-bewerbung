import ast
import sys
from pathlib import Path

import pytest

from bewerbung_ops import lang_map


@pytest.mark.parametrize(
    ("language", "expected"),
    [
        ("en", ("en", "Development")),
        ("de", ("de", "Entwicklung")),
        ("EN", ("en", "Development")),
        ("fr", ("default", "R&D")),
        (None, ("default", "R&D")),
    ],
)
def test_lookup_language_then_default(language, expected):
    value = {"default": "R&D", "de": "Entwicklung", "en": "Development"}

    assert lang_map.lookup(value, language) == expected


def test_lookup_keeps_key_as_in_data():
    assert lang_map.lookup({"de-AT": "Prüfungen"}, "de-at") == (
        "de-AT", "Prüfungen",
    )


def test_lookup_without_language_uses_only_default():
    assert lang_map.lookup({"de": "Haus"}, None) is None
    assert lang_map.lookup({"de": "Haus", "default": "H"}, None) == (
        "default", "H",
    )


def test_lookup_without_match_and_default_is_none():
    # Ein einziger fremder Eintrag ist kein Ersatz; ähnlich aussehend:
    # ein anderer Sprachcode mit gleichem Anfang.
    assert lang_map.lookup({"de": "Haus"}, "en") is None
    assert lang_map.lookup({"de-at": "Haus"}, "de") is None


@pytest.mark.parametrize(
    "value",
    [
        {"default": "x"},
        {"de": "x", "en": "y", "de-at": "z"},
        {"default": "x", "DE": "y"},
    ],
)
def test_is_lang_map_accepts(value):
    assert lang_map.is_lang_map(value)


@pytest.mark.parametrize(
    "value",
    [
        {},
        None,
        "text",
        ["de"],
        {"default": "x", "stadt": "y"},
        {"deu": "x"},
        {"d": "x"},
        {"Default": "x"},
        {"de": 3},
        {"de": None},
        {"de": {"default": "x"}},
        {1: "x"},
    ],
)
def test_is_lang_map_rejects(value):
    assert not lang_map.is_lang_map(value)


def test_module_imports_only_standard_library():
    quelle = Path(lang_map.__file__).read_text("utf-8")
    namen = set()
    for knoten in ast.walk(ast.parse(quelle)):
        if isinstance(knoten, ast.Import):
            namen |= {a.name.split(".")[0] for a in knoten.names}
        elif isinstance(knoten, ast.ImportFrom):
            assert knoten.level == 0
            namen.add(knoten.module.split(".")[0])

    assert namen <= set(sys.stdlib_module_names)
