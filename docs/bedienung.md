# Bedienung

Diese Datei enthält die ausführliche Übersicht samt Stand, den Grundgedanken, den Start, mehrere Bewerbungen am Tag, das Überarbeiten und Prüfen früherer Bewerbungen, den Rat zur Passung einer Stelle, das Untersuchen und Bestätigen von Angaben, das Übernehmen und Beurteilen von Aussagen, das Lesen eigener Projekte, das Prüfen, Suchen und Zeigen von Objekten, den Markdown-Befehl, die Hilfsbefehle ohne Konto und die Abgrenzung.
Zurück zum [README](../README.md).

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
sie mit ihrer Quelle, und du sagst zu jeder ausdrücklich, ob sie stimmt. Ohne Befund hält der Lauf zur Freigabe.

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

Der Befehl braucht Python ab 3.12 mit PyYAML, Plumbum und jsonschema
(`python -m pip install plumbum jsonschema pyyaml`; `pyproject.toml`
deklariert alle drei) sowie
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
[Felder der Bewerbung](daten.md#felder-der-bewerbung).
`--sprache XX` legt die Sprache der Bewerbung fest, zwei Kleinbuchstaben
wie ein Sprachordner (`de`, `en`); ohne die Angabe hat die Bewerbung
keine Sprache. Das Paket liefert die Datumsformen für `de` und `en`
mit, siehe [Felder der Bewerbung](daten.md#felder-der-bewerbung). Möglich sind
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
  JSON-Schema für die Lebenslauf-Daten, siehe [Schema](daten.md#schema).
  Tabellen `[sprachen.XX]` legen die Sprachen der Sprachordner und ihr
  Datum fest, siehe [Felder der Bewerbung](daten.md#felder-der-bewerbung); für
  `de` und `en` liefert das Paket sie in `bewerbung/sprachen.toml` mit.
  `max_zeichen = 220000` ist die Vorgabe für `--max-zeichen`, ohne
  Angabe 60000; viele Lebenslauf-Fassungen brauchen mehr.
  `korrekturrunden = 1` legt fest, wie viele Korrekturrunden der
  Schreiber übernimmt, bevor bei Befunden des Prüfers der Korrektor folgt
  (Einwände und Alarme der Leser behebt immer der Schreiber); eine ganze Zahl ab 0,
  ohne Angabe 1, siehe [Rollen und Kosten](rollen.md#rollen-und-kosten). Ein
  anderer Wert bricht den Befehl ab, bevor er etwas anlegt.
  `reader_rounds = 1` legt fest, wie oft der HR-Leser mit offenen
  Einwänden eine Korrekturrunde auslösen darf, je Auswahl und ebenso je
  Hinweis mit `brief_aendern`; Regel wie bei
  `korrekturrunden`, ohne Angabe 1, siehe
  [Leser ohne Vorwissen](rollen.md#leser-ohne-vorwissen-und-einwände).
  Der Befehl prüft `config.toml` mit einem JSON Schema (jsonschema); die
  Felder sind `daten`, `schema`, `quellen`, `sprachen`, `korrekturrunden`,
  `reader_rounds` und `max_zeichen`. Ein
  unbekanntes Feld, ein falscher Typ, ein leerer Text oder ein relativer
  Pfad bricht ihn ab, und die Meldung nennt `config.toml` und den
  Feldpfad, etwa `config.toml: korrekturrunden: ganze Zahl ab 0
  erwartet`, nie den Wert. Fehlt `config.toml` ganz, gilt die
  Beispielkonfiguration `beispiele/config.toml`; das ist der einzige
  Ersatz, ein ungültiger Inhalt wird nie durch sie ersetzt.
  Die Tabelle `[quellen]` nennt Ordner für `untersuchen` und `projekte`,
  siehe [Angaben untersuchen](#angaben-untersuchen) und
  [Eigene Projekte lesen](#eigene-projekte-lesen); `start` und `revise`
  geben sie nicht an Bewerbungsläufe weiter und laufen auch, wenn ein
  Ordner fehlt.
  Inhalt wie Kopf, Gruß oder Vermerk des Anschreibens steht nicht hier,
  sondern in Bausteinen, siehe [Bausteine](daten.md#bausteine).
- `profil.toml`, Pflicht: ein ki-dev-Profil nur mit Rollen,
  `[container]` und `[limits]`. Nimm `beispiele/profil.toml` als Muster.

Mit `[container]` ohne `references` bindet ki-dev nur den Arbeitsordner
und das Git-Repo dazu ein, nicht deine anderen Bewerbungen.

Im Datenordner liegen von dir entweder `lebenslauf.yaml` oder ein Ordner
`lebenslauf/` mit YAML-Dateien und entweder `anschreiben.md` oder ein
Ordner `anschreiben/` mit Markdown-Bögen, siehe
[Anschreiben-Bögen](daten.md#anschreiben-bögen). Der Befehl kopiert sie in den
Arbeitsordner und legt an:

- `bewerbungen/0001/`: Arbeitsordner mit `ausgabe/`
- `basis/0001/`: das Git-Repo dazu
- `profile/0001.toml`: Profil dieser Bewerbung
- `laeufe/`: Daten der Läufe
- `antworten/0001.yaml`: erst, wenn du eine Vorabfrage beantwortest,
- `confirmed/0001.yaml`: erst, wenn du etwas bestätigst,
  siehe **Unbelegte Aussagen** unten
- `bewerbung.sqlite`: die Datenbank mit der
  [Ablage der Aussagen](daten.md#ablage-der-aussagen), sobald es eine Aussage
  gibt; was dort bestätigt ist, gilt in neuen Läufen als belegt

Stehen in der Datenbank Projekte, schreibt der Befehl sie nach
`eingabe/projekte/`, siehe [Eigene Projekte lesen](#eigene-projekte-lesen).

Ist eine Eingabe, `config.toml`, `profil.toml` oder der Datenordner ein
symbolischer Link, bricht der Befehl ab; trage dann den echten Pfad ein.
Das Profil prüft ki-dev beim Start des Ablaufs. Lehnt es das Profil ab,
nennt ki-dev den Grund, und der Befehl löscht die neue Bewerbung wieder.

Am Halt liegen `ausgabe/vorschlag.yaml`, `ausgabe/anschreiben.md`,
`ausgabe/lebenslauf.yaml` und `ausgabe/email.md` im Arbeitsordner; hat
die KI keinen Bogen gewählt, fehlt `anschreiben.md`, und die Freigabe
sagt „kein Anschreiben“. `email.md` ist der Vorschlag für eine
Bewerbung per E-Mail mit den Zeilen `An:` und `Betreff:` und dem
Begleittext, siehe [Rollen und Kosten](rollen.md#rollen-und-kosten). Sie fehlt,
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
hält wieder zur Freigabe; Alarme der Fragenliste und Einwände des
HR-Lesers behebt der Schreiber vorher in je einer Korrekturrunde
(Einwände: `reader_rounds`), und die Freigabe zeigt wie immer jede Ersetzung
mit altem und neuem Wortlaut. Ein ganzer Satz, den du im Hinweis wörtlich
vorgibst und der im Brief steht, ist geschützt wie ein bestätigter, siehe
[Bestätigter Text und Hinweise](rollen.md#bestätigter-text-und-hinweise). Der Zähler der Korrekturrunden beginnt wieder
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
sonst, und die Freigabe zeigt zuerst jede offene Aussage mit
Nummer, wörtlichem Zitat und Quelle: dem Ort, an dem das Zitat steht
(Belege, Anschreiben, E-Mail, Lebenslauf), bei Belegen mit Fundstelle und
belegtem Wert, etwa `Quelle: Belege, Fundstelle lebenslauf:titel, belegter
Wert „Softwareentwicklung“; Anschreiben.` Findet das Programm das Zitat
nirgends, steht dort `Quelle: Zitat nicht gefunden.` Meldet der Prüfer
zugleich Befunde, gehen diese sofort in die Korrektur; der nächste Prüfer
meldet noch Unbelegtes neu. Offen sind die Aussagen der letzten Prüfung und
jede, die du an einer früheren Freigabe mit `aendern` oder `brief_aendern`
nicht bestätigt hast: Sie bleibt an der Freigabe, solange ihr Zitat wörtlich
in Anschreiben, E-Mail oder Lebenslauf steht, auch wenn der nächste Prüfer
sie nicht mehr meldet. Steht es nur noch in den Belegen oder nirgends,
entfällt sie. Solange Aussagen offen sind, beantwortet
`freigeben` jede: `confirmed` nennt die Nummern derer, die stimmen,
`rejected` die Nummern derer, die nicht stimmen; jede Nummer steht in genau
einer der beiden Listen. Den Befehl zeigt `start` hinter `Mit unbelegten
Aussagen:`; das Beispiel nennt keine Nummer, die Nummern trägst du selbst
ein. Unverändert abgeschickt ist es bei offenen Aussagen unklar: Der Lauf
hält mit einer Meldung wieder in `freigabe` und streicht nichts.

```sh
ki-dev -f bewerbung.toml resume 0001 \
  --answer '{"event": "freigeben", "confirmed": [], "rejected": []}' \
  --runs-dir DATENORDNER/laeufe
```

Stehen alle Nummern in `confirmed`, ist der Lauf ohne weiteren Aufruf der
KI beendet. Nennt `rejected` Aussagen, endet er noch nicht: Nur diese
werden gestrichen, die Kontrollen laufen neu, und der Lauf hält wieder in
`freigabe`. Jeder Streichbefund an Schreiber, Korrektor oder Auswahl nennt
Zitat und Quelle genau wie die Freigabe. Auch der nächste Prüfer sieht die
gestrichenen Aussagen mit dieser Quelle, selbst wenn der Korrektor nicht
gerufen wird, und prüft, dass Brief und Belege nicht mehr sagen als der
belegte Wert; steht noch mehr da, meldet er einen Befund. Steht das Zitat einer gestrichenen Aussage in genau einer
Aussage der Belege und nicht im Lebenslauf (der gebauten Fassung), setzt das
Programm deren Text auf den belegten Wert (auch in
`ausgabe/vorschlag.yaml`), ohne neue Auswahl; ein Wert, der eine Zahl ist,
wird dabei Text. Steht das Zitat auch in Anschreiben oder E-Mail, bleibt der
geprüfte Brief: Der Korrektor ändert nur die Sätze, die mehr sagen als
belegt, behält das Belegte und streicht weitere gestrichene Aussagen im
Brief mit; danach lesen Prüfer, Brief-Leser und Leser ohne Vorwissen neu.
Steht es nicht im Brief, oder gibt es kein Anschreiben, wird der Korrektor
nicht gerufen: Der Prüfer prüft gleich neu, danach lesen die Leser, falls
es einen Brief gibt. Den heutigen Weg wie Befunde an die Rolle, die die
Aussage geschrieben hat (Schreiber oder Korrektor, bei einer Aussage der
Belege oder des Lebenslaufs eine neue Auswahl), nehmen die Streichungen,
wenn das Zitat in keiner oder in mehreren Aussagen der Belege oder im
Lebenslauf steht oder der belegte Wert leer, `null` oder ein Wahrheitswert
ist. Geht dabei auch nur eine Streichung an die Auswahl, erhält die neue
Auswahl alle Streichungen.
Bei `aendern` und `brief_aendern` ist
`confirmed` freiwillig: Genannte Nummern sind bestätigt, die übrigen bleiben
offen, ohne Streichung; `rejected` gilt dort als unklar. `ablehnen` braucht
nichts. Fehlt bei `freigeben` mit offenen Aussagen `confirmed` oder
`rejected`, fehlt eine Nummer, steht eine in beiden Listen, oder ist eine
Nummer unbekannt, doppelt oder keine ganze Zahl (auch `1.0`), hält der Lauf
mit einer Meldung wieder in `freigabe`, schreibt nichts und streicht
nichts: Nicht genannt heißt nicht nein.

**Abgelöste Angaben.** Hast du nach einem Einwand (siehe **Vorabfragen** unten)
einem neuen Wert für eine Angabe zugestimmt oder sie ganz entfallen lassen, gilt
der alte Wert als abgelöst. Die
Fassungen zu den Vorabfragen entstehen dann nur aus dem neuen Wert. Nach deiner
Wahl läuft die Auswahl vor dem Brief erneut, ohne neue Vorabfragen: Der
Auswähler ersetzt den alten Wert im Lebenslauf dieser Bewerbung oder nimmt ihn
heraus. Die Freigabe nennt je Angabe die Fundstelle, den alten und den jetzt
gültigen Wert und ob der alte noch im gebauten Lebenslauf steht:

- `ACHTUNG: Der alte Wert steht noch im gebauten Lebenslauf.` Der Auswähler
  hat ihn weder ersetzt noch herausgenommen. Verlange mit `aendern` eine
  andere Lösung oder ändere deine Lebenslauf-Datei und starte neu.
- `Der alte Wert steht nicht mehr im gebauten Lebenslauf.` War der alte Wert
  eine Liste oder Zuordnung, sucht das Programm nur nach ihr als Ganzem, nicht
  nach einzelnen Teilen, und sagt das dazu.

Ein Text zählt als ganze Textstelle an Wortgrenzen; steht er nur als Teil des
neuen Werts da, meldet die Freigabe ihn nicht. Deine Lebenslauf-Dateien und
`eingabe/aussagen/belegt.yaml` bleiben gleich. Ohne abgelöste Angabe fehlt der
Abschnitt, und auf deine Wahl folgt gleich der Brief.

Bestätigte Angaben gelten im Rest des Laufs als belegt: Prüfer, Auswahl,
Schreiber und Korrektor sehen sie im Wortlaut in einem eigenen Abschnitt. Das Paket
legt sie je Bewerbung in `DATENORDNER/confirmed/NNNN.yaml` ab, einer Liste
von Einträgen mit `text`. Den Pfad nennt `eingabe/ablauf.json` als
`confirmed_file`. Ist eine vorhandene Datei dort ungültig, bricht der Lauf
mit Datei und Feldpfad ab und lässt die Datei unverändert.

Neue Läufe nutzen das Bestätigte früherer Bewerbungen aus der
[Ablage der Aussagen](daten.md#ablage-der-aussagen). `start` und `revise`
übernehmen zuerst den Eingang wie
[`uebernehmen`](#aussagen-übernehmen-und-beurteilen), ohne KI; einen eigenen
Befehl brauchst du nicht. Danach entscheidet der Status:

- **Bestätigt**: Die Aussage steht mit Status und Quellen in
  `eingabe/aussagen/belegt.yaml` und gilt von Anfang an als belegt, für
  Auswahl, Schreiber, Prüfer und Korrektor. Die Übergaben nennen nur Pfad,
  Anzahl und Zeichenzahl der Datei; die Rollen suchen dort gezielt
  ([Bestand als Verweis](rollen.md#rollen-und-kosten)). So bleibt die Übergabe
  gleich lang, gleich wie viel du schon bestätigt hast. Bestätigst du im neuen
  Lauf weitere, stehen sie in späteren Übergaben im Wortlaut daneben.
- **Offen**: Sie steht in `eingabe/aussagen/offen.yaml` und kommt nur als
  Vorschlag einer Vorabfrage vor, nie als Beleg. Texte, die schon unter
  `antworten/` stehen, fehlen dort; der Auswähler sieht sie als frühere Antwort.
- **Abgelehnt**: Sie erreicht keinen Lauf als Beleg. Sie fehlt in den
  Kopien von `antworten/` und als Textstelle in denen der Projekte, auch
  wenn ein längerer Text ihren Wortlaut enthält. Enthält ihn eine andere
  Aussage, kommt auch diese nicht in den Lauf, selbst wenn du sie bestätigt
  hast; die Ausgabe nennt beide Kennungen (`Nicht im Lauf: …`), damit du neu
  urteilst oder umformulierst. Enthält ihn das Zitat einer Quelle, fehlt im
  Lauf nur das Zitat.

Verglichen wird an Wortgrenzen, ohne Groß-/Kleinschreibung und Leerraum. Ein
abgelehnter Wortlaut unter drei Wörtern zählt nur gegenüber einer Aussage oder
Antwort, deren ganzer Text gleich ist. Ein abgelehntes „Ja“ sperrt also weder
„Java-Entwickler“ noch das Feld `umzug: ja` einer Fassung.

Steht der Wortlaut einer abgelehnten Aussage in einer Lebenslauf-Fassung,
einem Bogen oder einem Baustein, legt der Befehl keine Bewerbung an und nennt
jede Stelle, etwa `aussage:3f1c0a9d5b7e2468 in lebenslauf/web.yaml`. Deine
Dateien ändert er nie: Berichtige sie oder urteile neu mit `urteil`. Leitlinien
prüft er nicht; dort darf stehen, was nie im Brief stehen soll.

Ein Eintrag in `confirmed/` darf neben `text` freiwillig diese Felder
tragen, jedes ein nicht leerer Text:

- `projekt`: das Projekt, zu dem die Angabe gehört.
- `quelle`: die Kennung der Fundstelle, freier Text.
- `zitat`: ein kurzer Wortlaut dort.
- `umfang`: wie weit die Angabe reicht, einer von drei Werten:
  `grundentwurf` (eigener Grundentwurf), `wiederkehrende_rolle` (eine
  Rolle, die du immer wieder hattest) oder `einzelbeispiel` (ein einzelnes
  Beispiel, nicht verallgemeinern).

```yaml
- text: Ich habe den Ablauf Kiesel entworfen.
  projekt: Kiesel
  quelle: transkript-0042
  zitat: Wir nehmen einen Automaten.
  umfang: grundentwurf
```

Auswahl, Schreiber, Prüfer, Prüfung des Briefs und Korrektor lesen in
`eingabe/aussagen/belegt.yaml` zu jeder Angabe denselben Status, Projekt,
Umfang und dieselben Quellen mit Titel, Fundstelle und Zitat, damit sie deinen
Beitrag im richtigen Umfang nennen. Der Leser ohne Vorwissen sieht sie nicht: Was er wissen soll, muss im
Brief oder Lebenslauf stehen.

Ist eine Datei im Eingang ungültig (kein YAML, fehlendes, leeres oder
unbekanntes Feld, falscher Wert), bricht der Befehl ab, bevor er etwas anlegt,
und nennt Datei und Feldpfad, nie den Wert. Ebenso hält ihn, was
[`objekte`](#objekte-prüfen-suchen-und-zeigen) in der Datenbank beanstandet, etwa
ein Verweis ins Leere.

Einen Lauf, der vor der Ablage begann und bei dir hält, setzt du fort wie
bisher. Hält ein alter Lauf schon beim Einlesen, weil
`eingabe/aussagen/belegt.yaml` fehlt, starte die Bewerbung neu. Fehlt die
Datei erst später oder steht darin eine Angabe nicht mehr, die der Lauf kennt,
hält er vor dem nächsten Aufruf, der auf sie verweist, und nennt den Pfad.

**Vorabfragen.** Vor dem ersten Brief eines Laufs hält der Lauf einmal in
`pre_question`. Eine frische Sitzung des Auswählers schlägt höchstens drei
Fragen vor, die dein Urteil brauchen: genau eine zur Motivation, freiwillig
eine zum tragenden Beleg und eine zum stärksten Einwand eines HR-Lesers. Zu
jeder Frage stehen zwei bis drei Vorschläge mit Fundstelle und dem Wert dort.
Die Fundstelle (`source`) ist ein Verweis in deine Lebenslauf-Daten, eine
Textstelle einer [Projektdatei](daten.md#projektdatei-als-beleg), eine
bestätigte Angabe, eine frühere Antwort oder deren bestätigte Fassung oder eine
offene Aussage im Wortlaut; das Programm prüft sie. Bei einer offenen steht
als Fundstelle „offene Aussage“. Ist eine ungültig, schlägt die Rolle einmal
erneut vor, danach entfällt nur der ungültige Vorschlag. Du antwortest je Frage
mit der Nummer eines Vorschlags oder mit eigenem Text:

```bash
ki-dev -f bewerbung.toml resume 0001 --answer '{"event": "answered", "answers": [{"number": 1, "suggestion": 2}, {"number": 2, "text": "…"}]}' --runs-dir DATENORDNER/laeufe
```

Passt ein Vorschlag nicht ganz, wähle ihn und nenne in `concern` deinen
Einwand: was daran falsch, unklar oder zu eng ist.

```bash
ki-dev -f bewerbung.toml resume 0001 --answer '{"event": "answered", "answers": [{"number": 1, "suggestion": 2, "concern": "…"}]}' --runs-dir DATENORDNER/laeufe
```

Der Einwand ist eine Vorgabe an die Fassung, keine Aussage über dich: Weder er
noch seine Verneinung soll im Brief stehen. `concern` gibt es nur zusammen mit
`suggestion`; ohne Vorschlag oder mit `text` weist der Lauf die Antwort ab und
schreibt nichts.

Eine nicht genannte Frage ist weggelassen; ohne Antwort zur Motivation nennt
der Brief keinen Grund. Eine unbekannte oder doppelte Nummer schreibt nichts,
der Lauf fragt erneut.

Zu einem Einwand klärt der Lauf zuerst die Angabe, bevor eine Fassung entsteht.
Eine frische Sitzung des Auswählers ordnet ihn ein:

- `correct`: Die Angabe ist falsch oder unklar.
- `replace`: Der Beleg trägt nicht oder hat das falsche Gewicht.
- `rephrase`: Nur die Wirkung des Satzes stört. Dann gibt es keinen Vorschlag zur
  Angabe, und der Einwand geht gleich an die Fassungen.

Zu `correct` und `replace` sucht sie im Bestand des Laufs (bestätigte und offene
Aussagen, Projektdateien, Lebenslauf-Daten) bis zu drei Kandidaten mit
Fundstelle; das Programm prüft jede. Ist eine ungültig, leer oder die bemängelte
selbst, passt eine Nummer nicht oder fehlt eine Angabe, antwortet die Rolle
einmal erneut; danach entfällt ein solcher Kandidat, und jeder andere Fehler
hält den Lauf.

Dann hält der Lauf in `data_question`. Je Vorschlag stehen dort dein Einwand im
Wortlaut, Art und Stelle, der Wert vorher und zu jeder Wahl der Wert nachher,
zu einem Kandidaten mit Quelle und Zitat, dazu, was sich ändert, ob die Angabe
nur für den Brief vorgesehen ist oder auch im gebauten Lebenslauf steht, und was
dem Auswähler fehlte. Ohne Kandidaten ist Weglassen der Vorschlag.

**Suche in deinen Quellen.** Findet der Auswähler zu einem Vorschlag im Bestand
keinen Kandidaten, sucht der Lauf vor diesem Halt selbst in den Ordnern aus
`[quellen]`, auf dem Weg von [`untersuchen`](#angaben-untersuchen) und mit einer
Frage aus dem Einwand. Haben alle Vorschläge einen Kandidaten, sucht er nicht.
Die Funde stehen mit Quelle und Zitat als Kandidaten am Halt und sind
unbestätigt, bis du zustimmst; sie liegen auch in `DATENORDNER/angaben/`. Ohne
belegten Fund sagt der Halt das und nennt die Frage. Nennt `config.toml` keine
`[quellen]`, entfällt die Suche; der Halt sagt es und nennt den Befehl, mit dem
du später selbst suchst.

Die Suche ist ein eigener Lauf `untersuchung-NNNN` und kann lange dauern; es
gelten die Grenzen seiner Vorlage. Scheitert sie, hält die Bewerbung in
`source_search`, und die Meldung nennt den Grund:

- Fehlt ein Ordner aus `[quellen]`, nennt sie seinen Pfad. Lege ihn an oder
  berichtige `config.toml`.
- Hält die Untersuchung, etwa an einer Grenze, nennt sie den Befehl, der die
  Untersuchung fortsetzt. Führe ihn zuerst aus; `untersuchen --weiter` ist
  danach nicht nötig.

Dann setzt du die Bewerbung ohne Antwort fort:

```bash
ki-dev -f bewerbung.toml resume 0001 --runs-dir DATENORDNER/laeufe
```

Der Auswähler wird dabei nicht erneut gerufen. Nummer und Ergebnis der
Untersuchung zu Frage N stehen im Arbeitsordner in
`ausgabe/untersuchung-N.json`; darum liest der Lauf eine begonnene Untersuchung
weiter und startet keine neue. Willst du eine neue, etwa weil ihr Laufordner
fehlt, lösche diese Datei vor dem Fortsetzen.

Am Halt wählst du zu jeder Nummer genau eins:

```bash
ki-dev -f bewerbung.toml resume 0001 --answer '{"event": "answered", "answers": [{"number": 1, "candidate": 1}, {"number": 2, "omit": true}]}' --runs-dir DATENORDNER/laeufe
```

- `"candidate": 1` stimmt diesem Kandidaten zu.
- `"text": "…"` setzt deinen Wortlaut für die Angabe ein; er hat keine Quelle.
- `"omit": true` lässt die Angabe weg. Bleibt vom gewählten Vorschlag ein Rest,
  gilt er, sonst entfällt die Frage.
- `"keep": true` behält die Angabe. Das ist keine Zustimmung: Nichts wird
  abgelegt, und der Einwand geht wie bei `rephrase` an die Fassungen.

Ein zugestimmter Wert gilt sofort als bestätigt und liegt mit Quelle und Zitat
des Kandidaten in `DATENORDNER/confirmed/NNNN.yaml`; neue Bewerbungen kennen ihn
von dort. Der alte gilt in diesem Lauf als abgelöst, siehe **Abgelöste Angaben**
oben; im Datenordner bleibt er, wie er war. Ist danach nichts mehr abzustimmen,
läuft gleich die Auswahl erneut. Fehlt eine Nummer, ist sie doppelt oder gibt es
sie oder den Kandidaten nicht, schreibt der Lauf nichts und fragt erneut.

Hast du eine Frage mit eigenem Text beantwortet oder zu einem Vorschlag einen
Einwand genannt, stimmt der Lauf die Antwort mit dir ab, bevor geschrieben
wird. Eine frische Sitzung des Auswählers nennt Fehlendes und legt zwei
Fassungen in ein bis zwei Sätzen vor, je mit eigener Absicht: was der Leser
für diese Stelle über dich schließen soll. Zu jeder Fassung zitiert sie
wörtlich die Anforderung oder Aufgabe der Anzeige, der die Fassung dient.
Deine Antwort ist dabei Auskunft, kein Wortlaut. Zu einem Einwand nennt sie
zuerst, was er am Vorschlag bemängelt, und je Fassung, wie sie es behebt.

Fassungen zu einem Einwand prüft danach der `letter_checker` in frischer
Sitzung. Er kennt Frage, Vorschlag und Einwand, nicht aber, wie der Auswähler
ihn verstanden hat, und urteilt je Fassung: Sagt sie den Einwand oder seine
Verneinung aus, oder behält sie das Bemängelte? Ein Treffer geht einmal je
Abstimmung mit Zitat und Grund an den Auswähler zurück, der neue Fassungen
vorlegt; bleibt danach einer, hält der Lauf nicht mit Fehler, sondern der Halt
nennt ihn an der Fassung. Fehlt in der Prüfung eine Kennung, ist sie doppelt
oder unbekannt oder steht ein Zitat nicht in der Fassung, antwortet die Rolle
einmal erneut; danach hält der Lauf mit Fehler.

Danach lesen zwei frische Sitzungen des Lesers ohne Vorwissen die Fassungen,
ohne Absicht, Zitat der Anzeige, Frage, Antwort und Einwand zu kennen. Sie
nennen auch, was ein Fremder nicht einordnen kann, etwa eine Zahl ohne Bezug.
Passen die Nummern nicht, fehlt zu einem Einwand eine Angabe, sind Fassungen
oder Absichten gleich, steht das Zitat nicht in der Anzeige oder ist eine
Lesung unbrauchbar (Kennung fehlt, doppelt oder unbekannt, Zitat leer oder
nicht in der Fassung), antwortet die Rolle einmal erneut; danach hält der Lauf
mit Fehler.

Der Halt der Abstimmung (`pre_wording`) ist kurz. Je Frage zeigt er Nummer, Art und
was fehlt, zu einem Einwand auch „Dein Einwand:“, „So verstanden:“ und je
Fassung „Fassung N behebt es so:“. Hat der Lauf den Einwand falsch verstanden,
setze mit `text` deinen Wortlaut ein. Dann folgt je Fassung:

- den Wortlaut und das Zitat der Anzeige;
- „Einwand nicht behoben:“ mit Zitat und Grund, wenn die Prüfung nach der
  Rückgabe noch einen Treffer hat;
- je Leser eine Zeile: weiterlesen oder weglegen und was er schließt;
- „Nicht einzuordnen:“ mit den Stellen, die einer der Leser nicht einordnen
  kann; ohne solche Stelle fehlt die Zeile;
- „Beide lesen weiter“, „Beide legen weg“ oder „Uneinig“.

Alles Übrige steht in `ausgabe/abstimmung.md` im Arbeitsordner: Frage, deine
Antwort (zu einem Einwand Vorschlag, Einwand, sein Verständnis und offene
Treffer) und je Fassung die Absicht und beide Lesungen vollständig, auch mit
Zweck und ausschlaggebender Stelle. Das Programm schreibt die Datei vor dem
Halt; sie ist nur zum Lesen, kein Schritt liest sie. Ohne eigenen Text und
ohne Einwand entsteht sie nicht.

Die Leser sind Modelle und ihre Lesungen nur Auskunft: Du
kannst jede Fassung wählen. Du entscheidest zu jeder gezeigten Nummer:

```bash
ki-dev -f bewerbung.toml resume 0001 --answer '{"event": "answered", "answers": [{"number": 1, "version": 2}, {"number": 2, "text": "…"}, {"number": 3, "omit": true}]}' --runs-dir DATENORDNER/laeufe
```

`version` (1 oder 2) wählt die Fassung, `text` ersetzt beide ohne weitere
Lesung, `omit` lässt die Frage weg. Fehlt eine Nummer oder gibt es sie oder
die Fassung nicht, schreibt der Lauf nichts und fragt erneut. Vorschläge ohne
Einwand und weggelassene Fragen brauchen keine Abstimmung; ohne eigenen Text
und ohne Einwand gibt es keinen weiteren Halt.

Die Antworten legt der Lauf erst nach dem letzten Halt ab. Sie gehen an Schreiber und
Korrektor, zu eigenem Text und Einwand als bestätigte Fassung, gelten so im
Lauf als bestätigte Angaben und liegen unter `DATENORDNER/antworten/NNNN.yaml`
mit `kind`, `question`, `answer`, `title` und zu eigenem Text `wording`. Zu
einem Einwand steht in `answer` nur die bestätigte Fassung, weder der
bemängelte Vorschlag noch der Einwand; so kommt beides in der nächsten
Bewerbung nicht zurück. Der Startbefehl kopiert `antworten/*.yaml` ohne
abgelehnte Aussagen nach `eingabe/antworten/`; die nächste Bewerbung schlägt
eine passende Antwort als erste vor. Ihre Übergabe nennt nur den Ordner mit
Anzahl und Zeichenzahl, und der Auswähler sucht dort nach Art der Frage und
Begriffen der Stelle. Fehlt der Ordner oder eine Antwort, die der Lauf kennt,
hält er vor dem Aufruf und nennt den Pfad; ohne frühere Antworten fehlt der
Abschnitt. Nach einer Korrektur der Auswahl oder
einem Hinweis fragt der Lauf nicht erneut. Ohne Anschreiben und bei `revise
--nur-pruefen` oder `--brief` gibt es keine Vorabfragen.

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
[Rollen und Kosten](rollen.md#rollen-und-kosten). Ist die Grenze erreicht, hält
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
an, siehe [Anpassung an die Stelle](daten.md#anpassung-an-die-stelle).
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
- Auch deine Antworten auf die Vorabfragen kommen aus `record.json` mit, im
  Wortlaut am Ende des früheren Laufs, auch bei `--nur-pruefen` und
  `--brief`; `revise` fragt sie darum nicht erneut (nur bei `--hinweis` zu
  einer älteren Bewerbung ohne solche Antworten). Sagt eine ältere
  Bewerbung nicht, ob eine Antwort bestätigter Wortlaut ist, gilt sie nur als
  Angabe; ihr Satz im Brief ist dann nicht geschützt. War ein Hinweis jünger
  als die Antworten, gelten nur die Sätze, die danach noch als ganze im Brief stehen;
  auch bei älteren Bewerbungen kommt so kein beanstandeter Satz zurück.
  Frühere Wortlaute kommen als nicht zu übernehmen mit, siehe
  [Bestätigter Text und Hinweise](rollen.md#bestätigter-text-und-hinweise).
  Dasselbe gilt für den Hinweis dieses `revise`. Eine Antwort gilt
  weiter, auch wenn ihre Aussage in der Ablage noch offen ist. Hast du sie
  abgelehnt, gilt die Frage als weggelassen, auch wenn eine Korrektur die
  Antwort seither umformuliert hat; die Ausgabe nennt Aussage, Bewerbung und
  Frage (`Abgelehnt, Antwort entfällt: …`). Liegt unter der früheren Nummer
  keine Antwort zur Frage (nach mehrfachem `revise`), zählen die Antworten
  aller Bewerbungen auf dieselbe Frage: Eine umformulierte entfällt nur, wenn
  alle abgelehnt sind.
- Brief, E-Mail, Vorschlag und Lebenslauf der früheren Bewerbung kommen
  unverändert mit. Steht dort ein abgelehnter Wortlaut, hält `revise` nicht:
  Die Ausgabe nennt Aussage und Ort (`Abgelehnt, wird nicht übernommen: …`),
  und Auswähler und Schreiber sehen ihn als nicht zu übernehmen
  (`rejected_claims` in `previous.json`).
- Deine früheren Hinweise kommen aus `ausgabe/hinweise.yaml` mit
  (`earlier_hints`), auch über mehrere `revise`: Sie schützen ihre Sätze, die
  noch im Brief stehen, gelten aber nicht als neue Anweisung.
- Die Sprache steht ebenfalls in `eingabe/previous.json`: `--sprache`
  geht vor, sonst gilt `sprache` aus `eingabe/bewerbung.json` der
  früheren Bewerbung, sonst `sprache` aus ihrem Datensatz. Hat keine
  der drei eine Sprache (die Bewerbung entstand vor `--sprache`), bricht
  `revise` ab und nennt `--sprache`.
- Neu gelesen werden Lebenslauf-Daten, Anschreiben-Bögen,
  die Datenbank mit Aussagen und Projekten, Schema, Sprachen, `korrekturrunden` und Profil, wie bei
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
  [Rollen und Kosten](rollen.md#rollen-und-kosten).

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
- Grenzen zwei Plätze nur mit Leerzeilen aneinander (im Beispiel-Bogen
  `frei.bezug` und `frei.erfahrung`), liest `--brief` die Grenze nur,
  wenn beide Plätze je einen Absatz haben. Hat einer mehrere, bricht
  `revise` ab und nennt beide Plätze, statt die Absätze zu raten; ein
  fester Text zwischen den Plätzen im Bogen behebt das.
- Passt `DATEI` nicht zum Bogen oder bleibt ein Platz leer, bricht
  `revise` ab, bevor es etwas anlegt.

## Rat: Passt die Stelle, wie wirkt der Brief?

`rat ART ZIEL` gibt Auskunft zu einer Stelle (`passung`) oder zu einem
fertigen Brief (`lesung`).

### Passung

`rat passung` sagt, welche Pflichtanforderungen einer Stelle deine Daten
belegen und ob sich die Bewerbung lohnt (echte KI). `ZIEL` ist eine
Stellendatei wie bei `start` oder die vierstellige Nummer einer vorhandenen
Bewerbung; dann gilt deren `stelle.md`:

```sh
python -m bewerbung rat passung stellen/gaertnerei.md
python -m bewerbung rat passung 0001
```

Der Rat ist nur Auskunft: Er ändert keine Bewerbung und hält keine an. Der
Bericht steht danach mit Art und Ziel in `DATENORDNER/rat/NNNN.md`. Er
stuft jede Pflichtanforderung als belegt, teilweise belegt oder nicht belegt
ein, mit Fundstelle, und endet mit einem Urteil: bewerben, nur mit
genannter Bedingung oder nicht bewerben. Nähe, etwa eine andere
Programmiersprache, gilt nicht als Beleg.

- Die KI liest nur die Lesemappe `rat/NNNN/lesemappe/`: Kopien der Stelle,
  aller Lebenslauf-Fassungen und deiner bestätigten Angaben aus
  `confirmed/`. `index.md` darin nennt je Datei den Tag der letzten
  Änderung. Unbestätigtes aus `angaben/`, Antworten auf Vorabfragen,
  Anschreiben-Bögen und die Kontaktdatei kommen nicht hinein.
- `rat/NNNN/` ist das Basis-Repo, `rat/NNNN.toml` das Profil; der Lauf heißt
  `rat-NNNN` im Ordner für Läufe.
- Bei unbekannter `ART` nennt die Meldung die vorhandenen, bei fehlender
  Datei oder Bewerbung den Pfad; angelegt wird nichts.
- Hält der Lauf oder fehlt der Bericht, entsteht kein `rat/NNNN.md`. Die
  Meldung nennt Lauf, Status, Pfade und den Befehl zum Fortsetzen, nie Text
  der KI; ein vorläufiger Bericht liegt in `rat/NNNN/bericht.md`. Nach dem
  Fortsetzen liest `python -m bewerbung rat passung --weiter NNNN` den Lauf
  ein, ohne ihn zu starten.

### Lesung

`rat lesung NUMMER` lässt zwei Leser ohne Vorwissen den fertigen Brief einer
vorhandenen Bewerbung lesen (echte KI), etwa vor dem Versand oder nach einer
Änderung von Hand:

```sh
python -m bewerbung rat lesung 0001
```

Gelesen wird `ausgabe/anschreiben.md` zur `stelle.md` der Bewerbung,
absatzweise und zweimal in frischer Sitzung; kein Leser kennt die andere
Lesung. Ein Absatz ist ein Block zwischen Leerzeilen, der keine Überschrift
ist und auf Punkt, Ausrufe- oder Fragezeichen endet, auch wenn dahinter noch
Anführungszeichen, Klammern oder Sternchen schließen. Eine Aufzählung ist
auch ohne Schlusspunkt ein Absatz. Kopf, Datum, Anrede und Gruß werden so
nicht gelesen, ein Vermerk nach dem Gruß mit Schlusspunkt schon, ebenso eine
Anrede mit Ausrufezeichen. Platzhalter wie `{{kontakt.name}}` bleiben stehen.

Der Bericht in `DATENORDNER/rat/NNNN.md` nennt die Absätze `A1`, `A2` … und
zeigt der Reihe nach:

- was beide sagen: beide lesen weiter, beide legen weg, und Stellen, die
  beide nicht einordnen können;
- was nur einer sagt: wer allein weglegt, mit der ausschlaggebenden Stelle,
  und was nur er nicht einordnen kann;
- je Absatz den Text und beide Lesungen vollständig: Schluss, Zweck,
  weiterlesen oder weglegen mit Stelle, Unklares;
- unter „Nicht gelesen“ jeden übrigen Block des Briefs im Wortlaut. Steht
  dort mehr als Kopf, Datum, Überschrift, Anrede und Gruß, hat kein Leser
  diesen Text gesehen.

Auch das ist nur Auskunft: Der Brief bleibt unverändert, der Bericht schlägt
nichts vor.

- Die Lesemappe enthält nur Stelle und Brief, weder Lebenslauf noch
  bestätigte Angaben.
- Eine Stellendatei als `ZIEL`, eine fehlende Bewerbung und ein fehlender
  Brief oder einer ohne Absatz sind Fehler, ebenso eine Stelle oder ein
  Brief, der kein UTF-8-Text ist; die Meldung nennt den Pfad, angelegt wird
  nichts.
- Eine unbrauchbare Lesung (Kennung fehlt, doppelt oder unbekannt, Zitat
  nicht im Absatz) wird einmal wiederholt; danach hält der Lauf mit Fehler,
  und es entsteht kein Bericht.
- Ordner, Profil, Lauf und `--weiter NNNN` wie bei `passung`.

### Vorlagen der Arten

Die Vorlage einer Art liegt in `bewerbung/advice_kinds/ART/`: Frage
(`question.md`), Kriterien (`criteria.md`), Rollen und Grenzen
(`profile.toml`) und in `advice.toml` der ki-dev-Ablauf (`flow`) als Name,
absoluter Pfad oder `./DATEI` relativ zur Wurzel des Pakets. `documents`
nennt die Unterlagen der Lesemappe: `letter` für Stelle und Brief, ohne
Angabe die von `passung`. Änderungen dort gelten ab dem nächsten Rat.

## Angaben untersuchen

`untersuchen` stellt eine Frage zu einer Angabe über dich, etwa zu deinem
eigenen Beitrag in einem Projekt, an den ki-dev-Ablauf `investigate`
(echte KI). Er liest nur die Ordner aus `[quellen]` in `config.toml`, je
Eintrag ein Name und ein absoluter Ordner:

```toml
[quellen]
transkripte = "/absoluter/pfad/transkripte"
```

```sh
python -m bewerbung untersuchen "Was habe ich am Ablauf selbst entworfen?"
```

Je Untersuchung entstehen unter `DATENORDNER/untersuchungen/` das
Basis-Repo `NNNN` und das Profil `NNNN.toml` aus der Vorlage
`bewerbung/investigate_profile.toml`: nur lesend (`access_profile =
"read"`), die Quellen als `[container] references`, im Container unter
`/references/<Ordnername>`. Der Lauf heißt `untersuchung-NNNN` im Ordner
für Läufe. Der Bericht nennt jede Aussage in fester Form (Aussage,
Projekt, Quelle, Zitat, Umfang); `untersuchen` legt sie unbestätigt in
`DATENORDNER/angaben/NNNN.yaml` ab, mit den Feldern bestätigter Angaben
wie in `confirmed/`. Bewerbungsläufe sehen `angaben/` nicht.

- Fehlt ein Ordner aus `[quellen]`, hält der Befehl vor dem Start mit
  dessen Pfad und legt nichts an.
- Belegen die Quellen keine Aussage, endet der Befehl ohne Fehler mit
  „keine belegte Aussage“ und dem Pfad zu `untersuchungen/NNNN/bericht.md`;
  unter `angaben/` entsteht nichts.
- Hält der Lauf oder ist der Bericht nicht lesbar, entsteht keine Datei
  unter `angaben/`. Beim Halt nennt die Meldung Lauf, `status`, `state`,
  den Grund von ki-dev, falls gesetzt, die Pfade zu Laufordner und
  `untersuchungen/NNNN/bericht.md` sowie den Befehl zum Fortsetzen. Text der KI (Bericht, Urteil der
  Prüfung) steht nie in der Ausgabe, weil er aus deinen Quellen stammt.

Die Vorlage setzt Grenzen für Quellen von einigen MB: je Aufruf
`max_turns`, `max_budget_usd`, `max_context_tokens` und `timeout_s` für
`worker` und `review`, laufweit `[limits]` mit `max_agent_calls`,
`max_claude_cost_usd` und `max_fresh_tokens`. Hält ein Lauf an einer
Grenze, kannst du sie in `untersuchungen/NNNN.toml` erhöhen. Die
Halt-Meldung nennt den Befehl zum Fortsetzen, den `ki-dev status` für
diesen Halt angibt, ergänzt um `--profile untersuchungen/NNNN.toml` und
`--runs-dir`, etwa `ki-dev -f investigate resume untersuchung-NNNN
--answer ANTWORT_JSON --profile … --runs-dir …`; `ANTWORT_JSON` ersetzt
du durch eine der Antworten, die `ki-dev status` nennt. Danach liest

```sh
python -m bewerbung untersuchen --weiter NNNN
```

den Lauf `untersuchung-NNNN`, ohne ihn zu starten. Ist er fertig, entsteht
`angaben/NNNN.yaml` wie nach einem ungestörten Lauf. Hält er noch, nennt
die Meldung wie oben Lauf, Status, Pfade und den Befehl zum Fortsetzen;
es entsteht nichts unter `angaben/`. Fehlt `untersuchungen/NNNN` oder der
Laufordner, hält der Befehl mit dem Pfad.

## Angaben bestätigen

`bestaetigen` übernimmt Aussagen einer Untersuchung, ohne KI. Die Aussagen
in `angaben/NNNN.yaml` zählen ab 1 in Dateireihenfolge; jede Nummer steht
in genau einer der Listen `--confirmed` (bestätigt) und `--rejected`
(nicht bestätigt):

```sh
python -m bewerbung bestaetigen 0001 --confirmed 1,3 --rejected 2
```

Die bestätigten Aussagen gehen mit allen Feldern nach
`DATENORDNER/confirmed/untersuchung-NNNN.yaml`; wie alles unter
`confirmed/` übernimmt `start` sie in die Ablage, dort und in jeder neuen
Bewerbung gelten sie als bestätigt. Deine Antwort steht danach in `angaben/NNNN-antwort.yaml`.

- Fehlt eine Nummer, steht sie doppelt oder gibt es sie nicht, schreibt
  der Befehl nichts und nennt die Nummer.
- Gibt es `angaben/NNNN-antwort.yaml` schon, schreibt der Befehl nichts und
  nennt diese Datei.
- Fehlt `angaben/NNNN.yaml`, hält der Befehl mit dem Pfad.
- Eine Aussage zählt über ihren Text. Steht derselbe Text schon unter
  `confirmed/` oder bei einer kleineren Nummer derselben Antwort, legt der
  Befehl sie nicht ab und meldet je Nummer „gleicher Text schon bestätigt,
  nicht abgelegt“; am Ende zählt er abgelegte und nicht abgelegte getrennt.

## Aussagen übernehmen und beurteilen

Zwei Befehle führen die [Ablage der Aussagen](daten.md#ablage-der-aussagen),
ohne KI und ohne ki-dev. Sie ändern keine Fassung und keine Bewerbung.

`uebernehmen` legt an, was unter `confirmed/`, `angaben/` und `antworten/`
steht, als Aussagen mit Status und Quelle:

```sh
python -m bewerbung uebernehmen
```

`start` und `revise` tun dasselbe vor jeder Bewerbung. Die Ausgabe zählt neue,
bestätigte, abgelehnte und widersprüchliche Aussagen, ohne deren Text.

- Bestätigt ist nur, was unter `confirmed/` steht. Eine Nummer unter
  `rejected` in `angaben/NNNN-antwort.yaml` ist abgelehnt, alles andere offen.
- Ist ein Text bestätigt und abgelehnt, gilt abgelehnt. Eine Zeile
  „Widerspruch“ nennt Kennung und Dateien, bis du mit `urteil` entscheidest.
- Eine vorhandene Aussage ändert sich nur, wenn du noch nicht mit `urteil`
  geurteilt hast und der Eingang sie neu bestätigt oder ablehnt. Neue Quellen
  kommen nur dabei dazu. Ohne neue Einträge ändert der Befehl nichts.
- Ist die Datei einer Quelle nicht lesbar, fehlt etwa ihr Ordner, entsteht die
  Aussage trotzdem. Eine Zeile „Zitat nicht geprüft“ nennt Kennung und Grund;
  der Exitcode bleibt 0.
- Ist eine Datei im Eingang ungültig, nennt der Befehl Datei und Feldpfad.
  Scheitert eine Aussage oder Quelle, nennt er `ART:ID` und Merkmal. In beiden
  Fällen speichert er nichts und endet mit Exitcode 1.

`urteil` zeigt eine Aussage mit Text, Status, Quellen und Zitaten oder hält
dein Urteil fest. Die Kennung nennt `suchen --art aussage` hinter `aussage:`:

```sh
python -m bewerbung urteil 3f1c0a9d5b7e2468
python -m bewerbung urteil 3f1c0a9d5b7e2468 --bestaetigt --grund "Selbst gezählt."
python -m bewerbung urteil 3f1c0a9d5b7e2468 --abgelehnt --grund "Die Zahl stimmt nicht."
```

- `--grund` ist Pflicht und steht mit dem Tag von heute unter `urteil` in der
  Aussage. Dein Urteil gilt, bis du neu urteilst.
- `--text "…"` setzt dazu einen neuen Wortlaut. Die Kennung bleibt, der alte
  Wortlaut kommt in die Liste `frueher`; was dort steht, legt `uebernehmen`
  nicht wieder an. Hat schon eine andere Aussage diesen Wortlaut, nennt der
  Befehl sie und schreibt nichts.
- Eine unbekannte Kennung nennt der Befehl und schreibt nichts.

Neue Bewerbungen belegen aus der Ablage: Bestätigtes gilt, Offenes ist nur
Vorschlag, Abgelehntes fehlt, siehe **Unbelegte Aussagen** unter
[Start](#start). Nur `rat passung` liest noch `confirmed/`, auch wenn du eine
Aussage hier abgelehnt hast.

## Eigene Projekte lesen

`projekte` liest deine eigenen Projekte ohne KI und speichert je Projekt ein
Objekt in der Datenbank. So findet der Auswähler auch Einträge im
Lebenslauf, deren Bezug zur Stelle nur die README eines Projekts nennt:

```sh
python -m bewerbung projekte
```

Die Projekte stehen in derselben Tabelle `[quellen]` in `config.toml`, die
auch `untersuchen` nutzt. Projekt ist jeder Ordner daraus, der ein Git-Repo
ist, also `.git` enthält; der Name wird in jeder Bewerbung zum Dateinamen und besteht darum nur
aus Buchstaben, Ziffern, Binde- und Unterstrich:

```toml
[quellen]
kiesel = "/absoluter/pfad/kiesel"
transkripte = "/absoluter/pfad/transkripte"
```

Der Befehl speichert `projekt:kiesel`, Aufbau unter
[Projektdateien](daten.md#projektdateien), und nennt Kennung und Commit. Ein
Ordner ohne `.git`, hier `transkripte`, steht in der Ausgabe als „nicht
gelesen: kein Git-Repo“; das ist kein Fehler.

- Gelesen wird nur der Stand HEAD, nicht der Arbeitsbaum. Was du nicht
  committet hast, fehlt.
- Ändert sich ein Projekt, rufe den Befehl erneut auf; er ersetzt das
  Objekt.
- Fehlt ein Ordner, die README oder ein Commit, ist der Ordner ein
  symbolischer Link, passt der Name nicht oder scheitert git, nennt der
  Befehl Name und Grund, liest die übrigen Projekte und endet mit
  Exitcode 1. Ein schon gespeichertes Projekt bleibt dabei unverändert;
  der Befehl löscht nichts.
- Ohne `[quellen]` hält der Befehl mit einer Meldung.

`start` und `revise` schreiben jedes Projekt nach `eingabe/projekte/NAME.yaml`
der neuen Bewerbung. Der Auswähler bekommt je Datei Pfad, Name und Zeichenzahl
und liest gezielt nach. Eine Textstelle daraus gilt mit Fundstelle und
wörtlichem Zitat als Beleg, siehe
[Projektdatei als Beleg](daten.md#projektdatei-als-beleg).

## Objekte prüfen, suchen und zeigen

Drei Befehle lesen die [Objekte im Datenordner](daten.md#objekte-im-datenordner)
aus der Datenbank `bewerbung.sqlite`, ohne KI und ohne ki-dev; sie ändern kein
Objekt.

`objekte` zählt die Objekte je Art, auch 0, und prüft die Datenbank:

```sh
python -m bewerbung objekte
```

Was das Paket speichert, prüft schon die Datenbank. Schreibst du selbst hinein,
etwa mit `sqlite3`, kann ein Verweis ins Leere zeigen oder ein Wert eine Bedingung
umgehen. Das steht dann auf stderr, etwa `aussage:deploy-kiesel: quellen.0:
Verweis ins Leere`, und der Exitcode ist 1. Meldungen nennen nie einen Textwert.
Gibt es noch keine Datenbank, sagt der Befehl das und legt keine an.

`suchen` findet Objekte aller Arten. Es braucht mindestens eine Angabe,
mehrere gelten zusammen:

```sh
python -m bewerbung suchen "deploy"
python -m bewerbung suchen --art aussage
python -m bewerbung suchen "python" --verweis projekt:kiesel
```

- `TEXT` steht in irgendeinem Textwert des Objekts, auch in `art`, `id` und
  Verweisen; Groß- und Kleinschreibung zählt nicht.
- `--art` ist `quelle`, `aussage` oder `projekt`.
- `--verweis ART:ID` findet Objekte, die auf dieses verweisen.

Jeder Treffer ist eine Zeile mit `ART:ID`, etwa `aussage:deploy-kiesel`. Ohne
Treffer sagt der Befehl das und endet mit Exitcode 0.

`zeigen` gibt ein Objekt mit allen Merkmalen und Verweisen als YAML auf stdout
aus; die Zeilen zu Config und Datenordner stehen hier auf stderr. Eine unbekannte
Kennung endet mit Exitcode 1:

```sh
python -m bewerbung zeigen aussage:deploy-kiesel
```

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

## Ohne Konto ausprobieren

Diese drei Befehle brauchen weder Konto noch Modell und laufen in
Sekunden; alle im Ordner dieses Repos. Der mitgelieferte Fall
`beispiele/fall` (erfundene Person) gilt, solange es keine `config.toml`
gibt.

**`pfad`** zeigt, welchen Datenordner und welchen Ordner für Läufe der
nächste Start benutzt, bevor du etwas anlegst. Belegt von
`tests/test_start.py::test_ohne_config_gilt_der_beispielordner`.

```sh
python -m bewerbung pfad
```

Ausgabe, gekürzt:

```text
Ohne config.toml gilt der Beispielordner.
Datenordner: …/beispiele/fall
Läufe: …/beispiele/fall/laeufe
```

**`markdown`** zeigt eine Lebenslauf-Datei als lesbares Markdown, etwa
um die Daten des Falls in einer Vorschau zu prüfen. Belegt von
`tests/test_markdown.py::test_beispiel_lebenslauf_als_markdown`;
Einzelheiten unter [Lebenslauf als Markdown](#lebenslauf-als-markdown).

```sh
python -m bewerbung markdown beispiele/fall/lebenslauf.yaml
```

Ausgabe, Anfang (die Überschriften sind die Schlüssel der Datei):

```text
# titel

Softwareentwicklung
```

**`einsetzen`** (das Skript `kontakt/einsetzen.py`) setzt die
Kontaktdaten lokal in Lebenslauf und Anschreiben ein; ohne
`kontakt.yaml` nimmt es Demo-Daten und warnt laut, damit du den Weg
ohne echte Daten sehen kannst. Belegt von
`tests/test_einsetzen.py::test_ohne_kontaktdatei_gelten_demo_daten`;
Einzelheiten unter [Kontaktdaten einsetzen](kontaktdaten.md#kontaktdaten-einsetzen).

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

## Abgrenzung

- Inhalte der eigenen Bewerbung liegen in einem eigenen Repo
  (Karriere-Seite, echte Bewerbungen), nicht hier.
- Den Renderer für die Karriere-Seite liefert ein Vorlage-Repo; dieses
  Paket bringt nur den schlanken Markdown-Befehl mit.
