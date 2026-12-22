# ki-dev-bewerbung

Ablauf-Paket für [ki-dev](https://github.com/blaumohn/ki-dev): Aus einer Stelle, den eigenen
Lebenslauf-Daten und Anschreiben-Bögen entstehen ein Vorschlag,
ein Anschreiben und eine angepasste Lebenslauf-Fassung.
Eine Rolle `auswaehler` wählt aus allen Fassungen Lebenslauf, Bogen und
höchstens fünf Belege; eine eigene Rolle `schreiber` schreibt mit kleinem
Kontext den Brief. Ein dritter Agent prüft das Ergebnis nur lesend.
Befunde zum Brief beheben Korrekturrunden mit gezielten Ersetzungen,
später durch die günstigere Rolle `korrektor`; dann gibt der Mensch
frei.

**Stand: Entwurf.** Der Ablauf trennt Auswahl und Brief: Die Auswahl
sieht Stelle und die Liste der Fassungen und Bögen und liest gezielt;
das Programm prüft Belege und Auswahl und baut die Fassung. Der Schreiber sieht nur Stelle,
gebaute Fassung, Belege und gewählten Bogen und füllt die Plätze. Der
Prüfer liest das Ergebnis gegen gebaute Fassung und Belege. Befunde zum
Brief gehen in Korrekturrunden, die nur die beanstandeten Sätze
ersetzen. Eine unbelegte Aussage ersetzt niemand still: Die Freigabe nennt
sie, und du bestätigst, was stimmt. Ohne Befund hält der Lauf zur Freigabe.
Die Arbeit steht in
den Vorgängen (Präfix `bewerbung`, Epic `bewerbung-wml`).

## Gedanke

- **Allgemein:** Das Paket enthält keine Daten einer bestimmten Person.
  Beispiele und Tests nutzen erfundene Stellen und erfundene Daten.
- **Kontaktdaten bleiben draußen:** Der Agent sieht nur Platzhalter
  wie `{{kontakt.telefon}}`. Ein Skript ohne KI setzt die echten Werte
  lokal ein, außerhalb der Agenten-Container.
- **Prüfen statt glauben:** Tatsachen über die Person müssen belegt
  sein, in der gebauten Fassung oder den Belegen; die Passung zur Stelle
  darf als Folgerung im Brief stehen. Erfundenes wird zurückgewiesen.
- **Klein anfangen:** Erste Scheibe sind Auswahl, Schreiber, Prüfer und Halt zur
  Freigabe. Stellenseiten lesen und der Update-Ablauf kommen danach.

## Start

Der Befehl braucht Python ab 3.11 mit PyYAML, Plumbum und jsonschema
(`python3 -m pip install plumbum jsonschema`; `pyproject.toml`
deklariert beide) sowie
ki-dev, `bd` und `git` im PATH. Er startet sie über Plumbum. `git`,
`bd` und `ki-dev workdir init` haben eine Zeitgrenze von 300 Sekunden;
den Ablauf selbst begrenzt nichts, weil er beliebig lange beim Menschen
hält. Ein Programm, das nicht startet, die Zeit überschreitet oder mit
Exitcode ungleich 0 endet, bricht den Befehl mit einer Meldung ab, die
das nennt und höchstens die letzten Zeilen von stderr zeigt. Scheitert
`git rev-parse --local-env-vars`, bricht der Befehl ebenfalls ab. Starte
ihn im Ordner dieses Repos:

```sh
python -m bewerbung start STELLE --titel "Titel der Bewerbung"
```

`STELLE` ist die Datei mit der Ausschreibung. Der Befehl legt die
Bewerbung an, startet den Ablauf und zeigt alle Pfade und die Befehle
zum Fortsetzen, zum Ändern und zum Bestätigen. `--max-zeichen` begrenzt die Übergabe an
eine Rolle; ohne Angabe gelten 60000 Zeichen. Ohne `--titel` heißt die Bewerbung
`Bewerbung NNNN` mit ihrer Nummer. Ein `--titel` mit `{{` oder `}}`
bricht den Befehl ab, bevor er etwas anlegt; der Titel steht im
Anschreiben für `{{bewerbung.titel}}`, siehe
[Felder der Bewerbung](#felder-der-bewerbung).
`--sprache XX` legt die Sprache der Bewerbung fest, zwei Kleinbuchstaben
wie ein Sprachordner (`de`, `en`); ohne die Angabe hat die Bewerbung
keine Sprache. Das Paket liefert die Datumsformen für `de` und `en`
mit, siehe [Felder der Bewerbung](#felder-der-bewerbung). Möglich sind
nur Sprachen der Karriere-Vorlage (`CONTENT_LANGS`): Du wählst nur
Stellen, die du lesen kannst. Das Paket prüft `CONTENT_LANGS` nicht; die
Regel gilt für dich. Hat die Sprache keine Datumsform oder besteht sie
nicht aus zwei Kleinbuchstaben, bricht der Befehl ab, bevor er etwas
anlegt; die Meldung nennt `[sprachen.XX]`.
`python -m bewerbung pfad` zeigt die Pfade und jede Bewerbung.

### Mehrere Bewerbungen am Tag

```bash
python -m bewerbung start stellen/a.md stellen/b.md stellen/c.md
python -m bewerbung stand
```

`start` mit mehreren Stellen legt je Stelle eine Bewerbung an und fährt
sie nacheinander, jede bis zu ihrem ersten Halt. Scheitert eine, laufen
die übrigen weiter; am Ende stehen die Fehler und die Übersicht.
`--titel` gilt nur für eine einzelne Stelle.

`stand` zeigt die Übersicht jederzeit: zuerst die Bewerbungen, die auf
dich warten, mit Ordner, möglichen Antworten und Befehl, danach
abgebrochene mit Grund und die Kosten aller Läufe. Es ändert nichts.

Nennt eine Stelle keinen Stellentitel, gib ihn mit `--titel` an. Ohne
ihn fragt der Schreiber danach.

Deine Einstellungen liegen unter `$XDG_CONFIG_HOME/ki-dev-bewerbung/`,
sonst unter `~/.config/ki-dev-bewerbung/`:

- `config.toml`, freiwillig: `daten = "/absoluter/pfad"` nennt deinen
  Datenordner und ist Pflicht, sobald es die Datei gibt; fehlt `daten`,
  bricht der Befehl mit `daten: fehlt` ab. Ohne die ganze Datei gilt
  `beispiele/fall` mit dem Schema
  `beispiele/schemas/lebenslauf.schema.json`, und der Befehl sagt es.
  Ebenso freiwillig nennt `schema = "/absoluter/pfad.json"` ein
  JSON-Schema für die Lebenslauf-Daten, siehe [Schema](#schema).
  Tabellen `[sprachen.XX]` legen die Sprachen der Sprachordner und ihr
  Datum fest, siehe [Felder der Bewerbung](#felder-der-bewerbung); für
  `de` und `en` liefert das Paket sie in `bewerbung/sprachen.toml` mit.
  `max_zeichen = 220000` ist die Vorgabe für `--max-zeichen`, ohne
  Angabe 60000; viele Lebenslauf-Fassungen brauchen mehr.
  `korrekturrunden = 1` legt fest, wie viele Korrekturrunden der
  Schreiber übernimmt, bevor der Korrektor folgt; eine ganze Zahl ab 0,
  ohne Angabe 1, siehe [Rollen und Kosten](#rollen-und-kosten). Ein
  anderer Wert bricht den Befehl ab, bevor er etwas anlegt.
  `reader_rounds = 1` legt fest, wie oft der HR-Leser mit offenen
  Einwänden eine Korrekturrunde auslösen darf; Regel wie bei
  `korrekturrunden`, ohne Angabe 1, siehe
  [Leser ohne Vorwissen](#leser-ohne-vorwissen-und-einwände).
  Der Befehl prüft `config.toml` mit einem JSON Schema (jsonschema); die
  Felder sind `daten`, `schema`, `sprachen`, `korrekturrunden`,
  `reader_rounds` und `max_zeichen`. Ein
  unbekanntes Feld, ein falscher Typ, ein leerer Text oder ein relativer
  Pfad bricht ihn ab, und die Meldung nennt `config.toml` und den
  Feldpfad, etwa `config.toml: korrekturrunden: ganze Zahl ab 0
  erwartet`, nie den Wert. Fehlt `config.toml` ganz, gilt die
  Beispielkonfiguration `beispiele/config.toml`; das ist der einzige
  Ersatz, ein ungültiger Inhalt wird nie durch sie ersetzt.
  Inhalt wie Kopf, Gruß oder Vermerk des Anschreibens steht nicht hier,
  sondern in Bausteinen, siehe [Bausteine](#bausteine).
- `profil.toml`, Pflicht: ein ki-dev-Profil nur mit Rollen,
  `[container]` und `[limits]`. Nimm `beispiele/profil.toml` als Muster.

Mit `[container]` ohne `references` bindet ki-dev nur den Arbeitsordner
und das Git-Repo dazu ein, nicht deine anderen Bewerbungen.

Im Datenordner liegen von dir entweder `lebenslauf.yaml` oder ein Ordner
`lebenslauf/` mit YAML-Dateien und entweder `anschreiben.md` oder ein
Ordner `anschreiben/` mit Markdown-Bögen, siehe
[Anschreiben-Bögen](#anschreiben-bögen). Der Befehl kopiert sie in den
Arbeitsordner und legt an:

- `bewerbungen/0001/`: Arbeitsordner mit `ausgabe/`
- `basis/0001/`: das Git-Repo dazu
- `profile/0001.toml`: Profil dieser Bewerbung
- `laeufe/`: Daten der Läufe
- `antworten/0001.yaml`: erst, wenn du eine Vorabfrage beantwortest,
- `confirmed/0001.yaml`: erst, wenn du etwas bestätigst,
  siehe **Unbelegte Aussagen** unten; was dort von früheren Bewerbungen liegt,
  gilt in neuen Läufen als belegt

Ist eine Eingabe, `config.toml`, `profil.toml` oder der Datenordner ein
symbolischer Link, bricht der Befehl ab; trage dann den echten Pfad ein.
Das Profil prüft ki-dev beim Start des Ablaufs. Lehnt es das Profil ab,
nennt ki-dev den Grund, und der Befehl löscht die neue Bewerbung wieder.

Am Halt liegen `ausgabe/vorschlag.yaml`, `ausgabe/anschreiben.md`,
`ausgabe/lebenslauf.yaml` und `ausgabe/email.md` im Arbeitsordner; hat
die KI keinen Bogen gewählt, fehlt `anschreiben.md`, und die Freigabe
sagt „kein Anschreiben“. `email.md` ist der Vorschlag für eine
Bewerbung per E-Mail mit den Zeilen `An:` und `Betreff:` und dem
Begleittext, siehe [Rollen und Kosten](#rollen-und-kosten). Sie fehlt,
wenn die Stelle E-Mail ausschließt oder es kein Anschreiben gibt; die
Freigabe sagt dann, warum. Lies alle Dateien und führe
dann den Befehl hinter `Fortsetzen:` aus, den `start` gezeigt hat. Er
geht aus jedem Ordner. Statt `freigeben` geht auch `ablehnen`. Beides
beendet den Lauf, die Dateien bleiben liegen.

Willst du etwas anders, antworte mit `aendern` und einem Hinweis. Den
Befehl dazu zeigt `start` hinter `Ändern:`; ersetze darin den
Beispieltext hinter `hinweis`, etwa:

```sh
ki-dev -f bewerbung.toml resume 0001 \
  --answer '{"event": "aendern",
    "hinweis": "Anschreiben kürzer, drei Absätze."}' \
  --runs-dir DATENORDNER/laeufe
```

Das Programm hängt den Hinweis an `ausgabe/hinweise.yaml` an. Die KI
überarbeitet dann ihre letzte Antwort: erst die Auswahl, dann der
Schreiber seinen letzten Brief. Programm und Prüfer prüfen neu,
und der Lauf hält wieder zur Freigabe. Frühere Hinweise gelten weiter,
der neueste geht vor. Derselbe Hinweis zweimal direkt nacheinander zählt
einmal. Ein neuer Lauf löscht die Hinweise des früheren Laufs. Ohne
Hinweis, mit leerem Hinweis oder mit mehr als 2000 Zeichen weist ki-dev
die Antwort ab, und der Lauf bleibt am Halt.
Betrifft der Hinweis nur das Anschreiben (samt E-Mail), antworte mit
`brief_aendern` statt `aendern`; den Befehl zeigt `start` hinter
`Brief ändern:`, der Beispieltext hinter `hinweis` ist ebenso zu
ersetzen, etwa:

```sh
ki-dev -f bewerbung.toml resume 0001 \
  --answer '{"event": "brief_aendern",
    "hinweis": "Anschreiben kürzer, drei Absätze."}' \
  --runs-dir DATENORDNER/laeufe
```

Der Unterschied: `aendern` wiederholt die Auswahl, und der
schon geprüfte Lebenslauf kann sich dabei ändern. `brief_aendern` legt
den Hinweis ebenso in `ausgabe/hinweise.yaml` ab (ein späteres `aendern`
zeigt ihn auch der Auswahl), geht aber ohne neue Auswahl direkt an den
Schreiber: Der Lebenslauf bleibt unverändert, und es kostet einen Aufruf
der KI weniger. Danach prüfen Programm und Prüfer wie sonst, und der Lauf
hält wieder zur Freigabe. Der Zähler der Korrekturrunden beginnt wieder
bei 0. Dieselben Grenzen gelten für den Hinweis. Gibt es kein
Anschreiben, legt `brief_aendern` nichts ab, ruft keine KI und hält mit
einer Meldung erneut zur Freigabe; dann hilft nur `aendern`.
Ein Hinweis ersetzt keinen Beleg: Was du darin über dich schreibst, muss
in den Lebenslauf-Daten stehen, sonst gilt es als unbelegt und steht in der
Freigabe statt als Befund beim Schreiber, siehe
**Unbelegte Aussagen**. Der Prüfer sieht den Hinweis nicht. Schreib keine Kontaktdaten hinein; sie setzt
nur das Skript ein. Nach einem Hinweis sieht jede Rolle auch ihre letzte
Antwort; `--max-zeichen` muss dafür Platz lassen.

**Unbelegte Aussagen.** Meldet der Prüfer eine Aussage über dich, die weder
die Lebenslauf-Daten noch die Belege tragen, ersetzt der Schreiber sie nicht
still. Der Lauf hält deswegen nicht an: Brief-Leser und HR-Leser lesen wie
sonst, und die Freigabe zeigt zuerst jede Aussage der letzten Prüfung mit
Nummer, Ort (Anschreiben oder E-Mail, Belege oder Lebenslauf) und wörtlichem
Zitat. Meldet der Prüfer zugleich Befunde, gehen diese sofort in die
Korrektur; der nächste Prüfer meldet noch Unbelegtes neu. Solange Aussagen
offen sind, braucht `freigeben` die Nummern derer, die stimmen. Den Befehl
zeigt `start` hinter `Mit unbelegten Aussagen:`; das Beispiel bestätigt
nichts, die Nummern trägst du selbst ein:

```sh
ki-dev -f bewerbung.toml resume 0001 \
  --answer '{"event": "freigeben", "confirmed": []}' \
  --runs-dir DATENORDNER/laeufe
```

Nennst du alle Nummern, ist der Lauf ohne weiteren Aufruf der KI beendet.
Sonst endet er noch nicht: Die nicht genannten Aussagen gelten als
gestrichen, Auswahl oder Schreiber entfernen sie, die Kontrollen laufen neu,
und der Lauf hält wieder in `freigabe`. Bei `aendern` und `brief_aendern` ist
`confirmed` freiwillig: Genannte Nummern sind bestätigt, die übrigen bleiben
offen, ohne Streichung. `ablehnen` braucht nichts. Fehlt `confirmed` bei
`freigeben` mit offenen Aussagen, oder ist eine Nummer unbekannt, doppelt
oder keine ganze Zahl (auch `1.0`), hält der Lauf mit einer Meldung wieder in
`freigabe` und schreibt nichts.

Bestätigte Angaben gelten im Rest des Laufs als belegt: Prüfer, Auswahl,
Schreiber und Korrektor sehen sie in einem eigenen Abschnitt. Das Paket
legt sie je Bewerbung in `DATENORDNER/confirmed/NNNN.yaml` ab, einer Liste
von Einträgen mit `text`. Den Pfad nennt `eingabe/ablauf.json` als
`confirmed_file`. Ist eine vorhandene Datei dort ungültig, bricht der Lauf
mit Datei und Feldpfad ab und lässt die Datei unverändert.

Neue Läufe nutzen das Bestätigte früherer Bewerbungen: `start` kopiert
jede Datei `DATENORDNER/confirmed/*.yaml` nach `eingabe/confirmed/` des
Arbeitsordners. Der erste Schritt des Laufs liest sie nach Dateinamen
sortiert; jeder Text gilt von Anfang an als belegt, für Auswahl,
Schreiber, Prüfer und Korrektor, und kommt in der Liste nur einmal vor.
Bestätigst du im neuen Lauf weitere Aussagen, sehen spätere Übergaben beide
zusammen. Ohne den Ordner `confirmed/` läuft alles wie bisher. Ist eine
Datei ungültig (kein YAML, keine Liste, Eintrag ohne `text`, leerer Text,
unbekanntes Feld), hält der Lauf vor dem ersten Aufruf der KI und nennt
Datei und Feldpfad, nie den Wert. Ein symbolischer Link in `confirmed/`
bricht `start` ab, bevor es etwas anlegt.

**Vorabfragen.** Vor dem ersten Brief eines Laufs hält der Lauf einmal in
`pre_question`. Eine frische Sitzung des Auswählers schlägt höchstens drei
Fragen vor, die dein Urteil brauchen: genau eine zur Motivation, freiwillig
eine zum tragenden Beleg und eine zum stärksten Einwand eines HR-Lesers. Zu
jeder Frage stehen zwei bis drei Vorschläge mit Fundstelle und dem Wert dort.
Die Fundstelle (`source`) ist ein Verweis in deine Lebenslauf-Daten, eine
bestätigte Angabe oder eine frühere Antwort oder deren bestätigte Fassung im
Wortlaut; das Programm prüft sie. Ist eine ungültig, schlägt die Rolle einmal
erneut vor, danach entfällt nur der ungültige Vorschlag. Du antwortest je Frage
mit der Nummer eines Vorschlags oder mit eigenem Text:

```bash
ki-dev -f bewerbung.toml resume 0001 --answer '{"event": "answered", "answers": [{"number": 1, "suggestion": 2}, {"number": 2, "text": "…"}]}' --runs-dir DATENORDNER/laeufe
```

Eine nicht genannte Frage ist weggelassen; ohne Antwort zur Motivation nennt
der Brief keinen Grund. Eine unbekannte oder doppelte Nummer schreibt nichts,
der Lauf fragt erneut.

Hast du eine Frage mit eigenem Text beantwortet, stimmt der Lauf die Antwort
mit dir ab, bevor geschrieben wird. Eine frische Sitzung des Auswählers
urteilt, ob sie im Brief trägt, nennt Grund und Fehlendes und legt eine
Fassung in ein bis zwei Sätzen vor. Passen ihre Nummern nicht zu deinen
Antworten, antwortet sie einmal erneut; danach hält der Lauf mit Fehler. Am
zweiten Halt (`pre_wording`) entscheidest du zu jeder gezeigten Nummer:

```bash
ki-dev -f bewerbung.toml resume 0001 --answer '{"event": "answered", "answers": [{"number": 1, "confirm": true}, {"number": 2, "text": "…"}, {"number": 3, "omit": true}]}' --runs-dir DATENORDNER/laeufe
```

`confirm` übernimmt die Fassung, `text` ersetzt sie ohne weiteres Urteil,
`omit` lässt die Frage weg. Fehlt eine Nummer oder gibt es sie nicht, fragt
der Lauf erneut. Gewählte Vorschläge und weggelassene Fragen brauchen keine
Abstimmung; ohne eigenen Text gibt es keinen zweiten Halt.

Abgelegt wird erst nach dem letzten Halt. Die Antworten gehen an Schreiber und
Korrektor, zu eigenem Text als bestätigte Fassung, gelten so im Lauf als
bestätigte Angaben und liegen unter `DATENORDNER/antworten/NNNN.yaml` mit
`kind`, `question`, `answer`, `title` und zu eigenem Text `wording`. Der Startbefehl kopiert `antworten/*.yaml` nach `eingabe/antworten/`;
die nächste Bewerbung schlägt eine passende Antwort als erste vor. Nach einer
Korrektur der Auswahl oder einem Hinweis fragt der Lauf nicht erneut. Ohne
Anschreiben und bei `revise --nur-pruefen` oder `--brief` gibt es keine
Vorabfragen.

**Frage des Schreibers.** Fehlt dem Schreiber eine Tatsache über dich, nimmt
er sie nicht an, sondern fragt: Er antwortet mit dem Ereignis `question`
und einer Liste `questions`. Der Lauf hält im Zustand `question` und
zeigt jede Frage mit Nummer und wörtlichem Text. Du beantwortest die
Fragen, die du beantworten willst, mit Nummer und Text; eine nicht
genannte Frage bleibt unbeantwortet, eine leere Liste ist erlaubt:

```sh
ki-dev -f bewerbung.toml resume 0001 \
  --answer '{"event": "answered", "answers": [{"number": 1, "text": "…"}]}' \
  --runs-dir DATENORDNER/laeufe
```

Jede Antwort gilt als bestätigte Angabe: Das Paket legt sie wie eine
bestätigte Aussage in `DATENORDNER/confirmed/NNNN.yaml` ab, und
Auswahl, Schreiber, Prüfer und Korrektor sehen sie im Abschnitt der
bestätigten Angaben. Danach schreibt der Schreiber erneut und sieht jede
Frage mit ihrer Antwort oder dem Vermerk, dass sie unbeantwortet blieb
und er nichts annehmen soll. Eine Antwort ohne `answers`, mit einer
Nummer unter 1, einer Nicht-Ganzzahl oder einem leeren Text weist
ki-dev ab, und der Lauf bleibt in `question`. Eine Nummer über der Zahl
der Fragen oder eine doppelte Nummer schreibt nichts; der Lauf fragt mit
einer Meldung erneut. Ist die vorhandene `confirmed_file` ungültig, bricht
der Lauf mit Datei und Feldpfad ab, ohne den Wert zu nennen.

Je Lauf gelten höchstens so viele Fragen, wie `MAX_QUESTIONS` in
`bewerbung_ops/questions.py` festlegt, über alle Runden zusammen. Würde eine Frage die Höchstzahl
überschreiten, hält der Lauf nicht: Der Schreiber bekommt einen Befund mit
der Zahl der noch freien Fragen und schreibt ohne die Frage weiter.

**Runden.** Jede Runde kostet Aufrufe der KI. Ihre Zahl im ganzen Lauf
begrenzt `max_agent_calls` unter `[limits]` im Profil, damit auch die
Zahl der Runden; `beispiele/profil.toml` setzt 19, ohne Angabe gilt die
Vorgabe von ki-dev (6). Was eine Runde kostet, steht unter
[Rollen und Kosten](#rollen-und-kosten). Ist die Grenze erreicht, hält
der Lauf. Erhöhe
sie dann in `profile/0001.toml` und setze mit
`--profile DATENORDNER/profile/0001.toml` fort. Für neue Bewerbungen
erhöhst du sie in deinem `profil.toml`.

## Frühere Bewerbung überarbeiten

```sh
python -m bewerbung revise NUMMER --hinweis "Anschreiben kürzer, drei Absätze."
```

`revise` legt wie `start` eine neue Nummer an und startet den Ablauf bei
der früheren Bewerbung `NUMMER`, ohne die Auswahl zu wiederholen. Mit
`--lebenslauf` passt die KI zuerst auch den Lebenslauf neu an die Stelle
an, siehe [Anpassung an die Stelle](#anpassung-an-die-stelle).
`--hinweis` ist nicht leer (bis 2000 Zeichen) und Pflicht, außer mit
`--nur-pruefen` oder `--brief` (siehe
[Nur prüfen](#nur-prüfen-ohne-neuen-entwurf)); `--max-zeichen`
und `--sprache` gelten wie bei `start`. Die Ausgabe ist die von `start`, dazu die Zeile
`Überarbeitet: NUMMER`. Die frühere Bewerbung, ihr Arbeitsordner und ihr
Lauf bleiben unverändert; das gilt auch, wenn sich dieses Paket
(`bewerbung.toml`) seither geändert hat, denn der Befehl liest nur Dateien
und ruft ki-dev für den alten Lauf nicht auf.

- Aus der früheren Bewerbung kommen `stelle.md` und der Titel aus ihrem
  Arbeitsordner sowie Vorschlag, Bogen, Lebenslauf-Auswahl, Plätze und
  E-Mail aus `laeufe/NUMMER/record.json`. Zusammen mit dem Hinweis steht
  das in `eingabe/previous.json` der neuen Bewerbung; der Hinweis kommt
  wie bei `aendern` nach `ausgabe/hinweise.yaml`.
- Die Sprache steht ebenfalls in `eingabe/previous.json`: `--sprache`
  geht vor, sonst gilt `sprache` aus `eingabe/bewerbung.json` der
  früheren Bewerbung, sonst `sprache` aus ihrem Datensatz. Hat keine
  der drei eine Sprache (die Bewerbung entstand vor `--sprache`), bricht
  `revise` ab und nennt `--sprache`.
- Neu gelesen werden Lebenslauf-Daten, Anschreiben-Bögen,
  `confirmed/`, Schema, Sprachen, `korrekturrunden` und Profil, wie bei
  `start` aus Datenordner und `config.toml`. Geänderte Lebenslauf-Daten
  und neue Dateien in `confirmed/` gelten also im neuen Lauf; die
  Ablage prüft die übernommene Auswahl gegen die jetzigen Daten.
- Der Befehl prüft alles, bevor er etwas anlegt, und bricht mit einer
  Meldung ab bei unbekannter Nummer, fehlender oder unvollständiger
  `record.json`, fehlendem `stelle.md`, einer Bewerbung ohne Anschreiben
  und leerem `--hinweis`.
- Kosten: Ohne Befund 4 Aufrufe der KI (Schreiber, Prüfer, Brief-Leser,
  Leser ohne Vorwissen); die Auswahl entfällt, mit `--lebenslauf`
  kommt sie dazu. Befunde und Alarme kosten wie sonst, siehe
  [Rollen und Kosten](#rollen-und-kosten).

### Nur prüfen, ohne neuen Entwurf

```sh
python -m bewerbung revise NUMMER --nur-pruefen
python -m bewerbung revise NUMMER --brief DATEI
```

`--nur-pruefen` schickt die Bewerbung, wie sie ist, durch die Kontrollen
des jetzigen Ablaufs. `--brief` übernimmt dazu den von Hand geänderten
Brief aus `DATEI`. Beide schließen `--hinweis`, `--lebenslauf` und
einander aus; die neue Nummer und die Zeile `Überarbeitet: NUMMER` gibt
es wie oben, die alte Bewerbung bleibt an ihrem Halt.

- Ohne Befund laufen 3 Aufrufe der KI: Prüfer, Brief-Leser und Leser ohne
  Vorwissen. Floskeln vergleicht die Ablage ohne KI. Auswähler und
  Schreiber laufen nur, wenn eine Kontrolle anschlägt.
- Passt die alte Auswahl nicht mehr, wählt der Auswähler neu; er sieht
  dabei seine alte Auswahl und den bisherigen Bogen. Bleibt er beim
  Bogen, geht der vorhandene Brief (mit `--brief` der aus `DATEI`) ohne
  Schreiber in die Kontrollen, außer es ist zugleich ein Befund zum Brief
  offen: Dann schreibt der Schreiber ihn mit diesem Befund neu. Wählt der
  Auswähler einen anderen Bogen, schreibt der Schreiber und nimmt den
  vorhandenen Brief als Vorlage für den Inhalt; offene Befunde zum Brief
  bekommt er auch dann. Wählt der Auswähler keinen Bogen, hält der Lauf
  an, statt den Brief fallen zu lassen. Die Meldung nennt `NUMMER` und
  den Befehl `revise NUMMER --hinweis "…"`, mit `--brief` auch `DATEI`.
  Das gilt bis zu deinem ersten Hinweis an der Freigabe; mit `aendern`
  oder `brief_aendern` schreibt der Schreiber wie sonst.
- `DATEI` ist Markdown in der Form von `ausgabe/anschreiben.md`: am
  einfachsten eine Kopie davon bearbeiten. Ändern lässt sich nur der Text
  der Plätze. Der feste Text des Bogens, Bausteine und Titel müssen so
  stehen, wie sie der Bogen im Datenordner jetzt ergibt. Das Datum der
  Datei gilt nicht, die Ablage setzt das von heute.
- Passt `DATEI` nicht zum Bogen oder bleibt ein Platz leer, bricht
  `revise` ab, bevor es etwas anlegt.

## Urteilsprobe

```bash
python -m bewerbung probe            # alle Fälle
python -m bewerbung probe NAME …     # einzelne Fälle
```

Die Probe prüft, ob die Kontrollen an Briefen anschlagen, die du
bemängelt hast. Jeder Fall ist eine Datei `faelle/NAME.toml` im
Datenordner, nie im Paket, denn er enthält echte Daten:

```toml
nummer = "0007"                 # Nummer der bemängelten Bewerbung
mangel = "Zur KI steht nichts." # deine Worte
treffer = ["KI", "Ich bin ein Teamplayer."]
brief = "0007.md"               # freiwillig, Datei neben dem Fall
```

- `treffer` nennt je Eintrag ein Zitat aus dem Brief oder ein Stichwort
  für Fehlendes. Ein Eintrag genügt.
- Mit `brief` läuft der Fall wie `revise NUMMER --brief`, ohne wie
  `revise NUMMER --nur-pruefen`. Wurde der Lauf nach deinem Urteil
  überarbeitet, enthält er den bemängelten Text nicht mehr; lege ihn
  dann als `brief` ab.
- **getroffen** ist ein Fall nur, wenn ein Befund mit Korrektur oder
  eine Frage an dich einen Eintrag nennt, auch wenn die Korrektur den
  Befund danach erledigt hat. Eine unbelegte Aussage, nach der dich die
  Freigabe fragt, ist eine Frage an dich. Groß- und Kleinschreibung und Leerraum
  sind gleichgültig; ein Eintrag trifft nur als ganzes Wort.
- **gesehen ohne Folge** heißt: Den Eintrag nennt nur ein Text ohne
  Wirkung, etwa ein Eindruck des Lesers ohne Vorwissen oder ein Alarm
  in den Hinweisen der Freigabe.
- **unvollständig geprüft** heißt: Der Lauf hält an einer Rückfrage,
  bevor alle Kontrollen den Brief gesehen haben, und nichts trifft. Die
  Zeile nennt den Haltezustand. Die Probe beantwortet Rückfragen nie
  selbst; der Fall ist nicht bestanden.
- Sonst ist der Fall **verfehlt**.
- Alle Fälle sind geprüft, bevor der erste Lauf startet. Ein
  gescheiterter Lauf steht als Fehler im Bericht, die übrigen laufen
  weiter. Exitcode 0 gibt es nur, wenn alle Fälle getroffen sind.

**Kosten:** Die Probe ruft echte KI auf und läuft darum nur von Hand.
Je Fall entsteht eine neue Bewerbung mit eigener Nummer; ihre Kosten
begrenzt das Profil je Lauf wie bei `revise`. `stand` zeigt sie und die
Kosten.

## Rollen und Kosten

Das Profil nennt sechs Rollen. Jede sieht nur, was sie braucht;
`auswaehler`, `schreiber` und `korrektor` dazu ihre
[Leitlinien](#leitlinien):

- `auswaehler`: Stelle, die Liste der Lebenslauf-Fassungen und der
  Anschreiben-Bögen mit Pfad und Zeichenzahl, der Pfad des Schemas,
  dazu Befunde zur letzten Auswahl und nach einem Hinweis die letzte
  Auswahl. Er liest gezielt: die gewählte Grundlage ganz, andere
  Fassungen und Bögen nach eigenem Urteil, ohne nach Sprache
  vorzufiltern. Er liest nur; die Shell (etwa Python und `jq` für
  Listenpositionen) hat er nur im Container, sonst das Lesewerkzeug.
  Die Grenze von `--max-zeichen` gilt für seine Übergabe, die von
  den Dateien nur die Liste enthält, dazu die Leitlinien.
- `schreiber`: Stelle, gewählten Bogen, Belege und gebaute Fassung,
  nach einem Befund der Ablage oder einem Hinweis (und in einem
  [nur prüfenden](#nur-prüfen-ohne-neuen-entwurf) Lauf) auch den letzten Brief.
  Er schreibt die erste Näherung und ist als teure Rolle gedacht. Zum
  Brief gibt er die E-Mail an, siehe unten. In
  seinen Korrekturrunden sieht er nur Stelle, Belege, gebaute Fassung,
  die Plätze des Briefs, die E-Mail, die Befunde und deine Hinweise und
  antwortet nur
  mit Ersetzungen `{"alt": Satz, "neu": Satz}` und, wenn ein Befund die
  E-Mail betrifft, der ganzen neuen E-Mail in `email_neu`.
- `pruefer`: Stelle, gebaute Fassung, Belege, freie Texte, die E-Mail
  und das Anschreiben, jedes Mal in frischer Sitzung; keine Hinweise.
  Ohne Anschreiben sieht er keine E-Mail. Tatsachen über die Person im
  Begleittext prüft er wie im Anschreiben; übergeht die E-Mail eine
  Kennzahl, eine Adresse oder einen Ausschluss der Stelle, ist das ein
  Befund zum Brief. Eine unbelegte Tatsache meldet er nicht als Befund,
  sondern in `unsupported` mit wörtlichem Zitat; sie steht in der
  Freigabe. Bestätigte Angaben gelten ihm als belegt.
- `korrektor`: dasselbe wie der Schreiber in einer Korrekturrunde. Er
  übernimmt nach `korrekturrunden` Runden des Schreibers und darf ein
  günstiges Modell sein.
- `letter_checker`: Stelle, gebaute Fassung, bestätigte Angaben, die
  Plätze des Briefs und die Fragenliste, jedes Mal in frischer Sitzung.
  Er liest Brief und Lebenslauf (gebaute Fassung) zusammen aus dem
  Blickwinkel Logik und gesunder Menschenverstand, beantwortet jede Frage
  einzeln mit `yes` oder `no` und zitiert bei `yes` die Stelle wörtlich aus
  einem Platz des Briefs oder aus der gebauten Fassung; er ändert und
  schlägt nichts vor. Er sieht nur `id` und Frage, nicht welche Antwort
  ein Alarm ist.
- `blind_reader`: Stelle, das zusammengesetzte Anschreiben wie an der
  Freigabe und die gebaute Fassung, dazu die offenen Fragen aus
  `bewerbung_ops/blind_questions.yaml`, jedes Mal in frischer Sitzung. Er
  liest wie jemand aus der Personalabteilung ohne Vorwissen (Blickwinkel
  HR-Lesart). Er sieht keine
  Belege, bestätigten Angaben, Hinweise, Befunde oder Antworten der
  Fragenliste. Er soll ein starkes Modell sein, möglichst ein anderes als der
  Schreiber.

**Fragenliste zum Brief.** Nach der Prüfung liest der `letter_checker` Brief und gebaute Fassung
des Lebenslaufs mit den Einzelfragen aus
`bewerbung_ops/letter_questions.yaml`. Jeder Leser hat **höchstens vier
Fragen**; eine neue Frage ersetzt eine alte, und das Programm weist beim
Lesen eine längere Liste ab. Es gibt zwei Blickwinkel: die HR-Lesart (der
Leser ohne Vorwissen, unten) und die Logik samt gesundem Menschenverstand
(diese Liste). Die Logik-Fragen gelten Brief und Lebenslauf zusammen:
`key_requirements` (Nachweis zu einer der drei wichtigsten Anforderungen),
`same_facts` (weicht der Brief vom Lebenslauf ab, auch kleiner oder
enger), `career_question` (lässt der Werdegang eine Frage offen, die der
Brief nicht beantwortet) und `plausible` (passt eine Aussage
logisch nicht zusammen oder bleibt sie unklar, etwa bei Zeiten, Zahlen,
Umfang oder Rollen; der Ton gehört zur HR-Lesart). Wiederkehrende Einzelfehler gehören ins Programm
(Floskelliste), nicht in eine neue Frage. Jede Frage hat eine `id`, den
Fragetext, die Antwort `alarm_on`, die einen Alarm auslöst, und den
Auftrag `finding` an den Schreiber. Das Programm wertet die Antworten aus:
Ein `yes` zählt nur mit einem Zitat, das wörtlich in einem Platz des
Briefs oder in der gebauten Fassung des Lebenslaufs steht; ein erfundenes
Zitat zählt als `no` und löst keine Korrektur aus. Ein `yes`, das einen
Alarm aufhebt (`key_requirements`), braucht ein Zitat aus einem Platz des
Briefs. Der Befund nennt die Fundstelle „im Brief“ oder „im Lebenslauf“;
bei einer Fundstelle im Lebenslauf ändert der Schreiber den Brief, nicht
den Lebenslauf. Ohne Anschreiben entfällt die Fragenliste, und der Lauf
geht wie bisher zur Freigabe.

Ein Alarm führt je Auswahl und je Hinweis (`aendern`, `brief_aendern`)
**höchstens einmal** zu einer Korrektur: Der Schreiber, nach
`korrekturrunden` Runden der Korrektor, bekommt den Befund mit Zitat und
ersetzt gezielt Sätze. Der Brief geht danach durch Ablage und Prüfer und
noch einmal zur Fragenliste. Bleibt ein Alarm, korrigiert niemand weiter:
Die Freigabe nennt ihn unter „Offene Funde“ mit Zitat, und du
entscheidest.

### Leser ohne Vorwissen und Einwände

Nach der Fragenliste (und nur mit Anschreiben)
liest der `blind_reader` Stelle, Anschreiben und Lebenslauf und beantwortet
höchstens vier offene Fragen (HR-Lesart; eine neue Frage ersetzt eine
alte, das Programm prüft die Obergrenze beim Lesen): Was weiß er nach dem ersten Absatz über die Person und
ihren Grund (`first_paragraph`), wo stockt er (`stumbles`), würde er
einladen (`invite`) und welche wichtige Anforderung der Stelle fehlt im
Lebenslauf (`resume_gap`). Je Frage antwortet er mit `id`, `text` und
`quotes` (Liste, darf leer sein). Das Programm weist die Antwort mit einer
Meldung ab, wenn eine Frage fehlt, doppelt steht oder eine `id` unbekannt
ist; der Leser antwortet dann genau einmal erneut. Ist auch die zweite
Antwort abgewiesen, geht der Lauf ohne Eindrücke zur Freigabe, die die
Meldung zeigt; nach `brief_aendern` zählt es neu. Ein leeres Zitat und ein
Zitat, das nicht wörtlich (Leerraum vereinheitlicht) in Anschreiben,
Lebenslauf oder Stelle steht, ist nie gefunden. Die Freigabe zeigt ein
solches Zitat als „Zitat nicht gefunden“; es hält den Lauf nicht an.

**Einwände.** Neben `blind_answers` gibt der Leser `objections`: je
Einwand `text`, `quote` (leer, wenn etwas fehlt), `kind` und `decided` (`id`
eines entschiedenen Punkts oder null). `kind` ist `doubt` (lässt beim
Einladen zögern) oder `weight`: ein entbehrlicher Satz, der nur Merkmale
aufzählt, ohne zu sagen, was sie für die Stelle bedeuten, oder nur die
Anzeige nachspricht oder Passung behauptet, ohne etwas über die Person zu
sagen. `weight` verlangt `quote` (bei einem zusammengesetzten Satz genügt
der schwache Teilsatz) und kommt je Antwort höchstens dreimal vor, die
schwächsten zuerst; sonst ist die Antwort abgewiesen. Entschieden ist, was das Paket in
`bewerbung_ops/decided.yaml` nennt (die Platzhalter `{{kontakt.…}}` und
`{{link.…}}`) und was du freiwillig in `anschreiben/entschieden.yaml` des
Datenordners ergänzt:

```yaml
- id: gehalt
  text: Eine Gehaltsangabe steht nicht im Anschreiben.
```

Jeder Punkt hat `id` und `text`, jede `id` kommt nur einmal vor; ein Fehler
hält den Lauf beim Einlesen mit Datei und Feldpfad an. Nennt der Leser eine
unbekannte `id`, ist die Antwort abgewiesen.

Ein offener Einwand (`decided` null) geht mit Zitat als Befund zum Brief in
die Korrekturrunde, höchstens `reader_rounds` mal je Auswahl und je
Hinweis; danach laufen die Kontrollen erneut. Die Korrektur beantwortet
ihn mit einer Tatsache aus Fassung oder bestätigten Angaben, streicht oder
ersetzt einen Satz ohne Gewicht, oder nennt ihn in `kept` mit Grund. Einen
`weight`-Einwand beantwortet sie durch Streichen oder durch einen kürzeren
Satz mit einer belegten Tatsache; besteht die Runde nur aus solchen
Einwänden und wird der Brief durch die Ersetzungen länger, weist das Programm
die Antwort mit Meldung ab. Stehen
alle Einwände in `kept`, gilt die Antwort ohne Ersetzung; für Befunde
anderer Kontrollen gilt `kept` nicht.

Die Freigabe zeigt die Eindrücke im Abschnitt „Eindruck eines Lesers ohne
Vorwissen“ nach den offenen Funden, mit dem Satz, dass sie keine Befunde
sind; die Antwort auf die Frage `stumbles` steht dort nicht, sondern bei den
offenen Funden. Die Eindrücke lösen keine Korrektur aus und zählen keine Runde; was du davon
ändern willst, gibst du mit `brief_aendern` an den Schreiber. Danach (und
nach `aendern`) liest eine frische Sitzung die neue Fassung; die Eindrücke
der früheren sind weg.

### Offene Funde und Restliste

Kein Fund einer prüfenden Rolle geht verloren. Jeder endet als Eintrag in
einer Restliste: an eine Korrektur gegeben oder offen. Ein Arbeitszustand
vor der Freigabe (`open_findings`) bildet die offenen ohne KI und legt sie
als Laufdaten `open_findings` ab; er steht auf jedem Weg zur Freigabe, auch
ohne Anschreiben und nach einer zweimal abgewiesenen Antwort des Lesers. Die
Freigabe zeigt sie unter „Offene Funde“ als „Fund 1“, „Fund 2“ und so weiter,
Text von Rollen eingerückt. Es sind, in dieser Reihenfolge:

1. die übrigen Alarme der Fragenliste mit Zitat,
2. die offenen Einwände des HR-Lesers (`doubt`, dann `weight`),
3. die Einwände, die die Korrektur mit Grund stehen lässt (`kept`),
4. die Antwort auf die Frage `stumbles` mit allen Zitaten,
5. Einwände mit `decided`, mit dem Zusatz „schon entschieden: ID“; sie lösen
   keine Korrektur aus.

Funde früherer Lesungen (übrige Alarme, offene Einwände, die an keine
Korrektur gingen, `stumbles`, Einwände mit `decided`) sammelt der Lauf, bis
eine neue Auswahl oder ein neuer Hinweis die Liste neu beginnt. Steht
mindestens ein Zitat eines solchen Funds noch wörtlich (Leerraum
vereinheitlicht) im Brief, in der gebauten Fassung oder in der Stelle, oder hat
er keines, folgt er hinter den Funden der letzten Runde, in deren Reihenfolge,
mit dem Zusatz „(aus einer früheren Lesung)“. Sonst steht er nur in der
Restliste mit `state: text_changed`. Ein Fund, der in der letzten Runde
dieselben Text und Zitate hat, steht nur einmal.

Sonst wird nichts zusammengefasst, gekürzt oder entdoppelt, und kein Fund steht
zugleich in einem anderen Block der Freigabe. Jeder Fund hat die Felder
`kind` (`finding`), `text`, `refs` (je Eintrag `origin`, die Rolle, und
`value`, das Zitat wörtlich; ohne Zitat leer), `suggestions` (leer) und
`free_text` (`true`).

`ausgabe/restliste.yaml` nennt jeden offenen Fund mit `state: open` und
jeden früheren Fund mit geändertem Zitat mit `state: text_changed`,
jeden Befund von Prüfer (auch die Streichungen bei `freigeben`),
Fragenliste und HR-Leser, der an eine Korrektur ging, mit
`state: sent_to_correction`, je mit `origin`. Es heißt bewusst nicht
„behoben“: Niemand hat das geprüft. Eine neue Auswahl und ein neuer Hinweis
beginnen die Liste neu; Befunde, die an die Auswahl gingen, stehen darum nicht
darin.

**E-Mail.** Der Schreiber gibt in `email` die Felder `kanal`
(`email` oder `ausgeschlossen`), `fundstelle`, `an`, `kennzahl`,
`stellentitel`, `betreff` und `text` an. Der Text ist ein Begleittext
mit drei bis vier Sätzen; Brief und Lebenslauf liegen als Anlage bei.
Der Betreff enthält den Stellentitel wie in der Anzeige und die
Kennzahl, wenn die Stelle eine nennt. Ohne Adresse in der Stelle ist
`an` null, und du ergänzt sie. Schließt die Stelle E-Mail aus, ist
`kanal` `ausgeschlossen`, `fundstelle` der Satz aus der Stelle, und
alle anderen Felder sind null; dann entsteht keine `email.md`. Vor der
Ablage prüft das Programm: Stellentitel, Kennzahl, Adresse und
Fundstelle stehen wörtlich in der Stelle, Folgen von Leerraum zählen
als ein Leerzeichen; der Betreff enthält Stellentitel und Kennzahl;
`an` ist eine Adresse mit genau einem `@`; Betreff und An sind
einzeilig und ohne doppelte geschweifte Klammern; im Text stehen eigene
Kontaktdaten nur als `{{kontakt.FELD}}`. Jeder Verstoß ist ein Befund
der Ablage, und es wird nichts geschrieben.

Mit Befund zum Brief zählt der Lauf eine Korrekturrunde. Solange ihre
Zahl höchstens `korrekturrunden` aus `config.toml` ist, ersetzt der
Schreiber die beanstandeten Sätze, danach der Korrektor; jede neue
Auswahl beginnt wieder bei 0. Das Programm ersetzt nur die Sätze aus
`alt`; alles andere bleibt wortgleich. Jedes `alt` muss genau einmal
wörtlich in genau einem Platz stehen, und kein `neu` enthält doppelte
geschweifte Klammern. Sonst bleiben die Plätze unverändert, und die
Rolle der Runde bekommt den Befund. Ein Ersetzungsfehler zählt keine
Runde; wiederholt sich der Fehler, endet die Schleife erst an
`max_agent_calls`.

Kosten in Aufrufen der KI, alle zählen gegen `max_agent_calls`:

- eine Runde ohne Befund: 5 (Auswahl, Schreiber, Prüfer, Brief-Leser,
  Leser ohne Vorwissen); ohne Anschreiben 2 (Auswahl, Prüfer);
- die Vorabfragen: 1 je Lauf mit Anschreiben (Auswähler), bei ungültiger
  Fundstelle 2;
- jede Korrekturrunde des Prüfers: 2 (Schreiber oder Korrektor, Prüfer);
  die beiden Leser ruft erst die Prüfung ohne Befund;
- ein Alarm der Fragenliste: eine Korrektur, also 3 mehr (Schreiber oder
  Korrektor, Prüfer, zweiter Aufruf des Brief-Lesers); der Leser ohne
  Vorwissen liest erst danach, einmal; danach keine weitere Korrektur, je
  Auswahl und je Hinweis höchstens diese eine;
- offene Einwände des Lesers ohne Vorwissen: je Korrektur 4 mehr
  (Schreiber oder Korrektor, Prüfer, Brief-Leser, Leser), je Auswahl und je
  Hinweis höchstens `reader_rounds` Korrekturen;
- jeder Befund zur Auswahl: 3 (Auswahl, Schreiber, Prüfer);
- jeder Hinweis mit `aendern`: wieder 5, dazu seine Korrekturrunden;
- jeder Hinweis mit `brief_aendern`: 4 (Schreiber, Prüfer, Brief-Leser,
  Leser ohne Vorwissen), dazu seine Korrekturrunden;
- die Neufrage nach einer abgewiesenen Antwort des Lesers ohne Vorwissen: 1,
  je Durchgang höchstens einmal;
- unbelegte Aussagen: 0, erst Streichungen bei `freigeben` kosten die
  Aufrufe der Rolle, an die sie gehen, und die der Kontrollen danach;
- jede Frage des Schreibers: 1 zusätzlicher Aufruf des Schreibers, denn
  der Aufruf mit den Fragen liefert keinen Brief und er schreibt danach
  erneut; mehrere Fragen in einer Antwort kosten zusammen nur 1, die
  Zählung und die Ablage der Antwort 0; ein Befund zur Höchstzahl kostet
  ebenfalls 1;
- jeder Befund der Ablage und jeder Ersetzungsfehler: 1 für die Rolle,
  die nachbessert.

Ein Lauf mit einer Korrekturrunde und einem Hinweis braucht also
5 + 2 + 5 = 12 Aufrufe. `beispiele/profil.toml` setzt 14 und lässt so
Reserve für zwei Fehlschläge, etwa einen Ersetzungsfehler und einen
Befund der Ablage. Der
Schreiber ist teuer und wird selten gerufen; wer mehr Korrekturrunden
zulässt, braucht eine höhere Grenze.

## Schema

Mit `schema = "/absoluter/pfad.json"` in `config.toml` halten deine
Lebenslauf-Fassungen und die Ausgabe ein JSON-Schema ein; ohne das Feld
prüft nichts. Ganz ohne `config.toml` prüft der Beispielordner gegen
`beispiele/schemas/lebenslauf.schema.json`. `python -m bewerbung pfad` zeigt das Schema oder
`kein Schema`.

Der Startbefehl kopiert das Schema und alle Dateien, auf die es über
relative `$ref` verweist, auch mittelbar, nach `eingabe/schema/` im
Arbeitsordner; Namen und Lage zueinander bleiben. `eingabe/schema.txt`
nennt die Datei des Schemas. Ein `$ref` darf nur auf Dateien im Ordner
des Schemas oder darunter zeigen, nicht ins Netz. Es zählen nur `$ref`
an Stellen, die selbst Schema sind; in Datenwerten wie `const`, `enum`,
`examples` oder `default` ist `$ref` ein gewöhnlicher Wert. Fehlt eine
Datei, ist sie kein JSON, nennt sie ein unbekanntes `$schema` oder steht
ein absolutes `$id` (etwa `https://…`) über einem relativen `$ref` auf
eine Datei, bricht der Befehl ab, bevor er etwas anlegt. Ein solches
`$id` ließe den Verweis auf diese Adresse zeigen statt auf die Datei
daneben; entferne es oder mache es relativ.

Der Ablauf wählt den Prüfer nach `$schema` des Schemas (etwa Draft 07
oder 2020-12); fehlt `$schema`, gilt 2020-12. Beim Einlesen legt er das
Schema samt verwiesener Dateien in die Laufdaten; die Ablage prüft nur
dagegen, nicht gegen `eingabe/`, Änderungen dort nach dem Einlesen
wirken also nicht. Liegt ein Schema in `eingabe/`, die Laufdaten haben
aber keines, oder fehlt `eingabe/schema.txt` neben `eingabe/schema/`,
hält der Lauf mit Meldung, statt ohne Prüfung weiterzugehen. Er prüft
jede Fassung beim Einlesen; ein Verstoß hält den Lauf vor dem ersten
Aufruf der KI an, die Meldung nennt Datei, Weg und Regel, etwa
`lebenslauf.yaml verletzt das Schema: bei sprachen.0: Regel required:
'stufe' is a required property`. Die gebaute `ausgabe/lebenslauf.yaml`
prüft er vor der Ablage; ein Verstoß geht als Befund an die Auswahl
wie ein Befund zur Auswahl.

`beispiele/schemas/` enthält `lebenslauf.schema.json`,
`common.schema.json` und `kontaktdaten.schema.json` unverändert aus der
Karriere-Vorlage: Repo lebenslauf-web-vorlage, Ordner
`vorlagen/karriere/build/schemas`, Stand 51e34f0. Mit
`schema = "…/beispiele/schemas/lebenslauf.schema.json"` gilt das Schema
der Karriere-Seite.

## Aufbau von Lebenslauf und Kontaktdatei

Die Beispiele haben den Aufbau der Karriere-Vorlage; die Schemas dazu
liegen in `beispiele/schemas/`. Mit echten Daten in diesem Aufbau geht
der Ablauf ohne Umbau.

**Lebenslauf** (`lebenslauf.schema.json`): Pflicht sind `titel`,
`motivation`, `kenntnisse` (Gruppen mit `tags`, freiwillig
`gruppe_label` und `wert`), `berufserfahrung` (je Eintrag `unternehmen`
mit `stellen`, jede Stelle mit `titel`, `zeitraum`, `ort` und `punkte`
aus `text`; oder eine `station` mit `zeitraum`), `sprachen` (`sprache`,
`stufe`), `ausbildung` (`uni` und `grad` oder `beschreibung`) und
`interessen`. Texte dürfen auch Sprachkarten wie
`{default: …, en: …}` sein. Der Lebenslauf enthält **keine
Kontaktdaten** und keinen Schlüssel `kontakt`. Muster:
`beispiele/fall/lebenslauf.yaml` und `beispiele/mehrere/lebenslauf/`.

**Kontaktdatei** (`kontaktdaten.schema.json`): eine eigene Datei mit den
Feldern `name`, `ort`, `email`, `telefon` und freiwillig `linkedin`,
ohne umgebenden Schlüssel. `ort` darf Text oder eine Sprachkarte sein.
Muster: `beispiele/kontakt.yaml`. Das Anschreiben nennt Kontaktdaten nur
als Platzhalter `{{kontakt.FELD}}` mit einem Feld dieser Datei, etwa
`{{kontakt.ort}}`; der Anschreiben-Bogen gibt sie vor.

## Lebenslauf-Fassung

Deine Lebenslauf-Daten sind entweder eine Datei `lebenslauf.yaml` oder
ein Ordner `lebenslauf/` mit mehreren Fassungen, je grobem Bereich eine
YAML-Datei, etwa `lebenslauf/web.yaml` und `lebenslauf/test.yaml`
(Muster: `beispiele/mehrere`). Beides zugleich ist ein Fehler. Im Ordner
zählen alle Dateien `*.yaml`, nach Namen sortiert, mindestens eine. Ihr
Name ohne Endung besteht nur aus Buchstaben, Ziffern, Binde- und
Unterstrich. Symbolische Links im Ordner sind ein Fehler. Jeden dieser
Fehler meldet der Lauf beim Einlesen mit dem Dateinamen, vor dem ersten
Aufruf der KI.

Den Aufbau jeder Datei bestimmst du. Die KI wählt und ordnet nur die
Elemente der Listen, etwa Stationen oder Stichpunkte. Sie nennt dafür
Verweise aus Dateiname ohne Endung und Weg, etwa
`web:berufserfahrung.1` (gezählt ab 0); bei `lebenslauf.yaml` heißt es
`lebenslauf:berufserfahrung.1`.
Belege im Vorschlag haben dieselbe Form, etwa
`lebenslauf:kenntnisse.0.wert`, und dürfen aus jeder Datei kommen.
Das Programm kopiert die Werte in `ausgabe/lebenslauf.yaml`.
Platzhalter wie `{{kontakt.name}}` in Texten bleiben stehen. Ein Datum ohne
Anführungszeichen wird zu Text.

**Grundlage.** Je Bewerbung wählt die KI eine Datei als Grundlage
(`basis`, Name ohne Endung). Von ihr kommen Aufbau und Reihenfolge der
Schlüssel. Ein gewähltes Element aus einer anderen Datei behält seinen
eigenen Aufbau. Die KI nennt nur Listen, die in der Fassung stehen: in
der Grundlage oder in einem gewählten Element. Eine Liste, die sie nicht
nennt, bleibt, wie sie in
der Datei steht, aus der das umgebende Element stammt.

**Mischregel.** In eine Liste darf ein Element jeder Datei, aber nur aus
einer Liste am gleichen Weg:

- Außerhalb von Listenelementen zählt der Weg ohne Dateinamen:
  `test:berufserfahrung.1` darf in `web:berufserfahrung`.
- In einem Element zählt der Weg ab dem Element, und beide Elemente
  haben dieselben Einzelwerte (Text, Zahl, Ja/Nein, leer; freie Plätze
  zählen nicht). Das gilt auf jeder Ebene. Ein Element ohne Einzelwerte
  gleicht nur sich selbst: Es ist nie doppelt, und seine Listen mischen
  sich mit keinem anderen Element. Steht dieselbe Station mit
  gleicher Firma, Rolle und Zeit in beiden Dateien, mischen sich ihre
  Stichpunkte; die Stichpunkte einer anderen Firma nicht.
- Derselbe Wert steht höchstens einmal in einer Liste, auch aus zwei
  Dateien. Zwei Elemente mit denselben Einzelwerten sind ebenso doppelt;
  die KI nennt dann eines und mischt die Listen darin.

Verstöße, eine unbekannte Grundlage und Belege mit unbekannter Datei
gehen als Befund mit dem Verweis zurück an die KI.

**Längengrenze.** Die KI sieht nur die Liste der Fassungen. Die
Übergabe wächst also mit der Zahl der Dateien, nicht mit ihrem Inhalt.
Reicht die Grenze nicht, setze
`--handoff-max-chars` von ki-dev, beim Befehl `start` über
`--max-zeichen`, entsprechend höher.

Jeder Verweis muss genau eine Stelle meinen. Sonst hält der Lauf beim
Einlesen und nennt den Verweis. Das passiert nur, wenn ein Schlüssel
selbst einen Punkt enthält: In `{a: {b: [x]}, a.b: [y]}` meint
`lebenslauf:a.b` zwei Listen. Benenne dann den Schlüssel mit Punkt um.

Ein **freier Platz** ist ein Wert, der ganz in spitzen Klammern steht.
Nur dort schreibt die KI eigenen Text:

```yaml
motivation: "<Motivation: zwei Sätze>"
```

Jeder freie Platz der Fassung muss gefüllt werden. Der Text darf keine
doppelten geschweiften Klammern enthalten. Der Prüfer liest ihn gegen
Lebenslauf-Daten und Stelle.

### Anpassung an die Stelle

Die KI passt die gewählte Fassung an die Stelle an. Sie darf nur vier
Dinge ändern: den `titel` und die `motivation` der Fassung sowie Einträge
unter `tags` und `punkte`, dort auch neue ergänzen. Arbeitgeber,
Stellentitel, Zeiträume, Orte und Abschlüsse bleiben, wie sie in deinen
Daten stehen.

Jede Änderung braucht einen Beleg: einen Wert aus deinen
Lebenslauf-Dateien oder eine Angabe, die du bestätigt hast. Das Programm
prüft, dass es den Beleg mit genau diesem Wert gibt; ob er die Änderung
auch trägt, liest der Prüfer. Ohne gültigen Beleg geht die Auswahl zurück
an die KI. An der Freigabe siehst du jede Änderung als vorher und nachher
mit ihrem Beleg. Deine Dateien ändert der Ablauf nie.

## Anschreiben-Bögen

Das Anschreiben entsteht aus einem **Bogen**: festem Text, den du
geschrieben und freigegeben hast, mit freien Plätzen für den Teil, der
von der Bewerbung abhängt. Lege je grobem Bereich einen Bogen in den
Ordner `anschreiben/`, etwa `anschreiben/web.md` und
`anschreiben/test.md`, oder eine Datei `anschreiben.md` als einzigen
Bogen (Muster: `beispiele/fall/anschreiben.md`). Beides zugleich ist ein
Fehler. Der Name eines Bogens ist sein Dateiname ohne Endung, im Ordner
aus Buchstaben, Ziffern, Binde- und Unterstrich; `anschreiben.md` heißt
`anschreiben`. Im Ordner zählen alle Dateien `*.md`, mindestens eine;
andere Unterordner übergeht das Programm.

**Sprachordner.** Schreibst du in mehreren Sprachen, lege die Bögen in
Sprachordner unter `anschreiben/`, benannt mit zwei Kleinbuchstaben wie
`de/` und `en/` (Muster: `beispiele/mehrere/anschreiben/`). Hat
`anschreiben/` einen Sprachordner, gilt:

- `anschreiben/<sprache>/*.md` sind die Bögen; ein Bogen heißt
  `<sprache>/<name>`, etwa `de/web`. Jeder Sprachordner hat mindestens
  einen Bogen.
- `anschreiben/<sprache>/bausteine/*.md` sind die Bausteine dieser
  Sprache, siehe [Bausteine](#bausteine).
- Die Sprache der Bewerbung braucht eine Datumsform, mitgeliefert (`de`,
  `en`) oder als `[sprachen.XX]` in `config.toml`, siehe
  [Felder der Bewerbung](#felder-der-bewerbung); sonst hält der Lauf
  bei der Ablage der Auswahl.
- Eine Datei `*.md` direkt in `anschreiben/` ist ein Fehler; der
  Startbefehl bricht dann ab, bevor er etwas anlegt. Ein anderer
  Unterordner neben den Sprachordnern hält den Lauf beim Einlesen.
- `anschreiben/<sprache>/floskeln.txt` ist die freiwillige
  [Floskelliste](#floskelliste) dieser Sprache. Sonst hält in
  `anschreiben/<sprache>/` und in `bausteine/` jeder andere Unterordner
  und jede Datei ohne `.md` den Lauf beim Einlesen, etwa
  `bausteine/kopf.txt`.

Jede Bewerbung hat eine Sprache: die aus `--sprache`, sonst wählt die KI
die, in der die Stelle die Bewerbung erwartet. Lebenslauf, Brief und
E-Mail entstehen nur in dieser Sprache. Wählt die KI einen Bogen einer
anderen Sprache, geht die Auswahl an sie zurück. Der Lauf hält nur, wenn
es zur Sprache der Bewerbung keinen Bogen gibt.

Ein freier Platz heißt `{{frei.NAME}}`, `NAME` aus Kleinbuchstaben,
Ziffern und Unterstrich:

```markdown
# Bewerbung: {{frei.stelle}}

Guten Tag,

{{frei.bezug}}
```

Kontakt-Platzhalter wie `{{kontakt.name}}` bleiben im fertigen
Anschreiben stehen; sie ersetzt erst das Kontakt-Skript. Ein Platz mit
ungültigem Namen, etwa `{{frei.Bezug}}`, hält den Lauf beim Einlesen
mit dem Dateinamen. Ein Bogen in einem Sprachordner bindet Bausteine
mit `{{baustein.NAME}}` ein.

Die KI sieht die Liste der Bögen und liest gezielt. Sie wählt einen und füllt nur seine Plätze:
`"anschreiben": {"bogen": "web", "plaetze": {"stelle": "…",
"bezug": "…"}}`. Das Programm setzt den Bogen mit diesen Texten zu
`ausgabe/anschreiben.md` zusammen; der feste Text bleibt unverändert.
Vorher prüft es: Der Bogen ist da, jeder Platz des Bogens ist gefüllt
und nicht leer, kein Platz ist fremd, und kein Text enthält doppelte
geschweifte Klammern. Jeder Verstoß geht als Befund an die KI, und es
entsteht keine Datei. Mit `"bogen": null` wählt die KI **kein
Anschreiben**: Dann entsteht keine `anschreiben.md`, eine frühere
entfällt, und die Freigabe sagt „kein Anschreiben“. Daten schreibt die
KI im Anschreiben als Monat und Jahr, etwa „April 2021“. Der Prüfer
liest das Anschreiben, wie es aus Bogen und Plätzen entsteht, ohne die
[Bausteine](#bausteine).

## Bausteine

Text, der in vielen Bögen einer Sprache gleich ist, etwa Kopf und Gruß,
pflegst du einmal als **Baustein** in
`anschreiben/<sprache>/bausteine/NAME.md`, `NAME` aus Kleinbuchstaben,
Ziffern und Unterstrich. Ein Bogen derselben Sprache bindet ihn mit
`{{baustein.NAME}}` ein, etwa `{{baustein.kopf}}`. Ungenannte Bausteine
sind erlaubt; ein Bogen nimmt nur, was er nennt. Nur in Bögen in einem
Sprachordner gibt es Bausteine; in `anschreiben.md` und im Ordner
`anschreiben/` ohne Sprachordner hält `{{baustein.NAME}}` den Lauf beim
Einlesen.

In einem Baustein gelten nur Kontakt-Platzhalter wie `{{kontakt.name}}`
und Link-Platzhalter `{{link.NAME}}`, die im fertigen Anschreiben
stehen bleiben, und die [Felder der Bewerbung](#felder-der-bewerbung)
`{{bewerbung.titel}}` und `{{bewerbung.datum}}`. Beim Einlesen hält der Lauf vor dem ersten Aufruf
der KI und nennt Datei oder Ordner, wenn ein Baustein leer ist, einen
anderen Platzhalter wie `{{frei.x}}`, `{{baustein.x}}` oder `{{foo}}`
enthält, doppelte geschweifte Klammern ohne Gegenstück hat oder einen
ungültigen Namen trägt; ebenso, wenn ein Bogen einen Baustein nennt,
den es in seiner Sprache nicht gibt, oder `{{baustein.Kopf}}` schreibt.

Die KI sieht die Bausteine nie: Weder Auswahl noch Schreiber noch Prüfer bekommen
ihren Text in der Übergabe, die Bögen stehen dort mit
`{{baustein.NAME}}`. Erst die Ablage setzt sie ein, nach den Plätzen,
aus den Laufdaten und aus der Sprache des gewählten Bogens, ohne
Zeilenenden am Rand des Bausteins. Änderungen an Bausteinen nach dem
Einlesen wirken also nicht.

### Vermerk

Ein Vermerk am Ende des Anschreibens, etwa wie es entstand, ist der
Baustein `vermerk`. Ob er im Anschreiben steht, entscheidet der Bogen:
Nur ein Bogen mit `{{baustein.vermerk}}` bekommt ihn. So passt er zu
technischen Stellen, ohne in jedem Anschreiben zu stehen. Muster:
`beispiele/mehrere/anschreiben/de/bausteine/vermerk.md`:

```markdown
Dieses Anschreiben entstand mit einem eigenen Ablauf ({{link.ablauf}})
und einem KI-Gerüst ({{link.geruest}}); mehr unter
https://example.org/bewerbung-vermerk.
```

Ein Link, der noch nicht feststeht, steht als Platzhalter
`{{link.NAME}}` da. Die Platzhalter ersetzt später
`kontakt/einsetzen.py` mit `--link`, siehe
[Kontaktdaten einsetzen](#kontaktdaten-einsetzen). Ohne Anschreiben
(Bogen `null`) gibt es auch keinen Vermerk.

Der Vermerk ist keine Aussage über dich: Wie jeder Baustein steht er in
keiner Übergabe, der Prüfer sieht den Vermerk also nicht und meldet ihn
nicht als unbelegt.

## Floskelliste

Eine leere Floskel wie „Deshalb bewerbe ich mich bei Ihnen“ findet der
Brief-Leser (KI) nicht sicher. Darum pflegst du je Sprache eine Liste;
das Programm sucht sie ohne KI in den Plätzen. Das Paket bringt keine
Liste mit: Welche Wendungen dich stören, entscheidest du.

- **Ort:** `anschreiben/<sprache>/floskeln.txt`, freiwillig, UTF-8, eine
  Floskel je Zeile. Leere Zeilen und Zeilen mit `#` am Anfang zählen
  nicht; Leerraum am Rand fällt weg. An jedem anderen Ort unter `anschreiben/` hält die Datei den Lauf
  beim Einlesen, mit ihrem Namen in der Meldung; der Startbefehl kopiert
  sie mit `anschreiben/` in den Arbeitsordner.
- **Vergleich:** Groß- und Kleinschreibung und Leerraum (auch Zeilen
  umbrüche) zählen nicht; die Floskel darf Teil eines längeren Satzes
  sein, steht aber an Wortgrenzen: „bewerbe“ trifft nicht „bewerben“.
  Geprüft wird die Liste der Sprache des gewählten Bogens und nur der Text
  der gefüllten Plätze, nicht fester Bogentext und nicht die Bausteine,
  denn die kann der Schreiber nicht ändern. Ein Bogen ohne Sprachordner
  hat keine Floskelprüfung.
- **Weg:** Erst prüft die Ablage des Briefs Plätze und E-Mail wie
  bisher; deren Befunde gehen an den Schreiber, der den Brief neu
  schreibt. Nur ohne solche Befunde prüft sie die Floskeln. Ein Treffer
  ist der Befund „Anschreiben: Platz NAME enthält die Floskel „…“. Ersetze
  den Satz durch eine konkrete Aussage oder streiche ihn.“ und geht wie
  ein Befund des Prüfers in die Korrekturrunde: mit dem Rundenzähler an
  den Schreiber, nach `korrekturrunden` Runden an den Korrektor, auch
  nach einer Korrekturrunde. Beide ersetzen nur diesen Satz; der Brief
  wird nicht neu geschrieben.
- **Grenze:** Dieselbe wie bei den Befunden des Prüfers: der Zähler der
  Korrekturrunden und `max_agent_calls`. Steht die Floskel nach einer
  Ersetzung noch im Platz, zählt die nächste Runde. Es gibt keinen
  eigenen Zähler. Eine Floskelrunde kostet 1 Aufruf (Schreiber oder
  Korrektor); die Ablage prüft ohne KI, und erst ein Brief ohne Treffer
  geht zum Prüfer. Eine Floskel, die jede Ersetzung wieder einbaut,
  endet darum erst an `max_agent_calls`.

## Leitlinien

Auswähler, Schreiber und Korrektor bekommen in jeder Übergabe die
Leitlinien ihrer Rolle: eine kurze Liste mit Urteilen, wie Lebenslauf und
Brief sein sollen. Das Paket bringt sie in
`templates/bewerbung/leitlinien-schreiber.txt` (auch für den Korrektor)
und `leitlinien-auswaehler.txt` mit. Eigene Urteile schreibst du in den
Datenordner; sie stehen dahinter und gelten ab dem nächsten Lauf.

- **Ort:** `anschreiben/<sprache>/leitlinien-schreiber.md` und
  `anschreiben/<sprache>/leitlinien-auswaehler.md`, freiwillig, UTF-8.
  Sie sind keine Bögen. An jedem anderen Ort unter `anschreiben/` hält
  die Datei den Lauf beim Einlesen; ohne Sprachordner gelten nur die
  Leitlinien des Pakets.
- **Sprache:** Schreiber und Korrektor bekommen die Datei der Sprache
  der Bewerbung. Der Auswähler bekommt mit `--sprache` nur die dieser
  Sprache, ohne `--sprache` die aller Sprachordner, je mit Sprachkopf.
- **Beispiel:** `beispiele/mehrere/anschreiben/de/`.

## Felder der Bewerbung

In Bögen und Bausteinen eines Sprachordners setzt das Programm zwei
Felder ein:

- `{{bewerbung.titel}}`: der Titel der Bewerbung aus `--titel`, ohne
  `--titel` `Bewerbung NNNN`.
- `{{bewerbung.datum}}`: das Datum der Ablage (heute) in der Form der
  Sprache des gewählten Bogens.

Das Paket liefert die Datumsformen für `de` und `en` in
`bewerbung/sprachen.toml` mit; das ist die einzige Quelle dafür. Eine
weitere Sprache oder eine andere Form legst du in `config.toml` fest,
je Sprache eine Tabelle `[sprachen.XX]`, `XX` wie der Sprachordner aus
zwei Kleinbuchstaben. Ein solcher Eintrag ersetzt den mitgelieferten
Eintrag derselben Sprache ganz, ohne Mischen auf Feldebene. Die
mitgelieferte Form für `de`:

```toml
[sprachen.de]
monate = [
  "Januar", "Februar", "März", "April", "Mai", "Juni",
  "Juli", "August", "September", "Oktober", "November", "Dezember",
]
datum = "{tag}. {monat} {jahr}"
```

- `monate`: genau zwölf Texte, Januar zuerst; keiner ist leer oder
  nur Leerraum, keiner enthält `{` oder `}`.
- `datum`: das Muster mit den Feldern `{tag}` (ohne führende Null),
  `{monat}` (der Name aus `monate`) und `{jahr}`; mit diesem Eintrag
  wird es etwa „6. Dezember 2026“.

Ein anderer Schlüssel, ein falscher Typ, ein leeres oder nur aus
Leerraum bestehendes `datum`, eine geschweifte Klammer in `monate` oder
eine andere geschweifte Klammer in `datum`, etwa `{tag:02}` oder
`{woche}`, bricht den Startbefehl ab, bevor er etwas anlegt; die
Meldung nennt Sprache und Feld, etwa `sprachen.de.monate`.

`--sprache XX` verlangt nur die Datumsform dieser Sprache; fehlt sie,
hält der Start mit der Meldung `--sprache XX: keine Datumsform; trage
[sprachen.XX] in config.toml ein`, bevor er etwas anlegt. Mit
`--sprache` schreibt der Startbefehl `sprache` in
`eingabe/bewerbung.json`; ohne fehlt das Feld.

Der Startbefehl schreibt die Sprachen nach `eingabe/sprachen.json`, den
Titel nach `eingabe/bewerbung.json` und die Korrekturrunden samt
`reader_rounds` nach `eingabe/ablauf.json` im Arbeitsordner. Das Einlesen liest sie in die
Laufdaten und prüft jede Datei gegen ein JSON Schema; die Meldung nennt
Datei und Feldpfad, etwa `eingabe/ablauf.json: korrekturrunden: ganze
Zahl ab 0 erwartet`, nie den Wert. Ein unbekanntes Feld ist ein Fehler.
`eingabe/ablauf.json` fehlt nie: Der Startbefehl schreibt sie immer, und
es gibt keine älteren Arbeitsordner ohne sie, die weiterlaufen sollen.
Fehlt sie doch, hält der Lauf mit einer Meldung; einen Ersatz mit
`korrekturrunden = 1` gibt es nicht. Das Einlesen liest `sprachen` und
`bewerbung` in die Laufdaten; nur die Ablage setzt die Felder ein,
nach Plätzen und Bausteinen, in einem Durchgang. Danach steht kein
`{{bewerbung.titel}}` oder `{{bewerbung.datum}}` mehr in
`ausgabe/anschreiben.md`. Auswahl, Schreiber und Prüfer sehen die Felder
unaufgelöst; der Prüfer meldet sie nicht als unbelegt.

Beim Einlesen hält der Lauf vor dem ersten Aufruf der KI und nennt die
Datei, wenn

- die Sprache der Bewerbung keinen Eintrag in `eingabe/sprachen.json` hat,
- `eingabe/bewerbung.json` kein JSON ist oder `titel` fehlt, kein Text
  ist, leer ist oder nur aus Leerraum besteht oder `{{` oder `}}`
  enthält,
- ein Bogen oder ein genannter Baustein `{{bewerbung.titel}}` nennt,
  `eingabe/bewerbung.json` aber fehlt,
- ein Bogen oder Baustein ein anderes Feld nennt, etwa
  `{{bewerbung.firma}}`,
- `anschreiben.md` oder ein Bogen im Ordner `anschreiben/` ohne
  Sprachordner ein Feld `{{bewerbung.…}}` nennt.

## Lebenslauf als Markdown

Zum Lesen in einer Markdown-Vorschau schreibt ein schlanker Befehl
eine Lebenslauf-YAML als Markdown nach stdout, ohne KI und ohne
Karriere-Vorlage. Er braucht nur Python ab 3.11 mit PyYAML; im Ordner
dieses Repos:

```sh
python -m bewerbung markdown DATEI --sprache de
```

`DATEI` ist eine Lebenslauf-YAML, etwa `ausgabe/lebenslauf.yaml` im
Arbeitsordner einer Bewerbung. Der Befehl kennt kein Schema: Schlüssel
der obersten Ebene werden Überschriften, tiefere Zuordnungen
Unterüberschriften oder Zeilen „Schlüssel: Wert“, Listen Punkte;
Ja/Nein-Felder fallen weg. Eine Zuordnung nur aus `default` und
Sprachkürzeln wie `de`, `en` oder `de-at` mit Text als Werten gilt als
mehrsprachiger Wert (Sprachkarte, Modul `bewerbung_ops/lang_map.py`): Es gilt der Wert
der Sprache aus `--sprache`, sonst der Wert unter `default`, sonst der
einzige Wert. `default` ist sprachneutraler Text und gilt für jede
Sprache. Ohne `--sprache` gilt `default`. Eine fehlende oder
ungültige Datei meldet der Befehl mit Exitcode 1.

Die Freigabe-Meldung nennt den Befehl für die Bewerbung mit vollem
Pfad: `(cd REPO && python -m bewerbung markdown …/ausgabe/lebenslauf.yaml)`.
Er wechselt in den Ordner dieses Repos und läuft so von überall, ohne
Installation.

## Kontaktdaten einsetzen

Deine Kontaktdaten gehören einem eigenen Benutzer, dem
Geheimnis-Benutzer. Die Agenten dürfen sein Heimverzeichnis nicht lesen.
Er braucht Python ab 3.11, PyYAML und Leserechte auf den Ausgabeordner.
Führe alle Befehle hier als dieser Benutzer aus.

**1. Kopie anlegen und lesen.** Agenten dürfen in diesem Repo schreiben.
Führe deshalb eine eigene Kopie aus, die du vorher gelesen hast:

```sh
mkdir -p -m 700 ~/bewerbung-skript
cp kontakt/einsetzen.py ~/bewerbung-skript/
less ~/bewerbung-skript/einsetzen.py
```

Nach einer neuen Fassung wiederholst du diesen Schritt.

**2. Kontaktdatei anlegen.** Sie liegt unter
`$XDG_CONFIG_HOME/ki-dev-bewerbung/kontakt.yaml`, sonst (Variable nicht
gesetzt oder leer) unter `~/.config/ki-dev-bewerbung/kontakt.yaml`. Ist
die Variable relativ gesetzt, bricht das Skript ab; das gilt ebenso für
`$XDG_DATA_HOME`:

```sh
mkdir -p -m 700 ~/.config/ki-dev-bewerbung
touch ~/.config/ki-dev-bewerbung/kontakt.yaml
chmod 600 ~/.config/ki-dev-bewerbung/kontakt.yaml
```

Trage deine Werte im Aufbau von `beispiele/kontakt.yaml` ein, siehe
[Aufbau](#aufbau-von-lebenslauf-und-kontaktdatei). Jeder Wert muss Text
sein, nur `ort` darf auch eine Sprachkarte sein; setze Zahlen in
Anführungszeichen. Von einer Sprachkarte setzt das Skript `default` ein,
sonst ihren einzigen Wert; mehrere Werte ohne `default` geben keinen
Wert. Dürfen Gruppe oder
andere die Datei lesen oder ist sie ein symbolischer Link, bricht das
Skript ab.

**3. Einsetzen.** Gib den Ausgabeordner der Bewerbung an. Er liegt im
Arbeitsordner, den `python -m bewerbung pfad` je Bewerbung zeigt,
hier für Bewerbung 0001:

```sh
python3 ~/bewerbung-skript/einsetzen.py DATENORDNER/bewerbungen/0001/ausgabe
```

Das Skript ersetzt die Platzhalter in `anschreiben.md`,
`lebenslauf.yaml` und `email.md`, soweit sie im Ausgabeordner liegen,
und legt die Kontaktwerte zusätzlich als
`kontaktdaten.yaml` daneben; die Karriere-Vorlage liest Kontakt aus
dieser eigenen Datei. Die fertigen Dateien liegen unter
`$XDG_DATA_HOME/ki-dev-bewerbung/0001/`, sonst unter
`~/.local/share/ki-dev-bewerbung/0001/`; `0001` ist der Name des Ordners
über `ausgabe`. Fehlt ein Wert, nennt das Skript den Platzhalter und
schreibt nichts. Ebenso bricht es bei einem kaputten Platzhalter wie
`{{kontakt.name}` ab und nennt die Datei.

- `--ziel ORDNER` schreibt nach `ORDNER/0001/` statt in den
  Standardordner. Nur der Ordner `0001` bekommt die Rechte 700;
  bestehende Ordner darüber bleiben, wie sie sind. Das Ziel darf nicht
  im Bewerbungsordner liegen.
- `--ueberschreiben` ersetzt bestehende Dateien im Ziel.
- `--link NAME=URL`, wiederholbar, ersetzt den Platzhalter
  `{{link.NAME}}` aus dem [Vermerk](#vermerk) in allen Dateien durch
  die URL.
- `--schema PFAD`, freiwillig, prüft die Kontaktdatei gegen ein
  JSON-Schema, etwa `beispiele/schemas/kontaktdaten.schema.json`. Das
  braucht `jsonschema` (`python3 -m pip install jsonschema`); fehlt es,
  bricht das Skript mit diesem Hinweis ab. Ein Verstoß nennt Weg und
  Regel, keinen Wert, und das Skript schreibt nichts. Ohne die Option
  genügt PyYAML.

Link-Platzhalter `{{link.NAME}}` brauchen keinen Wert: Ohne `--link`
bleiben sie stehen, und das Skript nennt sie nach dem Schreiben. Steht
der Link später fest, etwa nach dem Hochladen, rufst du das Skript
erneut auf denselben Ausgabeordner auf, ohne KI und ohne neuen Lauf:

```sh
python3 ~/bewerbung-skript/einsetzen.py DATENORDNER/bewerbungen/0001/ausgabe \
  --link ablauf=https://example.org/ablauf --ueberschreiben
```

Bei einem Namen außerhalb von Kleinbuchstaben, Ziffern und Unterstrich,
einer leeren URL, einer URL mit Zeilenende oder doppelten geschweiften
Klammern, einem doppelt genannten Namen oder einem Namen ohne
Platzhalter in der Ausgabe bricht das Skript ab und schreibt nichts.

Ist der Ordner `0001` im Ziel ein symbolischer Link, bricht das Skript
ab und schreibt nichts. Ein leerer Kontaktwert, auch nur aus Leerzeichen,
zählt wie ein fehlender.

**Demo-Lauf.** Ohne Kontaktdatei setzt das Skript eingebaute Demo-Daten
ein und sagt es. Das geht mit jedem Benutzer, auch ohne Ablauf, hier mit
dem Beispiel-Lebenslauf des Repos. Den Bogen `beispiele/fall/anschreiben.md`
nimmt der Demo-Lauf nicht: Seine freien Plätze füllt erst der Ablauf.

```sh
demo=$(mktemp -d)/fall && mkdir "$demo"
cp beispiele/fall/lebenslauf.yaml "$demo"
XDG_CONFIG_HOME=$(mktemp -d) python3 kontakt/einsetzen.py \
  "$demo" --ziel "$(mktemp -d)"
```

## Abgrenzung

- Inhalte der eigenen Bewerbung liegen in einem eigenen Repo
  (Karriere-Seite, echte Bewerbungen), nicht hier.
- Den Renderer für die Karriere-Seite liefert ein Vorlage-Repo; dieses
  Paket bringt nur den schlanken Markdown-Befehl mit.
