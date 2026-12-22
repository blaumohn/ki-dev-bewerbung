"""Relative Links und Anker in README.md und docs/*.md zeigen auf Vorhandenes."""

import re

from doku_hilfen import WURZEL, doku_dateien

LINK = re.compile(r"\[[^\]]*\]\(([^)\s]+)\)")
UEBERSCHRIFT = re.compile(r"^#{1,6} (.+?)\s*$")
INLINE_CODE = re.compile(r"`[^`]*`")
EXTERN = ("http://", "https://", "mailto:")


def tote_links(dateien, wurzel):
    """Meldungen „Datei: Link“ für jeden toten relativen Link oder Anker."""
    meldungen = []
    for datei in dateien:
        for ziel in _links(datei.read_text("utf-8")):
            if not _gueltig(datei, ziel):
                meldungen.append(f"{datei.relative_to(wurzel)}: {ziel}")
    return meldungen


def _links(text):
    """Linkziele außerhalb von Codeblöcken und Inline-Code."""
    return [ziel for zeile in _prosa(text)
            for ziel in LINK.findall(INLINE_CODE.sub("", zeile))]


def _prosa(text):
    """Zeilen außerhalb von Codeblöcken."""
    im_code = False
    for zeile in text.splitlines():
        if zeile.lstrip().startswith("```"):
            im_code = not im_code
        elif not im_code:
            yield zeile


def _gueltig(datei, ziel):
    if ziel.startswith(EXTERN):
        return True
    pfad, _, anker = ziel.partition("#")
    zieldatei = (datei.parent / pfad).resolve() if pfad else datei
    if not zieldatei.exists():
        return False
    if not anker:
        return True
    return zieldatei.suffix == ".md" and anker in _anker(zieldatei)


def _anker(datei):
    """Anker der Überschriften wie bei GitHub, Wiederholungen mit -1, -2 …"""
    gesehen, anker = {}, set()
    for zeile in _prosa(datei.read_text("utf-8")):
        treffer = UEBERSCHRIFT.match(zeile)
        if treffer:
            grund = _slug(treffer.group(1))
            zahl = gesehen.get(grund, 0)
            gesehen[grund] = zahl + 1
            anker.add(grund if zahl == 0 else f"{grund}-{zahl}")
    return anker


def _slug(ueberschrift):
    """Klein, Satzzeichen außer - und _ entfernt, Leerzeichen zu -; Umlaute bleiben."""
    return re.sub(r"[^\w\- ]", "", ueberschrift.strip().lower()).replace(" ", "-")


def test_links_und_anker_der_doku_zeigen_auf_vorhandenes():
    dateien = doku_dateien()
    assert len(dateien) > 1, "docs/*.md fehlt"
    assert tote_links(dateien, WURZEL) == []


def test_toter_link_und_fehlender_anker_nennen_datei_und_link(tmp_path):
    (tmp_path / "docs").mkdir()
    (tmp_path / "LICENSE").write_text("MIT\n", "utf-8")
    (tmp_path / "README.md").write_text(
        "# Titel\n\n"
        "[Lizenz](LICENSE), [Prüfen](docs/a.md#nur-prüfen-ohne-neuen-entwurf), "
        "[extern](https://example.org/x), `[im Code](fehlt.md)`\n"
        "[tot](docs/fehlt.md)\n", "utf-8")
    (tmp_path / "docs" / "a.md").write_text(
        "# A\n\n## Nur prüfen, ohne neuen Entwurf\n\n## A\n\n"
        "[oben](#a-1) [weg](#gibt-es-nicht) [zurück](../README.md#titel)\n"
        "```\n# Kein Anker\n[auch im Code](nirgends.md)\n```\n"
        "[Codeanker](#kein-anker)\n", "utf-8")

    meldungen = tote_links(doku_dateien(tmp_path), tmp_path)

    assert meldungen == [
        "README.md: docs/fehlt.md",
        "docs/a.md: #gibt-es-nicht",
        "docs/a.md: #kein-anker",
    ]
