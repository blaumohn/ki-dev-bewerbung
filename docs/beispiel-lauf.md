# Beispiel-Lauf

Diese Datei zeigt einen echten Lauf mit Modell: jeden Halt in der Reihenfolge,
in der er geschah, mit Befehl und gekürztem Auszug. Zurück zum
[README](../README.md).

Der Verwalter fuhr den Lauf am 22.12.2026 mit dem erfundenen Fall
`beispiele/fall` (Stelle `beispiele/fall/stelle.md`). Die Zitate unten sind
wörtlich aus der Aufzeichnung; `…` steht für Gekürztes, Pfade vor
dem Repo-Ordner sind durch `…/` ersetzt.

Der Bogen `beispiele/fall/anschreiben.md` wurde nach dem Lauf geändert
(bewerbung-wml.106): Der Satz „Meinen Lebenslauf finden Sie in der Anlage.“
steht dort jetzt nach `{{frei.erfahrung}}` statt zwischen den Plätzen
`{{frei.bezug}}` und `{{frei.erfahrung}}`. Die Aufzeichnung unten zeigt den
Bogen, wie er im Lauf war.

Auch die Antwortform an der Freigabe hat sich nach dem Lauf geändert
(bewerbung-wml.109): Heute beantwortet `freigeben` jede unbelegte Aussage
ausdrücklich, mit `confirmed` für bestätigt und `rejected` für nicht
bestätigt; `{"event": "freigeben", "confirmed": []}` allein ist bei offenen
Aussagen unklar und streicht nichts. Die Freigabe nennt zu jeder Aussage
ihre Quelle. Die Aufzeichnung unten zeigt die Antwort und die Freigabe, wie
sie im Lauf waren; heute hieße die Streichung
`{"event": "freigeben", "confirmed": [], "rejected": [1, 2, 3]}`.

## Modelle und Kosten

Die Rollen liefen mit diesem Profil (nach `beispiele/profil.toml`, mit
Aufrufgrenze 20 statt 19):

| Rolle | Modell | Aufwand |
|---|---|---|
| `auswaehler`, `schreiber` | `claude-fable-5-2` | `medium` |
| `pruefer`, `blind_reader` | `claude-opus-5-5` | `medium` |
| `korrektor`, `letter_checker` | `claude-sonnet-5-5` | `low` |

Gezählt nach jedem Halt (Feld `usage` der Ausgabe):

| Halt | Aufrufe | Kosten |
|---|---|---|
| Vorabfragen | 2 | 1,05 USD |
| erste Freigabe | 12 | 2,58 USD |
| Stopp an der Aufrufgrenze 20 | 20 | 3,46 USD |
| zweite Freigabe | 24 | 3,77 USD |
| Ende | 24 | 3,77 USD |

## Zustandsfolge

Die Zustände des Laufs, in dieser Reihenfolge (jeder Eintrag ist ein Zustand,
den der Ablauf durchlief; Wiederholungen sind Runden):

1. Durchgang bis zu den Vorabfragen: `einlesen`, `auswahl`, `auswahl_ablage`,
   `question_gate`, `pre_questions`, `suggestion_check`, `pre_question`.
2. Nach der Antwort bis zur ersten Freigabe (Zwischenzustände ohne Aufruf
   gekürzt): `pre_answering`, `brief`, `pruefung`, `ueberarbeitung`
   (Korrektur des Prüfers), `pruefung`, `letter_check`, `blind_read`,
   `nachbesserung` (nach Einwand des Lesers), `pruefung`, `letter_check`,
   `blind_read`, `open_findings`, `freigabe`.
3. `freigeben` mit `confirmed: []` führt über `release` mit `zur_auswahl`
   zurück zu `auswahl`: ein neuer Durchgang ab der Auswahl, ohne neue
   Vorabfragen (`question_gate --skip_questions--> brief`).
4. Dieser Durchgang hielt in `nachbesserung` an der Aufrufgrenze 20, lief mit
   Grenze 28 weiter bis `freigabe`, und die zweite `freigeben` beendete
   den Lauf (`status` `finished`).

## 1. Start

```sh
python -m bewerbung start beispiele/fall/stelle.md
```

Ausgabe, gekürzt:

```text
Config: …/config.toml (fehlt)
Ohne config.toml gilt der Beispielordner.
Datenordner: …/beispiele/fall
Bewerbung: 0001 Bewerbung 0001
Arbeitsordner: …/beispiele/fall/bewerbungen/0001
```

Der Lauf hielt in `pre_question`, nach 2 Aufrufen und 1,05 USD:

```text
  "status": "awaiting_input",
  "state": "pre_question",
    "calls": 2,
    "tokens": 57997,
    "cost_usd": 1.0496072,
```

## 2. Vorabfragen

Der Halt legte `vorabfragen.input.md` ab: drei Fragen mit je drei
Vorschlägen aus den Lebenslauf-Daten, jeder mit Fundstelle. Auszug der
ersten Frage:

```text
Frage 1 (motivation):

    Warum die Beispielwerk GmbH und die Tourenplanung für Lastenräder? Die Daten enthalten dazu noch keine frühere Antwort. Was zieht dich wirklich dorthin: das Fahrrad, der Standort oder die fachliche Aufgabe?

Vorschlag 1:

    Ich fahre selbst viel Rad und möchte meine Arbeit einem Produkt widmen, das Lastenräder im Alltag voranbringt.

Fundstelle: lebenslauf:interessen.0

        Radfahren

Vorschlag 2:

    Ich lebe und arbeite seit Jahren in Musterstadt und möchte an einem Dienst mitwirken, dessen Wirkung ich auf den Straßen meiner Stadt sehe.

Fundstelle: lebenslauf:berufserfahrung.0.stellen.0.ort

        Musterstadt

Vorschlag 3:

    Ich entwickle seit Jahren Webdienste in Python und suche dafür eine Aufgabe mit einem greifbaren fachlichen Kern wie der Planung von Touren.

Fundstelle: lebenslauf:berufserfahrung.0.stellen.0.punkte.0.text

        Webdienste in Python entwickelt
```

Die beiden anderen Fragen:

```text
Frage 2 (evidence):

    Welcher Beleg aus der Zeit bei der Nordlicht Software AG soll den Brief tragen? Es passen mehrere: die eingeführten Tests, die beschleunigten Datenbankabfragen oder die Python-Entwicklung insgesamt. Und: Der Zeitraum endet 2026. Bist du dort noch tätig?

Frage 3 (objection):

    Die Stelle verlangt, die Auslieferung zu pflegen. Dein Lebenslauf nennt Tests, aber keine Auslieferung. Das ist der stärkste Einwand eines HR-Lesers, neben dem Wechsel nach fünf Jahren bei einem Arbeitgeber. Wie soll der Brief damit umgehen?
```

Gewählt wurden bei Frage 1 der Vorschlag 3, bei Frage 2 der Vorschlag 1
(„Ich habe bei der Nordlicht Software AG automatische Tests eingeführt, und das
soll im Brief vorn stehen.“) und bei Frage 3 der Vorschlag 1 („Ich habe
automatische Tests eingeführt und nenne das als Grundlage, auf der ich mich in
die Auslieferung einarbeite, ohne mehr zu behaupten.“):

```sh
ki-dev -f bewerbung.toml resume 0001 --answer '{"event": "answered", "answers": [{"number": 1, "suggestion": 3}, {"number": 2, "suggestion": 1}, {"number": 3, "suggestion": 1}]}' --runs-dir beispiele/fall/laeufe
```

Ausgabe, gekürzt:

```text
  "status": "awaiting_input",
  "state": "freigabe",
    "calls": 12,
    "tokens": 214849,
    "cost_usd": 2.5827473,
```

Bis hierher gingen 12 Aufrufe: je einer für Auswahl und Vorabfragen, dann
Schreiber, Prüfer, die Korrektur des Prüfers mit neuer Prüfung, Brief-Leser,
Leser ohne Vorwissen und die Nachbesserung nach dem Einwand des Lesers
mit neuer Prüfung und beiden Lesern.

## 3. Erste Freigabe

Der Halt in `freigabe` legte eine Eingabedatei ab. Sie nennt zuerst drei
unbelegte Aussagen, alle zu „im Team“; der Lebenslauf sagt nur „Automatische
Tests eingeführt“:

```text
## Unbelegte Aussagen

Der Prüfer hat Angaben über dich gefunden, die weder die Lebenslauf-Daten
noch die Belege tragen. Stimmt eine, nenne ihre Nummer in confirmed, etwa
{"event": "freigeben", "confirmed": [1, 3]}. Bei freigeben ist confirmed
Pflicht; [] bestätigt nichts.

ACHTUNG: Nennst du bei freigeben nicht alle Nummern, endet der Lauf noch
nicht: Die nicht genannten Aussagen werden gestrichen, Programm und KI
prüfen neu, und der Lauf hält wieder hier.

Bei aendern und brief_aendern ist confirmed freiwillig: Genannte Nummern
gelten als bestätigt, die übrigen bleiben offen, ohne Streichung. Bestätigte
Angaben gelten als belegt, und das Paket legt sie im Datenordner unter
confirmed/ ab. Jede Nummer ist eine ganze Zahl ab 1 und steht höchstens
einmal.

1. Belege oder Lebenslauf:

    Automatische Tests im Team eingeführt.

2. Anschreiben oder E-Mail:

    Bei der Nordlicht Software AG habe ich automatische Tests im Team eingeführt

3. Anschreiben oder E-Mail:

    habe dort automatische Tests im Team eingeführt
```

Darunter standen elf offene Funde der prüfenden Rollen und der Eindruck
eines Lesers ohne Vorwissen. Auszug der Funde:

```text
## Offene Funde

Fund 1:
    Die Person hat keine Erfahrung mit der Auslieferung, die zu den Aufgaben der Stelle gehört. Sie will sich erst einarbeiten.
    Zitat: Auf den eingeführten Tests baue ich auf, wenn ich mich in die Auslieferung einarbeite.

Fund 3:
    Im Anschreiben arbeitet die Person noch bei Nordlicht, im Lebenslauf endet der Zeitraum 2026. Ob sie noch dort beschäftigt ist, bleibt unklar.
    Zitat: die ich dort seit 2021 entwickle

Fund 4:
    Der Satz sagt nichts über die Person und unterbricht mitten im Text den Gedankengang.
    Zitat: Meinen Lebenslauf finden Sie in der Anlage.
```

Auszug des Lesers ohne Vorwissen:

```text
- invite: Würdest du einladen? Was spricht dafür, was dagegen?

    Ja, ich würde einladen. Dafür sprechen rund fünf Jahre Python-Webdienste, eigene Einführung von Tests, SQL-Erfahrung seit dem Werkstudium und Deutsch als Muttersprache. Dagegen sprechen die fehlende Erfahrung mit der Auslieferung und ein sehr knapper Lebenslauf ohne Angaben zu Umfang, Werkzeugen oder Ergebnissen.
```

## 4. Freigeben, nichts bestätigt

Der Mensch bestätigte keine der drei Aussagen:

```sh
ki-dev -f bewerbung.toml resume 0001 --answer '{"event": "freigeben", "confirmed": []}' --runs-dir beispiele/fall/laeufe
```

Die Aussagen wurden gestrichen, und der Lauf begann einen neuen
Durchgang ab der Auswahl (siehe Zustandsfolge). Er hielt nach 8 weiteren
Aufrufen, ohne Freigabe:

```text
  "status": "stopped",
  "state": "nachbesserung",
  "reason": "Aufrufgrenze erreicht: 20",
    "calls": 20,
    "tokens": 287983,
    "cost_usd": 3.4622224999999998,
```

## 5. Fortsetzung mit Grenze 28

Das Profil dieser Bewerbung bekam die höhere Grenze, danach lief der Lauf
weiter:

```sh
ki-dev -f bewerbung.toml resume 0001 --profile 0001-28.toml --runs-dir beispiele/fall/laeufe
```

Ausgabe, gekürzt:

```text
limits.run.max_agent_calls 20 → 28
  "status": "awaiting_input",
  "state": "freigabe",
    "calls": 24,
    "tokens": 326492,
    "cost_usd": 3.7732026999999997,
```

Der neue Durchgang kostete zusammen 12 Aufrufe (24 minus 12).

## 6. Zweite Freigabe

Die Eingabedatei dieses Halts hat keinen Abschnitt „Unbelegte Aussagen“
mehr; es stehen zehn offene Funde darin. Auszug:

```text
Fund 2:
    Die Person hat bei der Auslieferung keine Erfahrung, obwohl die Stelle sie als Aufgabe nennt. Sie will sich erst einarbeiten.
    Zitat: Auf den eingeführten Tests baue ich auf, wenn ich mich in die Auslieferung einarbeite.

Fund 5:
    Erfahrung mit der Auslieferung fehlt, obwohl sie zu den Aufgaben gehört. Die Person will sich erst einarbeiten. Grund: Erfahrung mit der Auslieferung gibt es nicht. Der Mensch hat bestätigt, die Tests nur als Grundlage für die Einarbeitung zu nennen, ohne mehr zu behaupten. Ein belegter Satz dazu ist nicht möglich.
    Zitat: Auf den eingeführten Tests baue ich auf, wenn ich mich in die Auslieferung einarbeite.
```

Der Mensch gab frei:

```sh
ki-dev -f bewerbung.toml resume 0001 --answer '{"event": "freigeben"}' --runs-dir beispiele/fall/laeufe
```

```text
  "status": "finished",
  "state": "finished",
    "calls": 24,
    "tokens": 326492,
    "cost_usd": 3.7732026999999997,
```

## Ergebnis: Anschreiben und E-Mail

`ausgabe/anschreiben.md` des Endstands:

```text
{{kontakt.name}}
{{kontakt.ort}}
{{kontakt.email}}
{{kontakt.telefon}}

# Bewerbung: Softwareentwicklung (w/m/d)

Guten Tag,

ich bewerbe mich für Ihr Planungsteam. Automatische Tests habe ich bei der Nordlicht Software AG eingeführt, wo ich von 2021 bis 2026 Webdienste in Python entwickelt habe.

Meinen Lebenslauf finden Sie in der Anlage.

Bei Nordlicht habe ich außerdem Datenbankabfragen beschleunigt; schon im früheren Werkstudium bei der Datenhof eG habe ich Berichte mit SQL erstellt. Auf den eingeführten Tests baue ich auf, wenn ich mich in die Auslieferung einarbeite.

Zu Ihnen zieht mich die Aufgabe selbst: Für meine Arbeit an Webdiensten in Python suche ich einen greifbaren fachlichen Kern, wie ihn die Planung von Touren bietet.

Über eine Einladung zu einem Gespräch freue ich mich.

Mit freundlichen Grüßen
{{kontakt.name}}
```

`ausgabe/email.md`:

```text
An: 
Betreff: Bewerbung: Softwareentwicklung (w/m/d)

Guten Tag,

ich bewerbe mich für Ihr Planungsteam. Bei der Nordlicht Software AG habe ich von 2021 bis 2026 Webdienste in Python entwickelt und dort automatische Tests eingeführt. Anschreiben und Lebenslauf finden Sie in der Anlage. Über eine Einladung zu einem Gespräch freue ich mich.

Mit freundlichen Grüßen
{{kontakt.name}}
```

Die Plätze `{{kontakt.…}}` setzt erst das Skript
[Kontaktdaten einsetzen](kontaktdaten.md#kontaktdaten-einsetzen) ein. Die
Funde des Prüfers und der Leser sind nicht geprüft; was davon stimmt, ändert der
Mensch mit `brief_aendern`.
