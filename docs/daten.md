# Daten

Diese Datei beschreibt die eigenen Daten: Schema, Lebenslauf-Fassungen, Anschreiben-Bögen, Bausteine, Floskelliste, Leitlinien, die Felder der Bewerbung, die Objekte im Datenordner, die Ablage der Aussagen und die Projektdateien.
Zurück zum [README](../README.md).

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
Unterstrich. Er darf nicht wie eine Art der
[Objekte im Datenordner](#objekte-im-datenordner) heißen, etwa
`projekt.yaml`: So beginnt ein Verweis auf ein Objekt. Symbolische Links im Ordner sind ein Fehler. Jeden dieser
Fehler meldet der Lauf beim Einlesen mit dem Dateinamen, vor dem ersten
Aufruf der KI.

Den Aufbau jeder Datei bestimmst du. Die KI wählt und ordnet nur die
Elemente der Listen, etwa Stationen oder Stichpunkte. Sie nennt dafür
Verweise aus Dateiname ohne Endung und Weg, etwa
`web:berufserfahrung.1` (gezählt ab 0); bei `lebenslauf.yaml` heißt es
`lebenslauf:berufserfahrung.1`.
Belege im Vorschlag haben dieselbe Form, etwa
`lebenslauf:kenntnisse.0.wert`, und dürfen aus jeder Datei kommen. Auch
eine Textstelle deiner Projekte kann Beleg sein, siehe
[Projektdatei als Beleg](#projektdatei-als-beleg).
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
Lebenslauf-Dateien, ein Zitat aus einer
[Projektdatei](#projektdatei-als-beleg) oder eine Angabe, die du bestätigt
hast. Das Programm prüft, dass es den Beleg mit genau diesem Wert oder Zitat
gibt; ob er die Änderung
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

Jede Bewerbung hat eine Sprache: die aus `--sprache`, sonst leitet die KI
aus der Stelle ab, in welcher Sprache sie die Bewerbung erwartet
(Sprache der Anzeige, verlangte Sprachen), unabhängig davon, für welche
Sprachen es Bögen gibt; die Freigabe nennt die Fundstelle in der Anzeige.
Muss übersetzt werden, ist diese Fundstelle Pflicht: Fehlt sie oder steht
sie nicht wörtlich in der Anzeige, geht die Auswahl an die KI zurück. Mit
`--sprache` braucht es keine Fundstelle.
Lebenslauf, Brief und E-Mail entstehen nur in dieser Sprache. Wählt die KI
einen Bogen einer anderen Sprache, obwohl es einen der Sprache gibt, geht
die Auswahl an sie zurück.

**Übersetzung nach Bedarf.** Fehlt der Sprache der Bewerbung ein Text,
übersetzt ihn nach der Auswahl die Rolle `uebersetzer`: eine Sprachkarte
der gebauten Fassung ohne Text der Sprache und ohne `default`, den
gewählten Bogen, wenn es zur Sprache gar keinen Bogen gibt, und dessen
Bausteine ohne Fassung der Sprache. Plätze, E-Mail, Belege, Angaben und
frühere Briefe übersetzt sie nicht. Das Programm nimmt nur die verlangten
Texte an, mit denselben Zahlen und Platzhaltern wie die Quelle; sonst
übersetzt sie einmal erneut, danach hält der Lauf mit Fehler. Erst danach
entstehen Fassung und Brief, der Schreiber schreibt in der Sprache der
Bewerbung. Prüfer und Freigabe sehen Quelle und Übersetzung. Deine Dateien
ändern sich nicht; die Übersetzung gilt nur in diesem Lauf (ein Speicher
je Sprache folgt). Ohne
[Leitlinien](#leitlinien) der Sprache bekommen Schreiber, Vorabfragen und Abstimmung die der
Sprache des übersetzten Bogens. Die [Floskelliste](#floskelliste) einer
anderen Sprache prüft Übersetztes nicht; fehlt die der Sprache, nennt die
Freigabe das. Ohne Bogen (`null`) gibt es weiterhin kein Anschreiben.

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

Weder Auswahl noch Schreiber noch Prüfer bekommen den Text der Bausteine
in der Übergabe, die Bögen stehen dort mit
`{{baustein.NAME}}`. Nur der Übersetzer sieht die Bausteine eines Bogens,
den er übersetzt. Erst die Ablage setzt sie ein, nach den Plätzen,
aus den Laufdaten und aus der Sprache der Bewerbung (übersetzte zuerst), ohne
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
[Kontaktdaten einsetzen](kontaktdaten.md#kontaktdaten-einsetzen). Ohne Anschreiben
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
  Geprüft wird die Liste der Sprache der Bewerbung und nur der Text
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

| Übergabe | Leitlinien |
| --- | --- |
| Auswahl (Auswähler) | Auswähler |
| Vorabfragen und Abstimmung (Auswähler) | Auswähler, dahinter die des Schreibers als „Leitlinien für Sätze im Brief“ |
| Brief und Korrekturrunden (Schreiber, Korrektor) | Schreiber |

Vorschläge und Fassungen können wörtlich in den Brief gehen; darum gelten
für sie dieselben Regeln wie für den Schreiber. Die übrigen Rollen,
auch der Leser ohne Vorwissen, bekommen keine Leitlinien.

- **Ort:** `anschreiben/<sprache>/leitlinien-schreiber.md` und
  `anschreiben/<sprache>/leitlinien-auswaehler.md`, freiwillig, UTF-8.
  Sie sind keine Bögen. An jedem anderen Ort unter `anschreiben/` hält
  die Datei den Lauf beim Einlesen; ohne Sprachordner gelten nur die
  Leitlinien des Pakets.
- **Sprache:** Schreiber und Korrektor bekommen die Datei der Sprache
  der Bewerbung. Der Auswähler bekommt mit `--sprache` nur die dieser
  Sprache, ohne `--sprache` die aller Sprachordner, je mit Sprachkopf;
  in Vorabfragen und Abstimmung steht die Sprache fest, dort bekommt er
  beide Dateien nur in der Sprache der Bewerbung.
- **Beispiel:** `beispiele/mehrere/anschreiben/de/`.

## Felder der Bewerbung

In Bögen und Bausteinen eines Sprachordners setzt das Programm zwei
Felder ein:

- `{{bewerbung.titel}}`: der Titel der Bewerbung aus `--titel`, ohne
  `--titel` `Bewerbung NNNN`.
- `{{bewerbung.datum}}`: das Datum der Ablage (heute) in der Form der
  Sprache der Bewerbung.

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

## Objekte im Datenordner

Ein Objekt hat eine `art` und eine `id`. Alle Objekte liegen in einer
SQLite-Datenbank, `bewerbung.sqlite` im Datenordner; sie entsteht mit dem ersten
Objekt. Darin steht alles mit Kennung, Status oder Beziehung. Dateien bleibt,
was du als Text schreibst oder was verschickt wird: Fassungen, Bögen,
Leitlinien, Stellentexte und Briefe, dazu der Eingang `confirmed/`, `angaben/`
und `antworten/` sowie `faelle/`.

Es gibt drei Arten. `id` besteht aus Buchstaben, Ziffern, Binde- und
Unterstrich:

| Art | Pflicht | freiwillig |
| --- | --- | --- |
| `quelle` | `typ`, `titel` | `projekt` → projekt, `ordner`, `fundstelle`, `frage`, `zitat`, `gefunden`, `datum`, `commit` |
| `aussage` | `text`, `status` | `typ`, `umfang`, `datum`, `commit`, `projekt` → projekt, `quellen` → Liste aus quelle und projekt, `frueher`, `urteil` |
| `projekt` | siehe [Projektdateien](#projektdateien) | |

Ein Merkmal mit → ist ein **Verweis**: der Text `ART:ID` des anderen Objekts.
`python -m bewerbung zeigen aussage:deploy-kiesel` gibt ein Objekt als YAML aus,
hier ein erfundenes:

```yaml
art: aussage
id: deploy-kiesel
text: Build und Deploy von Kiesel laufen in Python.
status: offen
typ: tatsache
datum: '2026-11-03'
projekt: projekt:kiesel
quellen:
- quelle:empfehlung-kiesel
- projekt:kiesel
```

- `typ` einer Quelle ist `projekt`, `empfehlung`, `aeusserung` oder
  `dokument` (Datei aus einem Ordner ohne Git). Eine Quelle ist keine
  bestätigte Aussage.
- `ordner` einer Quelle ist ein Name aus `[quellen]` in `config.toml`; dann
  ist `fundstelle` `PFAD` oder `PFAD:ZEILEN` in diesem Ordner. `frage` ist die
  Frage, auf die du geantwortet hast. `gefunden` ist der Tag, an dem das Zitat
  zuletzt dort stand, bei einem Git-Repo im Stand `commit`.
- `status` einer Aussage ist `offen`, `bestaetigt` oder `abgelehnt`, ihr
  `typ` `rolle`, `tatsache` oder `zahl`, ihr `umfang` `grundentwurf`,
  `wiederkehrende_rolle` oder `einzelbeispiel`. `urteil` ist dein Urteil mit
  `grund` und `datum`, beide Pflicht; es kommt vom Befehl `urteil`.
  `frueher` ist die Liste ersetzter Wortlaute, der älteste zuerst.
- `datum` und `gefunden` sind Text `JJJJ-MM-TT`, `commit` hat 40 Hexzeichen.

Quellen und Aussagen legt `uebernehmen` an, siehe
[Ablage der Aussagen](#ablage-der-aussagen), Projekte der Befehl `projekte`.
`objekte`, `suchen` und `zeigen` prüfen, finden und zeigen sie, siehe
[Objekte prüfen, suchen und zeigen](bedienung.md#objekte-prüfen-suchen-und-zeigen).
Die KI öffnet die Datenbank nie: Ein Lauf bekommt Kopien unter `eingabe/`.

### Tabellen

Je Art gibt es eine Tabelle mit einer Spalte je Merkmal, je Liste eine Tabelle
`ART_MERKMAL` mit `position` ab 0:

| Tabelle | Inhalt |
| --- | --- |
| `quelle` | Quellen |
| `aussage` | Aussagen; `urteil` steht in `urteil_grund` und `urteil_datum` |
| `aussage_quellen` | je Verweis eine Zeile, `quelle` oder `projekt` gesetzt |
| `aussage_frueher` | ersetzte Wortlaute |
| `projekt` | `id`, `commit` und `date` der Projekte |
| `projekt_passages`, `projekt_parts`, `projekt_packages` | ihre Listen |

Ein Verweis ist ein Fremdschlüssel: Die Spalte heißt wie die Art des Ziels und
enthält nur dessen `id`. Welche Werte erlaubt sind, steht als Bedingung in der
Tabelle, einmal für jedes Programm. Lesen und ändern kannst du auch mit
`sqlite3`; die Verweise prüft es nur, wenn du das zuerst einschaltest:

```sh
sqlite3 DATENORDNER/bewerbung.sqlite
```

```sql
PRAGMA foreign_keys = ON;
SELECT id, text FROM aussage WHERE status = 'offen';
```

Prüfe nach einer Änderung mit `python -m bewerbung objekte`.

Das Schema steht in `bewerbung_ops/object_schema/`, eine nummerierte SQL-Datei je
Stand; die Datenbank trägt ihre Nummer in `user_version`. Eine niedrigere Nummer
hebt der nächste Befehl an, der die Datenbank öffnet, und der Inhalt bleibt. Eine
höhere als die des Pakets lehnt er ab und ändert nichts; aktualisiere dann das
Paket.

## Ablage der Aussagen

`confirmed/`, `angaben/` und `antworten/` sind der **Eingang**: Läufe (auch
ihre Suche in den Quellen), `untersuchen` und `bestaetigen` schreiben dort. Die Objekte `aussage` und
`quelle` in der [Datenbank](#objekte-im-datenordner) sind die **Ablage**: je
Aussage Status, Quellen und dein Urteil.
`python -m bewerbung uebernehmen` legt den Eingang dort ab und ändert ihn nie,
siehe [Aussagen übernehmen und beurteilen](bedienung.md#aussagen-übernehmen-und-beurteilen).
`start` und `revise` tun das vor jeder Bewerbung selbst.

| Eingang | Status | Quelle |
| --- | --- | --- |
| `confirmed/*.yaml` | `bestaetigt` | aus `quelle` und `zitat`, ohne `quelle` eine `aeusserung` mit der Datei als `fundstelle` |
| `angaben/NNNN.yaml` | `abgelehnt`, wenn die Nummer in `angaben/NNNN-antwort.yaml` unter `rejected` steht, sonst `offen` | wie bei `confirmed/` |
| `antworten/*.yaml` | `offen`, auch mit bestätigter Fassung | `aeusserung` mit `frage`, dem Titel der Bewerbung und der Datei |

- In `confirmed/` liegt auch jede zugestimmte Angabe nach einem Einwand an den
  [Vorabfragen](bedienung.md). `quelle` und `zitat` kommen dann vom gewählten
  Kandidaten: aus der bestätigten oder offenen Aussage, sonst Fundstelle und
  Wert dort. `zitat` ist immer Text: Eine Sprachkarte zählt mit ihrem Text in
  der Sprache der Bewerbung (sonst `default`, sonst der erste), Zahl, Ja/Nein,
  Liste und Zuordnung stehen als JSON. Eigener Text und ein Rest nach dem
  Weglassen haben keine Quelle.
- Der Text einer Aussage ist die Fassung (`wording`), wenn es eine gibt, sonst
  der Text oder die Antwort. Derselbe Text aus mehreren Dateien ist eine
  Aussage mit mehreren Quellen; Leerraum zählt nicht. Steht der Text schon in
  einer Aussage, auch unter `frueher`, entsteht keine neue.
- Die `id` einer Aussage ist der Hash ihres ersten Texts, die einer Quelle der
  Hash ihrer Felder ohne `gefunden` und `commit`.
- `projekt` wird ein Verweis, wenn es das Objekt `projekt:NAME` gibt; sonst steht
  der Name im Titel der Quelle.
- Hat `quelle` die Form `/references/ORDNERNAME/PFAD` oder
  `/references/ORDNERNAME/PFAD:ZEILEN` und heißt genau ein Ordner aus
  `[quellen]` so, entstehen `ordner` und `fundstelle`. `typ` ist `projekt` bei
  einem Git-Repo, sonst `dokument`. Jede andere Form, etwa „a.md Zeilen 3-4“,
  bleibt Text in `fundstelle`, mit `typ` `aeusserung`.
- Steht das Zitat in der Datei, kommt `gefunden` mit dem Tag von heute dazu,
  bei einem Git-Repo auch `commit`. Gesucht wird in der ganzen Datei, bei
  einem Git-Repo im Stand HEAD: im Rohtext und in jedem Textwert von JSON, JSONL
  (je Zeile) und YAML. Leerraum und Umbrüche zählen nicht. Ist JSON oder YAML
  nicht lesbar, zählt nur der Rohtext.

### Aussagen in einer Bewerbung

Ein Lauf liest nicht die Ablage, sondern zwei Listen, die der Startbefehl
daraus nach `eingabe/aussagen/` schreibt, auch wenn sie leer sind:

| Datei | Status | Wirkung |
| --- | --- | --- |
| `belegt.yaml` | nur `bestaetigt` | gilt als belegt |
| `offen.yaml` | nur `offen` | nur Vorschlag einer Vorabfrage |

```yaml
- id: 3f1c0a9d5b7e2468
  text: Ich habe den Ablauf Kiesel entworfen.
  status: bestaetigt
  quellen:
  - titel: Fundstelle in kiesel
    fundstelle: docs/ablauf.md:3-4
    zitat: Wir nehmen einen Automaten.
  projekt: kiesel
  umfang: grundentwurf
```

`id`, `text`, `status` und `quellen` sind Pflicht, `quellen` darf leer sein;
je Quelle ist `titel` Pflicht. `projekt` und `umfang` sind freiwillig. Jeder
Text steht einmal. Eine abgelehnte Aussage ist in beiden Dateien ungültig. Ist
eine Datei ungültig oder fehlt `belegt.yaml`, hält der Lauf vor dem ersten
Aufruf der KI. Zeigt ein Verweis in der Datenbank ins Leere, bricht schon der
Startbefehl ab. Enthält ein Zitat den Wortlaut einer
abgelehnten Aussage, fehlt `zitat` hier; Titel und Fundstelle bleiben.

Die Übergaben enthalten den Inhalt beider Dateien nicht, sondern je Datei eine
Zeile mit Pfad und Zeichenzahl, bei `belegt.yaml` auch mit der Anzahl der
Angaben. Die Rollen suchen dort gezielt, siehe
[Bestand als Verweis](rollen.md#rollen-und-kosten). Dasselbe gilt für frühere
Antworten auf Vorabfragen in `eingabe/antworten/`. Beide Bestände bleiben
während des Laufs liegen: Fehlt `belegt.yaml`, der Ordner der Antworten oder
darin ein Eintrag, den der Lauf kennt, hält der Lauf vor dem Aufruf, der darauf
verweist, und nennt den Pfad.

## Projektdateien

`python -m bewerbung projekte` speichert je eigenem Git-Repo ein Objekt der Art
`projekt` in der [Datenbank](#objekte-im-datenordner), siehe
[Eigene Projekte lesen](bedienung.md#eigene-projekte-lesen). Es enthält nur
Text und Pfade des Projekts, keine Aussage über dich. Jeder Lauf bekommt je
Projekt eine Kopie, die **Projektdatei** `eingabe/projekte/NAME.yaml`.
Beispiel (erfunden):

```yaml
art: projekt
id: kiesel
commit: 3f1c0a9d5b7e2468ace013579bdf02468ace1357
date: '2026-11-03'
passages:
- source: README.md:3-4
  section: Kiesel
  text: |-
    Kiesel sortiert Steine nach Größe.
    Build und Deploy laufen in Python.
parts:
- path: build
  language: Python
  files: 4
  source: build/deploy.py
packages:
- build/requirements.txt
```

- `art`: immer `projekt`.
- `id`: der Name aus `[quellen]`, in der Kopie zugleich der Dateiname ohne
  Endung.
- `commit` und `date`: der gelesene Stand HEAD und der Tag dieses Commits
  als Text.
- `passages`: die README aus der Wurzel, ungekürzt, je Absatz oder
  Codeblock ein Eintrag mit genauem Wortlaut. `source` ist `PFAD:ZEILE` oder
  `PFAD:VON-BIS`, `section` die Überschrift darüber oder `null`. Der
  Wortlaut gilt ohne Zeilenendezeichen: CRLF steht als LF im Objekt, die
  Zeilennummern bleiben. Überschriften und Codeblöcke erkennt der Befehl
  nach Markdown. Eine Überschrift mit `#` steht nur in `section`; eine mit
  `===` oder `---` in der Zeile darunter ist dazu ein eigener Eintrag, weil
  sie auch ein Absatz vor einer Trennlinie sein kann. Gibt es mehrere
  README, gilt `README.md` vor `README.rst`, `README.txt` und `README`.
- `parts`: je oberstem Ordner (`.` für die Wurzel) und Sprache die Zahl der
  Dateien und als `source` die erste davon. Die Sprache folgt der
  Dateiendung; unbekannte Endungen zählen nicht.
- `packages`: Pfade der Paketdateien in jedem Ordner: `pyproject.toml`,
  `requirements*.txt`, `package.json`, `composer.json`, `Cargo.toml`,
  `go.mod`, `pom.xml`, `build.gradle` und `Gemfile`.

Symbolische Links und Submodule im Projekt zählen nicht mit. Jedes Feld ist
Pflicht. Ist eine Projektdatei ungültig, fehlt ein Feld, gibt es ein
unbekanntes oder passt `id` nicht zum Dateinamen, hält der Lauf vor dem
ersten Aufruf der KI und nennt Datei und Feldpfad, etwa
`eingabe/projekte/kiesel.yaml: project.commit: 40 Hexzeichen erwartet`, nie
den Wert.

### Projektdatei als Beleg

Eine Textstelle unter `passages` gilt als Beleg: in den Belegen der Auswahl,
bei Änderungen am Lebenslauf und als Fundstelle eines Vorschlags der
Vorabfragen. Der Verweis ist `projekt:NAME:FUNDSTELLE`, also der Verweis
`ART:ID` auf das Projekt und dahinter die `source` der Stelle. Zum
Beispiel oben:

```yaml
beleg: projekt:kiesel:README.md:3-4
wert: Build und Deploy laufen in Python.
```

- `wert` ist ein wörtliches Zitat aus genau dieser Stelle. Ein Teil genügt;
  Leerraum und Zeilenumbrüche zählen nicht. `parts` und `packages` sind kein
  Beleg.
- Fehlt das Projekt oder die Fundstelle oder steht das Zitat dort nicht,
  geht das als Befund mit dem Verweis an den Auswähler zurück.
- Geprüft wird gegen die Kopie unter `eingabe/projekte/`, nicht gegen das
  Repo: Der Beleg gilt für den `commit`, der darin steht. Eine Textstelle mit
  dem Wortlaut einer abgelehnten Aussage fehlt in der Kopie.
- Anders als ein Beleg aus dem Lebenslauf muss ein Projektbeleg nicht in der
  gebauten Fassung stehen. Schreiber und Prüfer sehen Verweis und Zitat unter
  den Belegen.
- Projekttext belegt Technik und Nutzung, nicht deinen Anteil daran.
