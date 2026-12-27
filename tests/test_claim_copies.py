"""Die Kopien unter ``eingabe/`` sind Byte für Byte die von vor der Datenbank."""

from objekt_hilfen import ablegen

from bewerbung.claim_inputs import collect
from bewerbung.daten import Orte
from bewerbung_ops.entry_files import write_entries

OBJEKTE = [
    {"art": "projekt", "id": "kiesel", "commit": "a" * 40, "date": "2026-11-03",
     "passages": [
         {"source": "README.md:3-4", "section": None,
          "text": "Kiesel sortiert: „nach Größe“.\n  Zweite Zeile. "},
         {"source": "README.md:6", "section": "Zahlen",
          "text": "Hier steht: er betreut 40 Server."},
         {"source": "README.md:8", "section": "Rest", "text": "null"},
     ],
     "parts": [{"path": "build", "language": "Python", "files": 12,
                "source": "build/deploy.py"}],
     "packages": ["build/requirements.txt", "web/composer.json"]},
    {"art": "projekt", "id": "moos", "commit": "b" * 40, "date": "2026-12-01",
     "passages": [{"source": "README:1", "section": "Moos: Pflege",
                   "text": "\u2028Schatten\n- [ ] a: b\n"}],
     "parts": [], "packages": []},
    {"art": "quelle", "id": "lob", "typ": "empfehlung", "titel": "Lob vom Team",
     "projekt": "projekt:kiesel", "ordner": "kiesel", "fundstelle": "docs/a.md:3",
     "frage": "Was lief gut?", "zitat": "Sehr gute\nDeploys.",
     "gefunden": "2026-12-01", "datum": "2026-11-03", "commit": "c" * 40},
    {"art": "quelle", "id": "server", "typ": "dokument", "titel": "Notiz",
     "zitat": "Er betreut 40 Server."},
    {"art": "aussage", "id": "deploy", "text": "Baut Deploys.",
     "status": "bestaetigt", "typ": "tatsache", "umfang": "grundentwurf",
     "datum": "2026-11-03", "commit": "d" * 40, "projekt": "projekt:kiesel",
     "quellen": ["quelle:server", "projekt:moos", "quelle:lob"],
     "frueher": ["Baut alles."],
     "urteil": {"grund": "Stimmt so.", "datum": "2026-12-01"}},
    # Sortiert wie Dateinamen steht rad-2 vor rad; vom gleichen Text gilt der erste.
    {"art": "aussage", "id": "rad", "text": "Repariert Räder.",
     "status": "bestaetigt"},
    {"art": "aussage", "id": "rad-2", "text": "Repariert  Räder.",
     "status": "bestaetigt"},
    {"art": "aussage", "id": "plan", "text": "Plant in Schritten.",
     "status": "offen", "quellen": ["projekt:moos"]},
    {"art": "aussage", "id": "Übung", "text": "Übt täglich: Klavier.",
     "status": "offen", "umfang": "einzelbeispiel"},
    {"art": "aussage", "id": "zahl", "text": "Er betreut 40 Server.",
     "status": "abgelehnt"},
]
BESTAETIGT = [{"text": "Er spricht Dänisch.", "projekt": "Moos", "quelle": "Gespräch im Mai"}]
# Mit diesen Objekten und BESTAETIGT als confirmed/a.yaml am Commit d42746d
# erzeugt, als die Objekte noch YAML-Dateien waren.
ERWARTET = {
    "aussagen/belegt.yaml": r"""
- id: 2576078f75adfa16
  text: Er spricht Dänisch.
  status: bestaetigt
  quellen:
  - titel: Fundstelle zu Moos
    fundstelle: Gespräch im Mai
- id: deploy
  text: Baut Deploys.
  status: bestaetigt
  quellen:
  - titel: Notiz
  - titel: Projekt moos
  - titel: Lob vom Team
    fundstelle: docs/a.md:3
    zitat: 'Sehr gute

      Deploys.'
  projekt: kiesel
  umfang: grundentwurf
- id: rad-2
  text: Repariert  Räder.
  status: bestaetigt
  quellen: []
""",
    "aussagen/offen.yaml": r"""
- id: plan
  text: Plant in Schritten.
  status: offen
  quellen:
  - titel: Projekt moos
- id: Übung
  text: 'Übt täglich: Klavier.'
  status: offen
  quellen: []
  umfang: einzelbeispiel
""",
    "projekte/kiesel.yaml": r"""
art: projekt
id: kiesel
commit: aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa
date: '2026-11-03'
passages:
- source: README.md:3-4
  section: null
  text: "Kiesel sortiert: „nach Größe“.\n  Zweite Zeile. "
- source: README.md:8
  section: Rest
  text: 'null'
parts:
- path: build
  language: Python
  files: 12
  source: build/deploy.py
packages:
- build/requirements.txt
- web/composer.json
""",
    "projekte/moos.yaml": r"""
art: projekt
id: moos
commit: bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb
date: '2026-12-01'
passages:
- source: README:1
  section: 'Moos: Pflege'
  text: "\LSchatten\n- [ ] a: b\n"
parts: []
packages: []
""",
}


def test_kopien_sind_byte_gleich(tmp_path):
    daten, arbeit = tmp_path / "daten", tmp_path / "arbeit"
    daten.mkdir()
    ablegen(daten, *OBJEKTE)
    write_entries(daten / "confirmed/a.yaml", BESTAETIGT)

    collect(Orte(tmp_path / "c", daten, config_fehlt=False), {}).write(arbeit)

    eingabe = arbeit / "eingabe"
    assert {
        str(p.relative_to(eingabe)): p.read_bytes()
        for p in eingabe.rglob("*") if p.is_file()
    } == {name: text.removeprefix("\n").encode() for name, text in ERWARTET.items()}
