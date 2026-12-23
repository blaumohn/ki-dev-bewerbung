"""Der belegte Lauf steht in README und docs/: Zahlen, Halte, Antworten, keine Interna."""

import json
import re

from doku_hilfen import WURZEL, doku_dateien

ABSOLUTER_PFAD = re.compile(r"(?<![\w.…])/(?:Users|home)/")
INTERNES = re.compile(r"Verwalter|bewerbung-wml")
ANTWORT = re.compile(r"--answer '(\{.*?\})'")
HALTE = ("## 1. Start", "## 2. Vorabfragen", "## 3. Freigabe", "## 4. Freigeben",
         "## Ergebnis: Anschreiben und E-Mail")
ANTWORTEN_DES_LAUFS = (
    ('{"event": "answered", "answers": [{"number": 1, "suggestion": 3}, '
     '{"number": 2, "suggestion": 1}, {"number": 3, "suggestion": 1}]}'),
    '{"event": "freigeben"}',
)


def absolute_pfade(dateien, wurzel):
    """Meldungen „Datei:Zeile“ für jede Zeile mit einem Pfad unter /Users/ oder /home/."""
    return _zeilen_mit(ABSOLUTER_PFAD, dateien, wurzel)


def interne_angaben(dateien, wurzel):
    """Meldungen „Datei:Zeile“ für jede Zeile, die „Verwalter“ oder eine Vorgangsnummer nennt."""
    return _zeilen_mit(INTERNES, dateien, wurzel)


def _zeilen_mit(muster, dateien, wurzel):
    return [f"{datei.relative_to(wurzel)}:{nummer}"
            for datei in dateien
            for nummer, zeile in enumerate(datei.read_text("utf-8").splitlines(), 1)
            if muster.search(zeile)]


def freigaben_ohne_rejected(text):
    """Antworten `freigeben`, die `confirmed` ohne `rejected` nennen, als JSON-Text."""
    return [roh for roh in ANTWORT.findall(text)
            if (antwort := json.loads(roh))["event"] == "freigeben"
            and "confirmed" in antwort and "rejected" not in antwort]


def kostenblock(text):
    """Die Zeilen des Absatzes ab „Kosten dieses Laufs:“ bis zur nächsten Leerzeile."""
    anfang = text.index("Kosten dieses Laufs:")
    return text[anfang:].split("\n\n", 1)[0].splitlines()


def _text(datei):
    """Der Text einer Datei der Doku mit einfachen Leerzeichen statt Zeilenumbrüchen."""
    return re.sub(r"\s+", " ", (WURZEL / datei).read_text("utf-8"))


def _beispiel():
    """Der Abschnitt Beispiel des README."""
    text = (WURZEL / "README.md").read_text("utf-8")
    anfang = text.index("## Beispiel: eine Bewerbung")
    return text[anfang:text.index("## Eigene Daten")]


def test_readme_beispiel_zeigt_befehl_und_auszug_des_echten_laufs():
    beispiel = _beispiel()

    assert "python -m bewerbung start beispiele/fall/stelle.md" in beispiel
    assert "Frage 1 (motivation):" in beispiel
    assert "Lastenräder und Tourenplanung" in beispiel
    assert "Bei der Nordlicht Software AG habe ich automatische Tests im Team eingeführt" in beispiel
    assert "(docs/beispiel-lauf.md)" in beispiel
    assert "ungeprüft" not in beispiel


def test_readme_beispiel_zeigt_eingabe_und_ergebnis_ohne_hilfsbefehle():
    beispiel = _beispiel()
    stelle = (WURZEL / "beispiele" / "fall" / "stelle.md").read_text("utf-8")

    assert "**Eingabe:**" in beispiel
    assert "**Ergebnis:**" in beispiel
    assert beispiel.index("**Eingabe:**") < beispiel.index("**Ergebnis:**")
    for zeile in ("# Softwareentwicklung (w/m/d) bei der Beispielwerk GmbH",
                  "- Den Dienst zur Tourenplanung in Python weiterentwickeln"):
        assert zeile in beispiel
        assert zeile in stelle
    for hilfsbefehl in ("bewerbung pfad", "bewerbung markdown", "einsetzen"):
        assert hilfsbefehl not in beispiel


def test_kostenblock_hat_höchstens_sechs_zeilen_mit_den_zahlen_des_laufs():
    block = kostenblock(_beispiel())
    text = " ".join(block)

    assert len(block) <= 6, block
    assert "13 Aufrufe" in text
    assert "2,63 USD" in text
    assert "(docs/rollen.md#rollen-und-kosten)" in text
    assert "heute" not in text


def test_kostenblock_endet_an_der_leerzeile():
    text = "Vorher.\n\nKosten dieses Laufs: 1\n2\n3\n\nSiehe danach.\n"

    assert kostenblock(text) == ["Kosten dieses Laufs: 1", "2", "3"]


def test_beispiel_lauf_nennt_jeden_halt_in_der_reihenfolge_der_zustaende():
    text = (WURZEL / "docs" / "beispiel-lauf.md").read_text("utf-8")
    stellen = [text.index(halt) for halt in HALTE]

    assert stellen == sorted(stellen)


def test_beispiel_lauf_zeigt_die_antworten_der_aufzeichnung():
    antworten = ANTWORT.findall((WURZEL / "docs" / "beispiel-lauf.md").read_text("utf-8"))

    assert all(antwort in antworten for antwort in ANTWORTEN_DES_LAUFS)


def test_keine_freigabe_der_doku_nennt_confirmed_ohne_rejected():
    for datei in doku_dateien():
        assert freigaben_ohne_rejected(datei.read_text("utf-8")) == [], datei.name


def test_freigabe_mit_confirmed_ohne_rejected_wird_genannt():
    text = ("--answer '{\"event\": \"freigeben\", \"confirmed\": []}'\n"
            "--answer '{\"event\": \"freigeben\", \"confirmed\": [1], \"rejected\": [2]}'\n"
            "--answer '{\"event\": \"aendern\", \"confirmed\": [1], \"hinweis\": \"x\"}'\n"
            "--answer '{\"event\": \"freigeben\"}'\n")

    assert freigaben_ohne_rejected(text) == ['{"event": "freigeben", "confirmed": []}']


def test_readme_und_rollen_nennen_die_zahlen_des_echten_laufs():
    for datei in ("README.md", "docs/rollen.md", "docs/beispiel-lauf.md"):
        text = _text(datei)

        assert "13 Aufrufe" in text, datei
        assert "2,63 USD" in text, datei
        assert "24 Aufrufe" not in text and "3,77 USD" not in text, datei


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


def test_docs_nennen_weder_verwalter_noch_vorgangsnummern():
    assert interne_angaben(sorted((WURZEL / "docs").glob("*.md")), WURZEL) == []


def test_interne_angabe_unter_docs_nennt_datei_und_zeile(tmp_path):
    (tmp_path / "docs").mkdir()
    (tmp_path / "docs" / "a.md").write_text(
        "# A\n\nDer Verwalter fuhr den Lauf.\nSiehe bewerbung-wml.106.\n"
        "Die Bewerbung bewerbung-0001 bleibt.\n", "utf-8")

    meldungen = interne_angaben(sorted((tmp_path / "docs").glob("*.md")), tmp_path)

    assert meldungen == ["docs/a.md:3", "docs/a.md:4"]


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
