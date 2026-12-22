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
  mit Attrappen-Rollen.
- **Fehlt:** ein belegter Lauf mit echtem Modell samt Beispielausgabe;
  Stellenseiten lesen (heute ist die Stelle eine Datei); der Update-Ablauf.

## Drei Zusagen

- **Allgemein:** Das Paket enthält keine Daten einer bestimmten Person;
  Beispiele und Tests nutzen erfundene Daten.
  Siehe [Gedanke](docs/bedienung.md#gedanke).
- **Kontaktdaten bleiben draußen:** Die Rollen sehen nur Platzhalter wie
  `{{kontakt.telefon}}`; ein Skript ohne KI setzt die echten Werte lokal
  ein. Siehe [Kontaktdaten einsetzen](docs/kontaktdaten.md#kontaktdaten-einsetzen).
- **Prüfen statt glauben:** Jede Tatsache über dich braucht einen Beleg
  in der Fassung oder den Belegen; eine unbelegte Aussage nennt die
  Freigabe, und du bestätigst oder streichst sie.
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

**4. Bewerbung mit echtem Modell** (ungeprüft; braucht ein Konto)

Mit Attrappen-Rollen belegt `tests/test_start.py::test_lauf_haelt_zur_freigabe_mit_ausgabe`
den Halt zur Freigabe; mit echtem Modell ist der Lauf nicht geprüft.

1. Kopiere `beispiele/profil.toml` nach `~/.config/ki-dev-bewerbung/profil.toml`
   und ersetze `MODELL` (ungeprüft).
2. Starte die Bewerbung (ungeprüft):

   ```sh
   python -m bewerbung start beispiele/fall/stelle.md
   ```

3. Beantworte die Vorabfragen und gib frei mit dem Befehl hinter
   `Fortsetzen:`, den `start` zeigt (ungeprüft).

Aufwand ohne Befund: 6 Aufrufe des Modells (Auswähler für die
Vorabfragen, dann Auswähler, Schreiber, Prüfer, Brief-Leser, HR-Leser;
`beispiele/profil.toml` erlaubt höchstens 19), echte Tokens, mindestens
2 Halte (Vorabfragen, Freigabe); die Dauer ist ungeprüft. Der Lauf
schreibt nach `beispiele/fall/`.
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

Nicht hier: deine eigenen Bewerbungen (eigenes Repo) und der Renderer der
Karriere-Seite (Vorlage-Repo), siehe [Abgrenzung](docs/bedienung.md#abgrenzung).

## Tests

```sh
python -m pytest
```

Die Rollen sind in den Tests Attrappen (`executor = "mock"`).

## Lizenz

MIT, siehe [LICENSE](LICENSE).
