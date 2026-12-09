import pytest

from bewerbung_ops.store import hinweise_merken

HINWEIS = "Ein Hinweis."


def _hinweise(ordner, inhalt):
    ausgabe = ordner / "ausgabe"
    ausgabe.mkdir()
    (ausgabe / "hinweise.yaml").write_text(inhalt, encoding="utf-8")


@pytest.mark.parametrize("inhalt", ["", "\n", "# nur ein Kommentar\n"])
def test_leere_hinweisdatei_heisst_noch_keine_hinweise(tmp_path, inhalt):
    _hinweise(tmp_path, inhalt)

    assert hinweise_merken(tmp_path, HINWEIS) == [HINWEIS]


@pytest.mark.parametrize(
    "inhalt",
    ["{}\n", "a: 1\n", "- 1\n", "text\n"],
)
def test_hinweisdatei_ohne_liste_von_texten_scheitert(tmp_path, inhalt):
    _hinweise(tmp_path, inhalt)

    with pytest.raises(ValueError, match="keine Liste von Texten"):
        hinweise_merken(tmp_path, HINWEIS)
