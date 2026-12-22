"""Der belegte Lauf steht in README und docs/: Zahlen, Halte, keine absoluten Pfade."""

import re

from doku_hilfen import WURZEL, doku_dateien

ABSOLUTER_PFAD = re.compile(r"(?<![\w.…])/(?:Users|home)/")
HALTE = ("## 1. Start", "## 2. Vorabfragen", "## 3. Erste Freigabe",
         "## 4. Freigeben, nichts bestätigt", "## 5. Fortsetzung mit Grenze 28",
         "## 6. Zweite Freigabe", "## Ergebnis: Anschreiben und E-Mail")


def absolute_pfade(dateien, wurzel):
    """Meldungen „Datei:Zeile“ für jede Zeile mit einem Pfad unter /Users/ oder /home/."""
    return [f"{datei.relative_to(wurzel)}:{nummer}"
            for datei in dateien
            for nummer, zeile in enumerate(datei.read_text("utf-8").splitlines(), 1)
            if ABSOLUTER_PFAD.search(zeile)]


def _text(datei):
    """Der Text einer Datei der Doku mit einfachen Leerzeichen statt Zeilenumbrüchen."""
    return re.sub(r"\s+", " ", (WURZEL / datei).read_text("utf-8"))


def _schritt_4():
    text = (WURZEL / "README.md").read_text("utf-8")
    anfang = text.index("**4. Bewerbung mit echtem Modell**")
    return text[anfang:text.index("## Eigene Daten")]


def test_readme_schritt_4_zeigt_befehl_auszug_und_kosten_des_echten_laufs():
    schritt = _schritt_4()

    assert "python -m bewerbung start beispiele/fall/stelle.md" in schritt
    assert "Frage 1 (motivation):" in schritt
    assert "ich bewerbe mich für Ihr Planungsteam." in schritt
    assert "24 Aufrufe" in schritt
    assert "3,77 USD" in schritt
    assert "22.12.2026" in schritt
    assert "(docs/beispiel-lauf.md)" in schritt
    assert "ungeprüft" not in schritt


def test_beispiel_lauf_nennt_jeden_halt_in_der_reihenfolge_der_zustaende():
    text = (WURZEL / "docs" / "beispiel-lauf.md").read_text("utf-8")
    stellen = [text.index(halt) for halt in HALTE]

    assert stellen == sorted(stellen)


def test_readme_und_rollen_nennen_die_zahlen_des_echten_laufs():
    for datei in ("README.md", "docs/rollen.md"):
        text = _text(datei)

        assert "12 Aufrufe bis zur ersten Freigabe" in text, datei
        assert "neuen Durchgang ab der Auswahl" in text, datei
        assert re.search(r"die 19 aus `beispiele/profil\.toml` reichten nicht", text, re.IGNORECASE), datei


def test_doku_enthaelt_keine_absoluten_pfade():
    assert absolute_pfade(doku_dateien(), WURZEL) == []


def test_absoluter_pfad_unter_docs_nennt_datei_und_zeile(tmp_path):
    (tmp_path / "docs").mkdir()
    (tmp_path / "README.md").write_text("# T\n\nAusgabe: …/beispiele/fall\n", "utf-8")
    (tmp_path / "docs" / "a.md").write_text(
        "# A\n\nOrdner: …/laeufe\nConfig: /Users/jemand/x/config.toml\n"
        "Start: /home/jemand/y\n", "utf-8")

    meldungen = absolute_pfade(doku_dateien(tmp_path), tmp_path)

    assert meldungen == ["docs/a.md:4", "docs/a.md:5"]


ANLAGE_SATZ = "Meinen Lebenslauf finden Sie in der Anlage."
EINLADUNG_SATZ = "Über eine Einladung zu einem Gespräch freue ich mich."
BOGEN_ABSAETZE = [
    "{{kontakt.name}}\n{{kontakt.ort}}\n{{kontakt.email}}\n{{kontakt.telefon}}",
    "# Bewerbung: {{frei.stelle}}",
    "Guten Tag,",
    "{{frei.bezug}}",
    "{{frei.erfahrung}}",
    ANLAGE_SATZ,
    EINLADUNG_SATZ,
    "Mit freundlichen Grüßen\n{{kontakt.name}}",
]
REIHENFOLGE = "Anlage-Satz muss auf {{frei.erfahrung}} folgen und unmittelbar vor dem Einladungssatz stehen"


def anlage_satz_fehler(text):
    """Meldungen „Zeile n: …“, wenn der Anlage-Satz nicht zwischen {{frei.erfahrung}} und dem Einladungssatz steht."""
    zeilen = text.splitlines()
    nummer = {satz: [i for i, z in enumerate(zeilen, 1) if z.strip() == satz]
              for satz in ("{{frei.erfahrung}}", ANLAGE_SATZ, EINLADUNG_SATZ)}
    if any(len(stellen) != 1 for stellen in nummer.values()):
        return [f"Zeile ?: {satz!r} steht nicht genau einmal im Bogen"
                for satz, stellen in nummer.items() if len(stellen) != 1]
    erfahrung, anlage, einladung = (nummer[s][0] for s in nummer)
    if erfahrung < anlage < einladung and anlage == erfahrung + 2 and einladung == anlage + 2:
        return []
    return [f"Zeile {anlage}: {REIHENFOLGE}"]


def test_bogen_stellt_den_anlage_satz_ans_ende_nach_der_erfahrung():
    text = (WURZEL / "beispiele" / "fall" / "anschreiben.md").read_text("utf-8")

    assert anlage_satz_fehler(text) == []
    assert text.rstrip("\n").split("\n\n") == BOGEN_ABSAETZE


def test_anlage_satz_zwischen_zwei_plaetzen_nennt_die_zeile():
    text = ("{{frei.bezug}}\n\n" + ANLAGE_SATZ + "\n\n{{frei.erfahrung}}\n\n"
            + EINLADUNG_SATZ + "\n")

    assert anlage_satz_fehler(text) == [f"Zeile 3: {REIHENFOLGE}"]
