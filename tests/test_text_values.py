"""Ob ein Zitat in einer Datei steht: Rohtext, Textwerte, Git-Stand HEAD."""

import json

import pytest
from ablage_hilfen import dokumente, git_ordner

from bewerbung.text_values import Finding, SourceError, find_quote, quote_in_text
from bewerbung_ops.project_git import head

ZITAT = "Erste Zeile zweite Zeile"
UMBRUCH = "Vorher. Erste Zeile\nzweite Zeile. Nachher."


@pytest.mark.parametrize(("name", "text"), [
    ("a.md", UMBRUCH),
    ("a.json", json.dumps({"a": [{"b": UMBRUCH}]})),
    ("a.jsonl", f'{{"a": 1}}\n{json.dumps({"text": UMBRUCH})}\n'),
    ("a.jsonl", f'{{"kaputt\n{json.dumps({"text": UMBRUCH})}\n'),
    ("a.jsonl", json.dumps({"a": "x\u2028y", "b": UMBRUCH}, ensure_ascii=False)),
    ("a.yaml", 'a: "Erste Zeile\\nzweite Zeile"\n'),
    ("a.YML", 'a: 1\n---\n- "Erste Zeile\\nzweite Zeile"\n'),
])
def test_zitat_ueber_einen_umbruch(name, text):
    assert quote_in_text(ZITAT, text, name)


@pytest.mark.parametrize(("name", "text"), [
    ("a.md", "Erste Zeile\\nzweite Zeile"),
    ("a.json", '{"a": "Erste Zeile", "b": "zweite Zeile"}'),
    ("a.jsonl", '{"a": "Erste Zeile"}\n{"a": "zweite Zeile"}'),
    ("a.yaml", 'a: ["Erste Zeile\\nzweite Zeile"'),
])
def test_zitat_steht_nicht_dort(name, text):
    assert not quote_in_text(ZITAT, text, name)


@pytest.mark.parametrize("name", ["a.json", "a.jsonl", "a.yaml"])
def test_in_einer_kaputten_datei_zaehlt_der_rohtext(name):
    assert quote_in_text(ZITAT, f"{{[ {UMBRUCH}", name)


def test_datei_eines_ordners_ohne_git(tmp_path):
    ordner = dokumente(tmp_path / "notizen", {"a.md": UMBRUCH})

    assert find_quote(ordner, "a.md", ZITAT) == Finding(True, None)
    assert find_quote(ordner, "a.md", "Etwas anderes") == Finding(False, None)


def test_bei_git_zaehlt_head_nicht_der_arbeitsbaum(tmp_path):
    repo = git_ordner(tmp_path / "kiesel", {"docs/a.md": UMBRUCH})
    (repo / "docs/a.md").write_text("Nur im Arbeitsbaum.", "utf-8")
    commit, _tag = head(repo)

    assert find_quote(repo, "docs/a.md", ZITAT) == Finding(True, commit)
    assert not find_quote(repo, "docs/a.md", "Nur im Arbeitsbaum.").found


def test_nicht_lesbare_quelle_nennt_den_grund(tmp_path):
    ordner = dokumente(tmp_path / "notizen", {})
    (ordner / "a.md").write_bytes(b"\xff")
    (tmp_path / "link").symlink_to(ordner)
    repo = git_ordner(tmp_path / "kiesel", {"a.md": "x"})

    for quelle, datei, grund in (
        (tmp_path / "weg", "a.md", "Ordner fehlt"),
        (tmp_path / "link", "a.md", "symbolischer Link"),
        (ordner, "b.md", "Datei nicht lesbar"),
        (ordner, "a.md", "kein UTF-8"),
        (repo, "b.md", "git cat-file endet mit Exitcode"),
    ):
        with pytest.raises(SourceError, match=grund):
            find_quote(quelle, datei, ZITAT)
