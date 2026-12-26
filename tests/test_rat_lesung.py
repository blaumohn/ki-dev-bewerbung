"""``rat lesung``: zwei Leser ohne Vorwissen lesen einen fertigen Brief.

Der echte Ablauf ``letter_reading.toml`` läuft; nur der Leser ist ein Mock.
"""

import json
import shutil
import tomllib
from pathlib import Path

import pytest
from ki_dev.runner.profile import load_profile
from test_rat import KONTAKT, Ratsuchender
from test_start import WURZEL
from test_untersuchen import ERSATZ, GEHEIM
from wording_hilfen import LESER_TEXT, _gelesen, _lesung

from bewerbung_ops.letter_reading import report_readings, split_letter

ERSTER = "Bei Ihnen möchte ich Kiesel pflegen.\nCluster kenne ich lange."
ZWEITER = "Darf ich Ihnen {{bewerbung.titel}} zeigen?"
VERMERK = "Anlage: Lebenslauf, 2 Seiten."
BRIEF = f"""\
{{{{kontakt.name}}}}
Musterweg 1

Musterstadt, 3. Mai 2026

# Passt das zu Ihnen?

Sehr geehrte Damen und Herren,

{ERSTER}

{ZWEITER}

Mit freundlichen Grüßen
{{{{kontakt.name}}}}

{VERMERK}
"""
ENGLISCH = """\
{{kontakt.name}}
1 Sample Street

May 3, 2026

## Application: Gardener

Dear Sir or Madam,

I keep gardens alive!
 \t
May I show you one?

Kind regards,
{{kontakt.name}}

Enclosure: CV, 2 pages.
"""
ANTWORT = "Antwort auf eine Vorabfrage: Er mag Moos."
ABSAETZE = {"A1": ERSTER, "A2": ZWEITER, "A3": VERMERK}


def _alle(leser="A", weiter=(True, True, True), unklar=()):
    """Eine gültige Lesung der drei Absätze; ``unklar`` gilt für A1."""
    zitate = ("Cluster kenne ich lange.", "Darf ich", "2 Seiten")
    return _lesung(*(
        _gelesen(kennung, zitat, stimme, leser, unklar if kennung == "A1" else ())
        for kennung, zitat, stimme in zip(ABSAETZE, zitate, weiter, strict=True)
    ))


class Briefleser(Ratsuchender):
    """Dazu Bewerbung 0001 mit fertigem Brief und eine Antwort."""

    def __init__(self, wurzel):
        super().__init__(wurzel)
        skript = Path(shutil.which("ki-dev", path=self.env["PATH"]))
        kopf, _ = skript.read_text("utf-8").split("\n", 1)
        ersatz = ERSATZ.replace('("worker", "review")', '("blind_reader",)')
        assert ersatz != ERSATZ
        skript.write_text(f"{kopf}\n{ersatz}", "utf-8")
        self.lege_ab("antworten/0001.yaml", f"- {ANTWORT}\n")
        self.bewerbung = self.daten / "bewerbungen" / "0001"
        self.brief = self.bewerbung / "ausgabe" / "anschreiben.md"
        self.brief.parent.mkdir(parents=True)
        self.brief.write_text(BRIEF, "utf-8")
        (self.brief.parent / "lebenslauf.yaml").write_text("titel: Gärtner\n")
        (self.bewerbung / "stelle.md").write_text("Stelle als Gärtner\n", "utf-8")

    def lies(self, *lesungen, ziel="0001"):
        antworten = json.dumps([json.dumps(a) for a in lesungen])
        return self.rufe("rat", "lesung", ziel, ERSATZ_BLIND_READER=antworten)

    def uebergaben(self):
        ordner = self.lauf / "handoffs" / "turns"
        return [p.read_text("utf-8") for p in sorted(ordner.glob("*.md"))]


@pytest.fixture
def leser(tmp_path):
    return Briefleser(tmp_path)


def test_zwei_frische_lesungen_ergeben_den_bericht(leser):
    vorher = leser.stand(leser.daten / "bewerbungen")

    ergebnis = leser.lies(_alle("A"), _alle("B"))

    assert ergebnis.returncode == 0, ergebnis.stderr
    datei = leser.rat / "0001.md"
    text = datei.read_text("utf-8")
    assert text.startswith(
        "# Rat 0001\n\n- Art: lesung\n- Ziel: Bewerbung 0001\n\n"
        "## Was beide sagen\n\n- A1: Beide lesen weiter\n"
    )
    assert "Schluss A zu A3." in text
    assert "Schluss B zu A3." in text
    assert text.endswith("    Mit freundlichen Grüßen\n    {{kontakt.name}}\n")
    assert f"Ergebnis: {datei}" in ergebnis.stdout
    assert "Schluss A" not in ergebnis.stdout + ergebnis.stderr
    assert "Prüfer ohne Folge" not in ergebnis.stderr
    assert leser.argv()[1] == str(WURZEL / "letter_reading.toml")
    assert load_profile(leser.rat / "0001.toml").access_profile == "read"
    assert len(leser.uebergaben()) == 2
    assert leser.stand(leser.daten / "bewerbungen") == vorher


def test_leser_sieht_nur_stelle_und_absaetze(leser):
    assert leser.lies(_alle("A"), _alle("B")).returncode == 0

    mappe = leser.rat / "0001" / "lesemappe"
    dateien = {p.name: p.read_text("utf-8") for p in mappe.rglob("*")}
    assert set(dateien) == {"stelle.md", "anschreiben.md", "index.md"}
    uebergaben = leser.uebergaben()
    for uebergabe in uebergaben:
        assert uebergabe.startswith(LESER_TEXT.rstrip())
        assert "Stelle als Gärtner" in uebergabe
        _, texte = uebergabe.split("## Texte")
        for kennung, absatz in ABSAETZE.items():
            eingerueckt = absatz.replace("\n", "\n    ")
            assert f"\n{kennung}:\n\n    {eingerueckt}\n" in texte
        for fremd in ("Musterweg", "3. Mai", "Passt das", "geehrte", "Grüßen"):
            assert fremd not in texte
    for text in (*dateien.values(), *uebergaben):
        for fremd in (
            "titel: ", "Er schrieb Kiesel.", ANTWORT, KONTAKT, "Schluss A",
            "Zweck A",
        ):
            assert fremd not in text


@pytest.mark.parametrize(("brief", "erwartet"), [
    (BRIEF, list(ABSAETZE.values())),
    (ENGLISCH, [
        "I keep gardens alive!", "May I show you one?",
        "Enclosure: CV, 2 pages.",
    ]),
    ("# Betreff.\nDirekt darunter.\n", ["Direkt darunter."]),
], ids=["deutsch", "englisch", "ueberschrift-ohne-leerzeile"])
def test_nur_absaetze_werden_gelesen(brief, erwartet):
    assert split_letter(brief)[0] == erwartet


@pytest.mark.parametrize("block", [
    "Er sagte: „Das passt.“", "I said \"yes!\"", "Gern (auch nachts.)",
    "**Ich komme gern.**", "- Python\n- Go", "Ich kann:\n* Beete\n* Hecken",
    "1. Beete\n2. Hecken", "2) Hecken", "Sehr geehrte Frau Moos!",
])
def test_absatz_endet_auf_satzzeichen_oder_ist_aufzaehlung(block):
    assert split_letter(f"Hallo,\n\n{block}\n") == ([block], ["Hallo,"])


@pytest.mark.parametrize("block", [
    "3. Mai 2026", "3. 5. 2026", "26. Dez. 2026", "Musterstadt, 3. Mai 2026",
    "Max Moos\n2. Etage\n12345 Musterstadt", "* * *", "**Betreff: Beete**",
    "## Passt das?", "Passt das?\n----------",
])
def test_uebriger_block_ist_kein_absatz(block):
    assert split_letter(f"{block}\n\nJa.\n") == (["Ja."], [block])


@pytest.mark.parametrize(("brief", "uebrig"), [
    (BRIEF, [
        "{{kontakt.name}}\nMusterweg 1", "Musterstadt, 3. Mai 2026",
        "# Passt das zu Ihnen?", "Sehr geehrte Damen und Herren,",
        "Mit freundlichen Grüßen\n{{kontakt.name}}",
    ]),
    (ENGLISCH, [
        "{{kontakt.name}}\n1 Sample Street", "May 3, 2026",
        "## Application: Gardener", "Dear Sir or Madam,",
        "Kind regards,\n{{kontakt.name}}",
    ]),
], ids=["deutsch", "englisch"])
def test_bericht_nennt_jeden_nicht_gelesenen_block(brief, uebrig):
    assert split_letter(brief)[1] == uebrig

    _, ungelesen = _bericht(_alle("A"), _alle("B"), uebrig=uebrig).split(
        "\n\n## Nicht gelesen\n\n"
    )

    eingerueckt = [b.replace("\n", "\n    ") for b in uebrig]
    assert ungelesen == "\n\n".join(f"    {b}" for b in eingerueckt)


def _bericht(*lesungen, uebrig=()):
    inputs = {
        "texts_to_read": [{"id": k, "text": t} for k, t in ABSAETZE.items()],
        "text_readings": [lesung["readings"] for lesung in lesungen],
        "unread_blocks": list(uebrig),
    }
    context = type("Context", (), {"inputs": inputs})()
    return report_readings(context)["update"]["feedback"]


def test_bericht_trennt_gemeinsames_von_einzelnem():
    bericht = _bericht(
        _alle("A", (True, False, True), ["Kiesel", "kenne\nich", "Kiesel"]),
        _alle("B", (False, False, True), ["kenne ich", "Cluster"]),
    )

    kurz, vollstaendig = bericht.split("\n\n## Absätze und Lesungen\n")
    assert kurz == (
        "## Was beide sagen\n\n"
        "- A1: Nicht einzuordnen: „kenne ich“\n"
        "- A2: Beide legen weg\n"
        "- A3: Beide lesen weiter\n\n"
        "## Was nur einer sagt\n\n"
        "- A1: Nur Leser 2 legt weg: „Cluster kenne ich lange.“\n"
        "- A1: Nur Leser 1 kann nicht einordnen: „Kiesel“\n"
        "- A1: Nur Leser 2 kann nicht einordnen: „Cluster“"
    )
    for kennung, absatz in ABSAETZE.items():
        assert f"### {kennung}\n\n    {absatz.splitlines()[0]}\n" in vollstaendig
        for nummer, name in ((1, "A"), (2, "B")):
            assert f"Schluss:\n\n    Schluss {name} zu {kennung}." in vollstaendig
            assert f"Zweck:\n\n    Zweck {name} zu {kennung}." in vollstaendig
            assert vollstaendig.count(f"Lesung {nummer}: ") == len(ABSAETZE)
    assert vollstaendig.count("Ausschlaggebende Stelle:\n\n    2 Seiten") == 2


def test_bericht_sagt_nichts_statt_eines_leeren_abschnitts():
    bericht = _bericht(_alle("A"), _alle("B"))

    assert "## Was nur einer sagt\n\n- nichts\n" in bericht
    assert bericht.endswith("\n\n## Nicht gelesen\n\n- nichts")


def test_stellendatei_statt_nummer_ist_ein_fehler(leser):
    _haelt_ohne_spur(leser, leser.stelle, f"{leser.stelle}: ZIEL muss hier")


def test_fehlende_bewerbung_ist_ein_fehler(leser):
    ordner = leser.daten / "bewerbungen" / "0007"
    _haelt_ohne_spur(leser, "0007", f"Bewerbung 0007 fehlt: {ordner}")


def test_fehlender_brief_ist_ein_fehler(leser):
    leser.brief.unlink()
    _haelt_ohne_spur(leser, "0001", f"{leser.brief} fehlt")


@pytest.mark.parametrize(("inhalt", "meldung"), [
    (b"# Titel.\n\nGuten Tag,\n", "enthält keinen Absatz"),
    (b"", "enthält keinen Absatz"),
    ("Grüße.".encode("latin-1"), "ist kein UTF-8-Text"),
], ids=["absatzlos", "leer", "latin-1"])
def test_brief_ohne_lesbaren_absatz_ist_ein_fehler(leser, inhalt, meldung):
    leser.brief.write_bytes(inhalt)
    _haelt_ohne_spur(leser, "0001", f"{leser.brief} {meldung}")


def test_stelle_ohne_utf8_ist_ein_fehler(leser):
    stelle = leser.bewerbung / "stelle.md"
    stelle.write_bytes("Gärtner".encode("latin-1"))
    _haelt_ohne_spur(leser, "0001", f"{stelle} ist kein UTF-8-Text")


def _haelt_ohne_spur(leser, ziel, meldung):
    vorher = leser.stand()

    ergebnis = leser.lies(ziel=ziel)

    assert ergebnis.returncode == 1
    assert f"Fehler: {meldung}" in ergebnis.stderr
    assert leser.stand() == vorher
    assert not (leser.ablage / "argv.json").exists()


def _falsch():
    """Zitat und Schluss sind KI-Text, der in keiner Meldung stehen darf."""
    lesung = _alle()
    lesung["readings"][0] |= {"quote": GEHEIM, "conclusion": GEHEIM}
    return lesung


@pytest.mark.parametrize("davor", [(), (_alle(),)], ids=["erste", "zweite"])
def test_zweimal_unbrauchbare_lesung_haelt_ohne_bericht(leser, davor):
    ergebnis = leser.lies(*davor, _falsch(), _falsch(), _alle())

    assert ergebnis.returncode == 1
    assert "Lauf rat-0001 hält: status stopped, state reading_check" in (
        ergebnis.stderr
    )
    assert f"Lesung {len(davor) + 1} zweimal unbrauchbar" in ergebnis.stderr
    assert not (leser.rat / "0001.md").exists()
    for text in (GEHEIM, "Schluss A"):
        assert text not in ergebnis.stdout + ergebnis.stderr


def test_einmal_unbrauchbare_lesung_wird_wiederholt(leser):
    ergebnis = leser.lies(_falsch(), _alle("A"), _alle("B"))

    assert ergebnis.returncode == 0, ergebnis.stderr
    meldung = "readings.0.quote: steht nicht wörtlich in A1."
    assert [meldung in u for u in leser.uebergaben()] == [False, True, False]
    assert GEHEIM not in (leser.rat / "0001.md").read_text("utf-8")


def test_weiter_liest_den_fertigen_lauf(leser):
    assert leser.lies(_alle("A"), _alle("B")).returncode == 0
    datei = leser.rat / "0001.md"
    ungestoert = datei.read_text("utf-8")
    datei.unlink()

    ergebnis = leser.rufe("rat", "lesung", "--weiter", "0001")

    assert ergebnis.returncode == 0, ergebnis.stderr
    assert datei.read_text("utf-8") == ungestoert


def _ablauf(name, zustand):
    ablauf = tomllib.loads((WURZEL / name).read_text("utf-8"))
    (gefunden,) = [s for s in ablauf["state"] if s["id"] == zustand]
    return ablauf, gefunden


def test_lesung_ist_dieselbe_wie_in_der_abstimmung():
    haupt, abstimmung = _ablauf("bewerbung.toml", "wording_read")
    eigen, lesung = _ablauf("letter_reading.toml", "reading")

    assert lesung["answer_schema"] == abstimmung["answer_schema"]
    for feld in ("do", "role", "session", "template", "context"):
        assert lesung["operation"][0][feld] == abstimmung["operation"][0][feld]
    assert eigen["templates"] == haupt["name"]
    assert eigen["op"]["check_readings"] == haupt["op"]["check_readings"]
    assert haupt["roles"]["blind_reader"].items() <= (
        eigen["roles"]["blind_reader"].items()
    )


def test_grenzen_reichen_fuer_jede_wiederholte_lesung():
    vorlage = WURZEL / "bewerbung" / "advice_kinds" / "lesung" / "profile.toml"
    profil = tomllib.loads(vorlage.read_text("utf-8"))

    aufrufe = profil["limits"]["max_agent_calls"]
    assert aufrufe == 4
    assert profil["limits"]["max_claude_cost_usd"] >= (
        aufrufe * profil["blind_reader"]["max_budget_usd"]
    )
