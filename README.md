# ki-dev-bewerbung

**Ein Ablauf-Paket für [ki-dev](https://github.com/blaumohn/ki-dev): Aus
einer Stelle und deinen Lebenslauf-Daten entstehen ein Anschreiben, eine
angepasste Lebenslauf-Fassung und ein E-Mail-Vorschlag, geprüft und von
dir freigegeben.**

<pre>
 Stelle + Datenordner   stelle.md, lebenslauf.yaml, anschreiben/
        │
 Auswähler              wählt Fassung, Bogen und höchstens fünf Belege
        │
 Schreiber              schreibt das Anschreiben in die Plätze des Bogens
        │
 Prüfer, zwei Leser     prüfen nur lesend; ein Befund führt zur Korrektur
        │
 Freigabe               du liest ausgabe/ und gibst frei, änderst oder lehnst ab
</pre>

**Stand**
<!-- Vorgänge: bewerbung-wml (Epic), bewerbung-wml.100 (dieses README), bewerbung-wml.101 (Widersprüche in Doku und Paketangaben) -->

- **Läuft:** der ganze Ablauf von der Stelle bis zur Freigabe, mit
  Korrekturrunden, Vorabfragen und Restliste; das Einsetzen der
  Kontaktdaten ohne KI; der Markdown-Befehl. Die Tests fahren den Ablauf
  mit Attrappen-Rollen; ein echter Lauf ist aufgezeichnet.
- **Fehlt:** Stellenseiten lesen (heute ist die Stelle eine Datei); der Update-Ablauf.

## Drei Zusagen

- **Allgemein:** Das Paket enthält keine Daten einer bestimmten Person;
  Beispiele und Tests nutzen erfundene Daten.
  Siehe [Gedanke](docs/bedienung.md#gedanke).
- **Kontaktdaten bleiben draußen:** Die Rollen sehen nur Platzhalter wie
  `{{kontakt.telefon}}`; ein Skript ohne KI setzt die echten Werte lokal
  ein. Siehe [Kontaktdaten einsetzen](docs/kontaktdaten.md#kontaktdaten-einsetzen).
- **Prüfen statt glauben:** Jede Tatsache über dich braucht einen Beleg
  in der Fassung oder den Belegen; eine unbelegte Aussage nennt die
  Freigabe mit Ort, Fundstelle und belegtem Wert, und du beantwortest jede
  ausdrücklich: `confirmed` für bestätigt, `rejected` für gestrichen.
  Siehe [Rollen und Kosten](docs/rollen.md#rollen-und-kosten).

## Installation und Voraussetzungen

- Python ab 3.11, ki-dev, `bd` und `git` im PATH
- für Schritt 4: ki-dev-Profil mit Modellzugang (Muster `beispiele/profil.toml`)

Installiere die Abhängigkeiten aus `pyproject.toml` im Ordner dieses
Repos:

```sh
python -m pip install plumbum jsonschema pyyaml
```

## Beispiel: eine Bewerbung

Der mitgelieferte Fall `beispiele/fall` (erfundene Person, erfundene
Stelle) gilt, solange es keine `config.toml` gibt. Alle Befehle laufen
im Ordner dieses Repos.

**1. Pfade zeigen** (ohne Konto, Sekunden;
belegt von `tests/test_start.py::test_ohne_config_gilt_der_beispielordner`)

```sh
python -m bewerbung pfad
```

Ausgabe, gekürzt:

```text
Ohne config.toml gilt der Beispielordner.
Datenordner: …/beispiele/fall
Läufe: …/beispiele/fall/laeufe
```

**2. Lebenslauf als Markdown lesen** (ohne Konto, Sekunden;
belegt von `tests/test_markdown.py::test_beispiel_lebenslauf_als_markdown`)

```sh
python -m bewerbung markdown beispiele/fall/lebenslauf.yaml
```

Ausgabe, Anfang:

```text
# titel

Softwareentwicklung
```

**3. Kontaktdaten einsetzen, Demo-Lauf** (ohne Konto, Sekunden;
belegt von `tests/test_einsetzen.py::test_ohne_kontaktdatei_gelten_demo_daten`)

```sh
demo=$(mktemp -d)/fall && mkdir "$demo"
cp beispiele/fall/lebenslauf.yaml "$demo"
XDG_CONFIG_HOME=$(mktemp -d) python kontakt/einsetzen.py \
  "$demo" --ziel "$(mktemp -d)"
```

Ausgabe auf stderr und stdout, gekürzt:

```text
ACHTUNG: …/kontakt.yaml fehlt. Es werden DEMO-DATEN eingesetzt, keine echten Kontaktdaten.
Geschrieben: …/lebenslauf.yaml
Geschrieben: …/kontaktdaten.yaml
```

**4. Bewerbung mit echtem Modell** (braucht ein Konto; belegt von einem
echten Lauf am 22.12.2026, aufgezeichnet in
[docs/beispiel-lauf.md](docs/beispiel-lauf.md))

1. Kopiere `beispiele/profil.toml` nach `~/.config/ki-dev-bewerbung/profil.toml`
   und ersetze `MODELL`. Der Lauf nutzte `claude-fable-5-2` (Auswähler,
   Schreiber), `claude-opus-5-5` (Prüfer, Leser ohne Vorwissen) und
   `claude-sonnet-5-5` (Korrektor, Brief-Leser).
2. Starte die Bewerbung:

   ```sh
   python -m bewerbung start beispiele/fall/stelle.md
   ```

3. Beantworte die Vorabfragen und gib frei mit dem Befehl hinter
   `Fortsetzen:`, den `start` zeigt.

Auszug der ersten Vorabfrage, gekürzt:

```text
Frage 1 (motivation):
    Warum die Beispielwerk GmbH und die Tourenplanung für Lastenräder? […]
Vorschlag 3:
    Ich entwickle seit Jahren Webdienste in Python und suche dafür eine Aufgabe mit einem greifbaren fachlichen Kern wie der Planung von Touren.
```

Anfang des Anschreibens (ohne die Anrede):

```text
# Bewerbung: Softwareentwicklung (w/m/d)

ich bewerbe mich für Ihr Planungsteam. Automatische Tests habe ich bei der Nordlicht Software AG eingeführt, wo ich von 2021 bis 2026 Webdienste in Python entwickelt habe.
```

Kosten dieses Laufs: 24 Aufrufe des Modells, 3,77 USD (22.12.2026); die
Dauer ist nicht aufgezeichnet. Der Lauf schreibt nach `beispiele/fall/`.
Ohne Befund wären es 6 Aufrufe (Auswähler für die Vorabfragen, dann
Auswähler, Schreiber, Prüfer, Brief-Leser, HR-Leser;
`beispiele/profil.toml` erlaubt höchstens 19). Der echte Lauf brauchte mehr:

- 12 Aufrufe bis zur ersten Freigabe (eine Korrektur des Prüfers, eine nach
  Einwand des Lesers);
- die Streichung der unbelegten Aussagen an der Freigabe (`freigeben` mit
  `confirmed: []`; heute nennt `rejected` die gestrichenen ausdrücklich) löste einen neuen Durchgang ab der Auswahl aus, 12
  weitere Aufrufe, davon 8 bis zur Grenze 20; heute korrigiert der
  Korrektor stattdessen den geprüften Brief, ohne neuen Fund 4 Aufrufe;
- die 19 aus `beispiele/profil.toml` reichten nicht; der Lauf stand an der
  Grenze 20 und lief mit 28 weiter.

Siehe [Start](docs/bedienung.md#start) und
[Rollen und Kosten](docs/rollen.md#rollen-und-kosten).

## Eigene Daten

Deine Einstellungen liegen unter `~/.config/ki-dev-bewerbung/`
(oder `$XDG_CONFIG_HOME/ki-dev-bewerbung/`):

| Datei | Inhalt |
|---|---|
| `config.toml` | `daten = "/absoluter/pfad"` nennt deinen Datenordner |
| `profil.toml` | ki-dev-Profil mit den Rollen |

Im Datenordner liegen `lebenslauf.yaml` (oder `lebenslauf/`) und
`anschreiben.md` (oder `anschreiben/` mit Bögen). Weiter in
[Start](docs/bedienung.md#start), [Daten](docs/daten.md) und
[Kontaktdaten](docs/kontaktdaten.md).

## Begriffe

| Name | Bedeutung |
|---|---|
| Ablauf | `bewerbung.toml`: Zustände und Übergänge für ki-dev |
| Lauf | eine Ausführung des Ablaufs |
| Bewerbung | eine Nummer wie `0001` mit eigenem Arbeitsordner |
| Stelle | die Datei mit der ausgeschriebenen Stelle |
| Fassung | eine Lebenslauf-Datei; die gebaute Fassung geht an die Rollen |
| Bogen | Vorlage für das Anschreiben mit Plätzen |
| Platz | eine Lücke im Bogen, die der Schreiber füllt |
| Platzhalter | nur `{{kontakt.…}}`; das Einsetzen füllt ihn lokal |
| Anschreiben | der Text an die Firma, gebaut aus dem Bogen |
| Beleg | ein Auszug aus deinen Daten, der eine Aussage stützt |
| Befund | eine Beanstandung, die eine Korrektur auslöst |
| Restliste | `ausgabe/restliste.yaml`: Funde und Befunde, die an der Freigabe offen sind |
| Auswähler, Schreiber, Prüfer, Korrektor | Rollen, siehe [Rollen und Kosten](docs/rollen.md#rollen-und-kosten) |
| Brief-Leser, HR-Leser | prüfende Leser, siehe [HR-Leser](docs/rollen.md#leser-ohne-vorwissen-und-einwände) |
| Halt | jede Rückfrage des Laufs an dich |
| Freigabe | der letzte Halt: freigeben, ändern oder ablehnen |
| Programm | Code ohne KI, der Eingaben und Ausgaben prüft |
| Update-Ablauf | geplanter zweiter Ablauf: du meldest ein Ereignis (etwa ein Vorstellungsgespräch), er aktualisiert Notizen und Zustand der Bewerbung und bereitet Folgenachrichten vor; fehlt noch |

## Was wo liegt

| Ort | Inhalt |
|---|---|
| `bewerbung.toml` | der Ablauf |
| `bewerbung/` | der Befehl `python -m bewerbung` |
| `bewerbung_ops/` | Programm des Ablaufs |
| `templates/` | Texte für die Rollen und die Freigabe |
| `kontakt/` | Skript zum Einsetzen der Kontaktdaten |
| `beispiele/` | erfundener Fall, Profil, Schemas |
| `tests/` | Tests |
| [docs/bedienung.md](docs/bedienung.md) | Start, mehrere Bewerbungen, Überarbeiten |
| [docs/rollen.md](docs/rollen.md) | Rollen, Kosten, Leser, Restliste |
| [docs/daten.md](docs/daten.md) | Schema, Fassungen, Bögen, Bausteine, Felder |
| [docs/kontaktdaten.md](docs/kontaktdaten.md) | Kontaktdaten einsetzen |
| [docs/beispiel-lauf.md](docs/beispiel-lauf.md) | echter Lauf mit Modell, Halt für Halt |

Nicht hier: deine eigenen Bewerbungen (eigenes Repo) und der Renderer der
Karriere-Seite (Vorlage-Repo), siehe [Abgrenzung](docs/bedienung.md#abgrenzung).

## Tests

```sh
python -m pytest
```

Die Rollen sind in den Tests Attrappen (`executor = "mock"`).

## Lizenz

MIT, siehe [LICENSE](LICENSE).
