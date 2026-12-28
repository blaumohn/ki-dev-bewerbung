# Rollen

Diese Datei beschreibt die Rollen des Ablaufs, ihre Kosten in Aufrufen, die Leser, die Restliste und die Urteilsprobe.
Zurück zum [README](../README.md).

## Rollen und Kosten

Das Profil nennt sieben Rollen, `uebersetzer` davon freiwillig. Jede
sieht nur, was sie braucht;
`auswaehler`, `schreiber` und `korrektor` dazu ihre
[Leitlinien](daten.md#leitlinien).

**Bestand als Verweis.** Bestätigte Angaben und frühere Antworten werden mit
jeder Bewerbung mehr; damit keine Übergabe mitwächst, steht dort je Bestand nur
eine Zeile mit Pfad, Anzahl und Zeichenzahl samt Leseregel. Die Rolle sucht
selbst mit Begriffen der Stelle und ihrer Aufgabe und liest die Treffer ganz:

- Bestätigte Angaben aus der Ablage stehen in
  [`eingabe/aussagen/belegt.yaml`](daten.md#aussagen-in-einer-bewerbung).
  Den Verweis bekommen `auswaehler`, `schreiber`, `pruefer`, `korrektor` und
  `letter_checker`. Im Wortlaut stehen daneben nur die Angaben, die du erst in
  diesem Lauf bestätigst, bei `revise` die übernommenen Antworten und für
  Schreiber und Korrektor ein früherer Wortlaut mit dem Vermerk, ihn nicht zu
  übernehmen.
- Frühere Antworten auf Vorabfragen stehen in `eingabe/antworten/`. Den Verweis
  bekommt nur der `auswaehler` für die Vorabfragen.

Fehlt die Datei, der Ordner oder darin ein Eintrag, den der Lauf kennt, hält der
Lauf vor dem Aufruf und nennt den Pfad. Das Programm prüft Belege und
Fundstellen weiter gegen den ganzen Bestand.

Die Rollen im Einzelnen:

- `auswaehler`: Stelle, die Liste der Lebenslauf-Fassungen und der
  Anschreiben-Bögen und, falls da, der
  [Projektdateien](daten.md#projektdateien) und der [offenen
  Aussagen](daten.md#aussagen-in-einer-bewerbung) mit Pfad und Zeichenzahl,
  der Pfad des Schemas, der Verweis auf die bestätigten Angaben, für die
  Vorabfragen auch der auf die früheren Antworten, dazu Befunde zur letzten
  Auswahl und nach einem Hinweis die letzte Auswahl. Er liest gezielt: die
  gewählte Grundlage ganz, andere Fassungen und Bögen nach eigenem Urteil,
  ohne nach Sprache vorzufiltern. Er liest nur; die Shell (etwa Python und
  `jq` für Listenpositionen) hat er nur im Container, sonst das Lesewerkzeug.
  Seine Belege sind Werte der gebauten Fassung oder wörtliche Zitate aus einer
  [Projektdatei](daten.md#projektdatei-als-beleg) mit Fundstelle. Die Grenze
  von `--max-zeichen` gilt für seine Übergabe, die von den Dateien nur die
  Liste enthält, dazu die Leitlinien. Zur [Abstimmung](bedienung.md) eigener
  Antworten auf die Vorabfragen und gewählter Vorschläge mit Einwand bekommt
  er in frischer Sitzung dazu gebaute Fassung, Belege, bestätigte Angaben,
  entschiedene Punkte und die Fragen mit Vorschlägen und Antworten; er legt je
  Antwort zwei Fassungen mit Absicht und Zitat der Anzeige vor. Ein Einwand
  ist für ihn eine Vorgabe an die Fassung, keine Aussage über dich: Er nennt,
  was der Einwand bemängelt (`criticized`) und wie jede Fassung es behebt
  (`remedy`). Vor den Fassungen ordnet er in eigener frischer Sitzung mit
  denselben Unterlagen, ohne die Leitlinien des Schreibers, jeden Einwand ein
  (`concern_sorts`): Gilt er einer Angabe oder ihrem Beleg, sucht er im Bestand
  des Laufs Kandidaten mit Fundstelle und nennt, was ihm fehlt (`missing`); du
  entscheidest darüber. Hast du eine Angabe
  [abgelöst](bedienung.md), sieht er in der Abstimmung Belege und gebaute
  Fassung ohne den alten Wert und wählt danach erneut aus. Für
  Vorabfragen und Abstimmung bekommt er zu seinen Leitlinien
  die des Schreibers, denn seine Sätze können wörtlich in den Brief gehen.
- `schreiber`: Stelle, gewählten Bogen, Belege und gebaute Fassung,
  nach einem Befund der Ablage oder einem Hinweis (und in einem
  [nur prüfenden](bedienung.md#nur-prüfen-ohne-neuen-entwurf) Lauf) auch den letzten Brief.
  Bei `revise` sehen er und der Auswähler auch die abgelehnten Aussagen, die
  noch in der früheren Bewerbung stehen, als nicht zu übernehmen, er auch in
  seinen Korrekturrunden.
  Er schreibt die erste Näherung und ist als teure Rolle gedacht. Zum
  Brief gibt er die E-Mail an, siehe unten, und nach einem Hinweis in
  `reworded` den neuen Wortlaut [bestätigter
  Antworten](#bestätigter-text-und-hinweise). In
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
  Freigabe. Bestätigst du sie dort nicht und verlangst eine Änderung, bleibt
  sie an der Freigabe, solange ihr Zitat in Anschreiben, E-Mail oder
  Lebenslauf steht, auch wenn der nächste Prüfer sie nicht mehr meldet.
  Bestätigte Angaben gelten ihm als belegt; er liest dieselbe Datei wie der
  Schreiber, also denselben Wortlaut, Status und dieselbe Quelle. Ein Zitat aus einer
  Projektdatei gilt nur für das, was es sagt, nicht für deinen Anteil. Nach einer
  Streichung an der Freigabe sieht er die nicht bestätigten Aussagen mit
  derselben Quelle wie der Mensch und meldet einen Befund, wenn Brief oder
  Belege mehr sagen als der belegte Wert. Hat eine Korrektur einen
  [bestätigten Satz](#bestätigter-text-und-hinweise) geändert, sieht er alten
  und neuen Wortlaut und meldet, was im neuen fehlt.
- `korrektor`: dasselbe wie der Schreiber in einer Korrekturrunde. Er
  übernimmt nach `korrekturrunden` Runden die Befunde des Prüfers (auch
  Floskeln und Streichungen) und darf ein günstiges Modell sein. Alarme der
  Fragenliste und Einwände des HR-Lesers behebt immer der Schreiber.
- `uebersetzer`: nur bei Bedarf und in frischer Sitzung die Texte, die
  der Sprache der Bewerbung fehlen, je mit Verweis und Quelle:
  Sprachkarten der Fassung ohne Text der Sprache und ohne `default`, den
  gewählten Bogen, wenn es zur Sprache keinen gibt, und seine Bausteine.
  Plätze, E-Mail, Belege, Angaben und frühere Briefe übersetzt er nicht.
  Er antwortet mit `{Verweis: Text}`; das Programm nimmt nur die
  gelisteten Verweise an und verlangt dieselben Zahlen und Platzhalter wie
  die Quelle, sonst antwortet er einmal erneut. Prüfer und Freigabe sehen
  Quelle und Übersetzung; der Schreiber schreibt danach in der Sprache der
  Bewerbung und bekommt ohne eigene Leitlinien dieser Sprache die der
  Sprache des übersetzten Bogens. Er darf ein günstiges Modell sein. Die
  Übersetzung gilt nur im Lauf; gespeichert wird sie noch nicht.
  Die Rolle ist freiwillig: Ein Profil ohne `[uebersetzer]` startet
  weiter, und ein Lauf ohne Übersetzung bleibt gleich. Muss ein Lauf
  übersetzen, hält er vor dem Aufruf mit Hinweis auf `[uebersetzer]`.
  Umstieg: den Abschnitt `[uebersetzer]` aus `beispiele/profil.toml` ins
  eigene Profil übernehmen und die Bewerbung neu starten; das Profil
  einer schon angelegten Bewerbung ändert sich nicht. Wer ki-dev direkt
  mit eigenem Profil startet, braucht die Rolle weiter, nur der
  Startbefehl ergänzt einen Platzhalter.
- `letter_checker`: Stelle, gebaute Fassung, bestätigte Angaben, die
  Plätze des Briefs und die Fragenliste, jedes Mal in frischer Sitzung.
  Er liest Brief und Lebenslauf (gebaute Fassung) zusammen aus dem
  Blickwinkel Logik und gesunder Menschenverstand, beantwortet jede Frage
  einzeln mit `yes` oder `no` und zitiert bei `yes` die Stelle wörtlich aus
  einem Platz des Briefs oder aus der gebauten Fassung; er ändert und
  schlägt nichts vor. Er sieht nur `id` und Frage, nicht welche Antwort
  ein Alarm ist. In der Abstimmung prüft er, nur wenn du zu einem Vorschlag
  einen Einwand nennst, vor den Lesungen in eigener frischer Sitzung die
  Fassungen dazu. Er sieht dort nur Frage, Vorschlag, Einwand und Fassungen
  mit Kennung, bei einer Neufrage die Befunde zu seiner letzten Antwort, nicht
  `criticized`, `remedy` und Absicht. Je Fassung urteilt er `clear`,
  `repeats_concern` (sie sagt den Einwand oder seine Verneinung aus) oder
  `keeps_fault` (das Bemängelte steht noch da oder wird nahegelegt), bei einem
  Treffer mit Zitat und Grund.
- `blind_reader`: Stelle, das zusammengesetzte Anschreiben wie an der
  Freigabe und die gebaute Fassung, dazu die offenen Fragen aus
  `bewerbung_ops/blind_questions.yaml`, jedes Mal in frischer Sitzung. Er
  liest wie jemand aus der Personalabteilung ohne Vorwissen (Blickwinkel
  HR-Lesart). Er sieht keine
  Belege, bestätigten Angaben, Hinweise, Befunde oder Antworten der
  Fragenliste. Er soll ein starkes Modell sein, möglichst ein anderes als der
  Schreiber. In der Abstimmung liest er zweimal, je in frischer Sitzung, nur
  die Stelle und die Fassungen mit Kennung (`1a`, `1b`, `2a` …), bei einer
  Neufrage dazu die Befunde zu seiner letzten Antwort. Er sieht dort weder
  Absicht, Zitat der Anzeige, Vorabfrage, deine Antwort, deinen Einwand,
  `criticized`, `remedy` und Fehlendes noch
  die andere Lesung. Mit
  [`rat lesung`](bedienung.md#lesung) liest er ebenso zweimal den fertigen
  Brief einer Bewerbung: nur die Stelle und die Absätze mit Kennung (`A1`,
  `A2` …), in einem eigenen Ablauf (`letter_reading.toml`) mit dem Profil aus
  `bewerbung/advice_kinds/lesung/profile.toml`. Leitlinien bekommt er nie.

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

Ein Alarm führt je Auswahl (`aendern`) und je Hinweis mit `brief_aendern`
**höchstens einmal** zu einer Korrektur: Der Schreiber bekommt den Befund
mit Zitat, auch nach `korrekturrunden` Runden, und ersetzt gezielt Sätze. Der Brief geht danach durch Ablage und Prüfer und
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
die Korrekturrunde beim Schreiber, höchstens `reader_rounds` mal je Auswahl
und je Hinweis mit `brief_aendern`; danach laufen die Kontrollen erneut.
Einen Einwand zur Formulierung (unverständlich, missverständlich, nur
behauptet) behebt der Schreiber mit einer neuen Formulierung aus belegten
Tatsachen. Einen anderen beantwortet er mit einer Tatsache aus Fassung oder
bestätigten Angaben, oder er streicht oder ersetzt einen Satz ohne Gewicht;
die Tatsache, auf die der Einwand zeigt (Dauer, Zeitraum, Lücke), lässt er nie
weg. Eine Ersetzung, nach der eine Jahreszahl (19xx, 20xx) im Brief fehlt,
wendet das Programm in dieser Runde nicht an; sie steht als offener Fund.
In `kept` mit Grund kommt ein Einwand nur, wenn eine Tatsache fehlt oder er
unberechtigt ist. Einen
`weight`-Einwand beantwortet er durch Streichen oder durch einen kürzeren
Satz mit einer belegten Tatsache; besteht die Runde nur aus solchen
Einwänden und wird der Brief durch die Ersetzungen länger, weist das Programm
die Antwort mit Meldung ab. Stehen
alle Einwände in `kept`, gilt die Antwort ohne Ersetzung; für Befunde
anderer Kontrollen gilt `kept` nicht.

**Stolperstellen.** Steht mindestens ein Zitat der Antwort auf `stumbles`
wörtlich im Brief, geht sie als letzter Einwand, gekennzeichnet mit
„(Stolperstellen)“ und mit allen Zitaten aus dem Brief, in dieselbe
Korrekturrunde, auch wenn es sonst keinen offenen Einwand gibt. Zitate nur aus
Lebenslauf oder Stelle lösen nichts aus. Der Schreiber formuliert jede zitierte
Stelle so um, dass ein Laie sie versteht, statt sie nur zu streichen; `kept`
und der Schutz bestätigter Sätze gelten für jedes Zitat wie bei Einwänden. In der
Korrektur ist sie kein offener Fund mehr; ohne freie Runde steht sie an der
Freigabe.

Die Freigabe zeigt die Eindrücke im Abschnitt „Eindruck eines Lesers ohne
Vorwissen“ nach den offenen Funden, mit dem Satz, dass sie keine Befunde
sind; die Antwort auf die Frage `stumbles` steht dort nicht, sondern bei den
offenen Funden, wenn sie an keine Korrektur ging. Die übrigen Eindrücke lösen keine Korrektur aus und zählen keine Runde; was du davon
ändern willst, gibst du mit `brief_aendern` an den Schreiber. Danach (und
nach `aendern`) liest eine frische Sitzung die neue Fassung; die Eindrücke
der früheren sind weg.

### Bestätigter Text und Hinweise

Was du vor dem Schreiben bestätigt hast (eine bestätigte Fassung zu eigenem
Text oder ein gewählter Vorschlag der Vorabfragen), verschwindet nicht ohne
Meldung. Eine freie Antwort ohne bestätigte Fassung ist nur eine Angabe und
zählt hier nicht. Verglichen wird satzweise mit vereinheitlichtem Leerraum:
Ein Zitat trifft einen bestätigten Text, wenn es in ihm steht oder einen
seiner Sätze enthält. Ein Punkt nach einem einzelnen Buchstaben („z. B.“),
einer Zahl mit höchstens zwei Ziffern („1. März“), in einem Wort mit Punkt im Wort („u.a.“) oder nach
einer bekannten Abkürzung („Dr.“) beendet keinen Satz.

- Ebenso geschützt ist jeder ganze Satz des Briefs, der wörtlich, samt
  Satzzeichen, in einem deiner Hinweise steht, auch in einem zur früheren
  Bewerbung (`revise`); die Freigabe vermerkt „aus deinem Hinweis“. Steht er
  dort für sich in Anführungszeichen, zählt das Satzzeichen am Ende nicht. Als
  Anweisung oder Beleg gilt ein übernommener Hinweis nicht.
- Einwände des HR-Lesers und Alarme der Fragenliste zu bestätigtem Text
  gehen wie die übrigen in die Korrektur, mit dem Vermerk „bestätigter Satz:
  nur umformulieren, Aussage behalten“.
- Ein bestätigter Satz behält alle seine Aussagen: Kürzen darf ihn die
  Korrektur nur, wenn keine Tatsache und kein Grund wegfällt, auch nach einem
  `weight`-Einwand. Das prüft kein Programm, sondern der Prüfer in seinem
  nächsten Aufruf: Er sieht den bestätigten und den jetzigen Wortlaut (mehrere
  Änderungen an einem Satz als eine, auch wenn sich später nur ein
  Nachbarsatz ändert) und meldet eine fehlende Aussage als Befund zum Brief. Ohne solche Änderung fehlt der Abschnitt.
- Eine Ersetzung darf einen bestätigten Satz ändern, wenn ein Befund der
  Runde ihn zitiert und der Platz danach nicht weniger Sätze hat. Lässt sie
  nur einen Satz weg, ohne etwas neu zu formulieren, gilt das auch nach
  „usw.“ oder „Nummer 1.“ als Streichung. Sonst
  wendet das Programm sie nicht an; sie steht als offener Fund mit dem
  Vermerk „vom Bewerber bestätigt“. Die übrigen Ersetzungen gelten.
- Der neue Wortlaut tritt im Lauf an die Stelle des alten: Er ist ebenso
  geschützt und gilt nicht als fehlend; auch `revise` übernimmt ihn. Die Dateien unter `antworten/` und
  `confirmed/` behalten den alten.
- Dein jüngstes Wort geht vor: Gibst du nach deinen Antworten einen Hinweis,
  darf der Schreiber auch bestätigte Sätze neu fassen, und dann gilt der neue
  Wortlaut. Der Schreiber nennt ihn in `reworded` (`number` der Antwort und
  `text`); das Programm prüft jeden Satz wörtlich am Brief und vergleicht nicht
  nach Ähnlichkeit. Eine falsche Nummer oder ein fehlender Satz ist ein Befund
  an ihn. Nennt er nichts, bleiben die Sätze der Antwort bestätigt, die noch als
  ganze Sätze im Brief stehen, nicht nur als Teil eines längeren; steht keiner
  mehr da, ist sie nur noch Angabe: Ihre Tatsachen gelten, ihr Wortlaut nicht. Antworten, die du erst nach dem Hinweis gibst,
  bleiben bestätigt.
- Den neuen Wortlaut hat die KI geschrieben: Er ist geschützt, belegt im selben
  Lauf aber nichts. Beleg bleibt der alte.
- Jeder ersetzte bestätigte Wortlaut bleibt in `former_wordings` vermerkt, auch
  einer, den eine Korrektur ersetzte. Schreiber und Korrektor sehen ihn als
  „Früherer Wortlaut, nicht übernehmen“, auch unter den bestätigten Angaben.
  Einen beanstandeten bestätigten Satz bauen sie neu, statt ein Wort zu
  tauschen, und behalten seine Aussagen. Ob sie das befolgen, prüft kein
  Programm.
- Nach einem Hinweis nennt die Freigabe unter „Bestätigte Antworten mit neuem
  Wortlaut“ je geänderter Antwort die Frage, die früheren und den jetzigen
  Wortlaut oder dass sie nur noch Angabe ist.
- Nach `brief_aendern` laufen Fragenliste und HR-Leser wie sonst, auch mit
  Korrektur. Bis zur nächsten Auswahl darf eine solche Runde aber jeden Satz
  nur umformulieren oder kürzen: Eine Ersetzung, die einen Satz ersatzlos
  streicht, gilt nicht und steht als offener Fund.
- Die Freigabe nennt oben unter „Von der Korrektur geänderte Sätze“ jede
  angewandte Ersetzung jeder Korrekturrunde: alter Wortlaut, neuer Wortlaut
  und Befund, mehrere an einem Satz als eine. Zitiert kein Befund den Satz,
  stehen alle Befunde der Runde da. Änderungen an geschützten Sätzen bleiben
  dort bis zum Ende des Laufs, die übrigen, bis eine neue Auswahl oder ein
  neuer Hinweis einen neuen Brief verlangt.
- Ebenfalls vor allen Funden nennt die Freigabe jeden bestätigten Text, der nicht
  wörtlich im Anschreiben steht, mit Frage und Wortlaut („Bestätigte Texte,
  die nicht im Brief stehen“); stehen alle drin, fehlt der Abschnitt.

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
4. die Antwort auf die Frage `stumbles` mit allen Zitaten, wenn sie an keine
   Korrektur ging,
5. Einwände mit `decided`, mit dem Zusatz „schon entschieden: ID“; sie lösen
   keine Korrektur aus.

Funde früherer Lesungen (übrige Alarme, offene Einwände, die an keine
Korrektur gingen, ebenso `stumbles`, Einwände mit `decided`) sammelt der Lauf, bis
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

`ausgabe/restliste.yaml` nennt jeden offenen Fund mit `state: open`,
jeden früheren Fund mit geändertem Zitat mit `state: text_changed`
und jeden Befund von Prüfer (auch die Streichungen bei `freigeben`),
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
Schreiber die beanstandeten Sätze, danach bei Befunden des Prüfers, Floskeln
und Streichungen der Korrektor; Alarme und Einwände der Leser zählen mit, gehen aber immer an den
Schreiber. Jede neue Auswahl beginnt wieder bei 0. Das Programm ersetzt nur die Sätze aus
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
- die Einordnung der Einwände: 1 je Lauf mit mindestens einem Einwand
  (Auswähler), bei unpassender Antwort oder ungültiger Fundstelle 2;
- die Suche in den Quellen: 0 in diesem Lauf. Je Vorschlag ohne Kandidaten aus
  dem Bestand ist sie ein eigener Lauf von `investigate` mit eigener Grenze
  (`[limits]` in `bewerbung/investigate_profile.toml`, dort `max_agent_calls`
  6); ohne `[quellen]` entfällt sie;
- die Abstimmung: 3 je Lauf mit eigenem Text oder Einwand zu einer Vorabfrage
  (Auswähler, zweimal Leser ohne Vorwissen), mit mindestens einem Einwand 1
  mehr (Brief-Leser), nach einem Treffer der Einwandprüfung einmal 2 mehr
  (Auswähler, Brief-Leser), jede Neufrage nach einer unbrauchbaren Antwort,
  auch der Einwandprüfung, 1; nach einer abgelösten Angabe 1 mehr (erneute
  Auswahl vor dem Brief); ohne eigenen Text und ohne Einwand 0;
- jede Korrekturrunde des Prüfers: 2 (Schreiber oder Korrektor, Prüfer);
  die beiden Leser ruft erst die Prüfung ohne Befund;
- ein Alarm der Fragenliste: eine Korrektur, also 3 mehr (Schreiber,
  Prüfer, zweiter Aufruf des Brief-Lesers); der Leser ohne
  Vorwissen liest erst danach, einmal; danach keine weitere Korrektur, je
  Auswahl und je Hinweis mit `brief_aendern` höchstens diese eine;
- offene Einwände und Stolperstellen des Lesers ohne Vorwissen: je Korrektur 4 mehr
  (Schreiber, Prüfer, Brief-Leser, Leser), je Auswahl und je Hinweis mit
  `brief_aendern` höchstens `reader_rounds` Korrekturen;
- jeder Befund zur Auswahl: 3 (Auswahl, Schreiber, Prüfer);
- jeder Hinweis mit `aendern`: wieder 5, dazu seine Korrekturrunden;
- jeder Hinweis mit `brief_aendern`: 4 (Schreiber, Prüfer, Brief-Leser,
  Leser ohne Vorwissen), dazu seine Korrekturrunden;
- die Neufrage nach einer abgewiesenen Antwort des Lesers ohne Vorwissen: 1,
  je Durchgang höchstens einmal;
- unbelegte Aussagen: 0, erst Streichungen bei `freigeben` kosten die
  Aufrufe der Rolle, an die sie gehen, und die der Kontrollen danach;
  steht das Zitat in genau einer Aussage der Belege, sind es ohne neuen
  Fund 4 (Korrektor, Prüfer, Brief-Leser, Leser ohne Vorwissen), steht es
  dabei nicht im Brief 3 (ohne Korrektor), ohne Anschreiben 1 (Prüfer);
  sonst bei einer Aussage der Belege oder des Lebenslaufs ein ganzer
  Durchgang ab der Auswahl, bei einer im Brief 4 (Schreiber oder Korrektor
  und die drei Kontrollen);
- jede Frage des Schreibers: 1 zusätzlicher Aufruf des Schreibers, denn
  der Aufruf mit den Fragen liefert keinen Brief und er schreibt danach
  erneut; mehrere Fragen in einer Antwort kosten zusammen nur 1, die
  Zählung und die Ablage der Antwort 0; ein Befund zur Höchstzahl kostet
  ebenfalls 1;
- jeder Befund der Ablage und jeder Ersetzungsfehler: 1 für die Rolle,
  die nachbessert.

Ein Lauf mit einer Korrekturrunde des Prüfers, einer des Lesers und einem
Hinweis braucht also 5 + 1 + 2 + 4 + 5 = 17 Aufrufe, mit Abstimmung 20
(mit Einwand samt Einordnung 22, nach einem Treffer 24, nach einer abgelösten
Angabe je 1 mehr).
`beispiele/profil.toml` setzt 19 und lässt so Reserve für zwei
Fehlschläge, etwa einen Ersetzungsfehler und einen Befund der Ablage;
Einordnung und Abstimmung sind darin nicht enthalten.
Der Schreiber ist teuer und wird selten gerufen; wer mehr Korrekturrunden
zulässt, braucht eine höhere Grenze.

Ein echter Lauf mit dem erfundenen Fall (siehe
[Beispiel-Lauf](beispiel-lauf.md)) brauchte 13 Aufrufe und 2,63 USD: 5 für
die Runde ohne Befund, 1 für die Vorabfragen, 3 für die Korrektur nach einem
Alarm des Brief-Lesers und 4 für die Korrektur nach einem Einwand des Lesers
ohne Vorwissen. Die Freigabe nannte keine unbelegte Aussage; eine Streichung
fiel nicht an.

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
