# Beispiel-Lauf

Diese Datei zeigt einen echten Lauf mit Modell: jeden Halt in der Reihenfolge,
in der er geschah, mit Befehl und gekürztem Auszug. Zurück zum
[README](../README.md).

Der Lauf nutzte den erfundenen Fall `beispiele/fall` (Stelle
`beispiele/fall/stelle.md`) ohne eigene `config.toml`. Die Zitate unten sind
wörtlich aus der Aufzeichnung; `…` und `[…]` stehen für Gekürztes, Pfade vor
dem Repo-Ordner sind durch `…/` ersetzt.

## Modelle und Kosten

Die Rollen liefen mit diesem Profil (nach `beispiele/profil.toml`, mit
Aufrufgrenze 20 statt 19 und Kostengrenze 10 USD):

| Rolle | Modell | Aufwand |
|---|---|---|
| `auswaehler`, `schreiber` | `claude-fable-5-2` | `medium` |
| `pruefer`, `blind_reader` | `claude-opus-5-5` | `medium` |
| `korrektor`, `letter_checker` | `claude-sonnet-5-5` | `low` |

Der Lauf brauchte keine Übersetzung; die freiwillige Rolle `uebersetzer`
fehlt darum in der Tabelle (Umstieg unter
[Rollen und Kosten](rollen.md#rollen-und-kosten)).

Gezählt nach jedem Halt (Feld `usage` der Ausgabe):

| Halt | Aufrufe | Kosten |
|---|---|---|
| Vorabfragen | 2 | 1,04 USD |
| Freigabe | 13 | 2,63 USD |
| Ende | 13 | 2,63 USD |

Die 13 Aufrufe entsprechen der Rechnung unter
[Rollen und Kosten](rollen.md#rollen-und-kosten): 5 für eine Runde ohne
Befund, 1 für die Vorabfragen, 3 für eine Korrektur nach einem Alarm des
Brief-Lesers und 4 für eine Korrektur nach einem Einwand des Lesers ohne
Vorwissen.

## Zustandsfolge

Die Zustände des Laufs, in dieser Reihenfolge (Zwischenzustände ohne Aufruf
gekürzt; Wiederholungen sind Runden):

1. Bis zu den Vorabfragen: `einlesen`, `auswahl`, `auswahl_ablage`,
   `question_gate`, `pre_questions`, `suggestion_check`, `pre_question`.
2. Nach der Antwort bis zur Freigabe: `pre_answering`, `brief`, `pruefung`,
   `letter_check`, `ueberarbeitung` (Schreiber, nach Alarm des Brief-Lesers),
   `pruefung`, `letter_check`, `blind_read`, `nachbesserung` (Korrektor, nach
   Einwand des Lesers ohne Vorwissen), `pruefung`, `letter_check`,
   `blind_read`, `open_findings`, `freigabe`. Den Einwand behebt inzwischen
   der Schreiber (`ueberarbeitung`), siehe [Rollen](rollen.md#rollen-und-kosten).
3. `freigeben` führt über `release` zum Ende (`status` `finished`).

Der Prüfer meldete in allen drei Prüfungen keinen Befund (`auswertung --ok`).

## 1. Start

```sh
python -m bewerbung start beispiele/fall/stelle.md
```

Ausgabe, gekürzt:

```text
Config: …/config/ki-dev-bewerbung/config.toml (fehlt)
Ohne config.toml gilt der Beispielordner.
Datenordner: …/ki-dev-bewerbung/beispiele/fall
Bewerbung: 0001 Bewerbung 0001
Arbeitsordner: …/ki-dev-bewerbung/beispiele/fall/bewerbungen/0001
Vorabfragen beantworten: … -f …/ki-dev-bewerbung/bewerbung.toml resume 0001 --answer '{"event": "answered", "answers": [{"number": 1, "suggestion": 1}]}' --runs-dir …/ki-dev-bewerbung/beispiele/fall/laeufe
Fortsetzen: … -f …/ki-dev-bewerbung/bewerbung.toml resume 0001 --answer '{"event": "freigeben"}' --runs-dir …/ki-dev-bewerbung/beispiele/fall/laeufe
Mit unbelegten Aussagen: … -f …/ki-dev-bewerbung/bewerbung.toml resume 0001 --answer '{"event": "freigeben", "confirmed": [], "rejected": []}' --runs-dir …/ki-dev-bewerbung/beispiele/fall/laeufe
```

Der Lauf hielt in `pre_question`, nach 2 Aufrufen und 1,04 USD:

```text
  "status": "awaiting_input",
  "state": "pre_question",
    "calls": 2,
    "tokens": 57189,
    "cost_usd": 1.0404806,
```

## 2. Vorabfragen

Der Halt legte `vorabfragen.input.md` ab: drei Fragen mit je drei
Vorschlägen aus den Lebenslauf-Daten, jeder mit Fundstelle. Auszug, je Frage
der gewählte Vorschlag:

```text
Frage 1 (motivation):

    Lastenräder und Tourenplanung: Was zieht Sie gerade zur Beispielwerk GmbH und in das Planungsteam? Das Rad, der Ort oder die Arbeit am Python-Dienst? Ihre Daten enthalten dazu noch keine frühere Antwort.

[…]

Vorschlag 3:

    Ich arbeite seit Jahren in Musterstadt und möchte an einem Dienst mitbauen, der den Lieferverkehr in meiner eigenen Stadt verändert.

Fundstelle: lebenslauf:berufserfahrung.0.stellen.0.ort

        Musterstadt

Frage 2 (evidence):

    Drei Belege aus der Zeit bei der Nordlicht Software AG passen zur Stelle. Welcher soll den Brief tragen: die Python-Webdienste, die eingeführten Tests oder die beschleunigten Datenbankabfragen?

Vorschlag 1:

    Ich habe bei der Nordlicht Software AG automatische Tests eingeführt und stelle das in den Mittelpunkt.

Fundstelle: lebenslauf:berufserfahrung.0.stellen.0.punkte.1.text

        Automatische Tests eingeführt

[…]

Frage 3 (objection):

    Die Stelle verlangt, auch die Auslieferung zu pflegen. Ihr Lebenslauf belegt Tests, aber keine Auslieferung. Wie soll der Brief damit umgehen: offen ansprechen, über die Tests abdecken oder weglassen?

Vorschlag 1:

    Ich habe automatische Tests eingeführt und sage offen, dass ich die Pflege der Auslieferung darauf aufbauend übernehmen möchte.

Fundstelle: lebenslauf:berufserfahrung.0.stellen.0.punkte.1.text

        Automatische Tests eingeführt
```

Die Antwort wählte zu Frage 1 den Vorschlag 3, zu den Fragen 2 und 3 je den
Vorschlag 1:

```sh
ki-dev -f bewerbung.toml resume 0001 \
  --answer '{"event": "answered", "answers": [{"number": 1, "suggestion": 3}, {"number": 2, "suggestion": 1}, {"number": 3, "suggestion": 1}]}' \
  --runs-dir beispiele/fall/laeufe
```

Das Paket legte die drei Antworten im Datenordner unter
`antworten/0001.yaml` ab. Der Lauf hielt danach in `freigabe`, nach 13
Aufrufen und 2,63 USD:

```text
  "status": "awaiting_input",
  "state": "freigabe",
    "calls": 13,
    "tokens": 224774,
    "cost_usd": 2.6291651,
```

## 3. Freigabe

Der Halt in `freigabe` legte eine Eingabedatei ab. Sie nennt keine unbelegte
Aussage, eine Änderung am Lebenslauf und neun offene Funde. Auszug:

```text
## Änderungen am Lebenslauf für diese Stelle

1. lebenslauf:kenntnisse.0.tags

    vorher: (neuer Eintrag)
    nachher: SQL
    Beleg lebenslauf:berufserfahrung.1.stellen.0.punkte.0.text: Berichte mit SQL erstellt
Das Anschreiben ist aus dem Bogen anschreiben gebaut.
Die E-Mail liegt in ausgabe/email.md.

## Offene Funde

[…]

Fund 1:
    Die Person hat keine Erfahrung mit der Auslieferung belegt, obwohl ihre Pflege eine der beiden Aufgaben der Stelle ist. Sie äußert nur den Wunsch, sie zu übernehmen.
    Zitat: Darauf aufbauend möchte ich bei Ihnen auch die Pflege der Auslieferung übernehmen.

Fund 2:
    Der Einleitungssatz wiederholt nur die Stellenbezeichnung aus der Anzeige und sagt nichts über die Person.
    Zitat: ich bewerbe mich bei Ihnen auf die Stelle Softwareentwicklung (w/m/d) im Planungsteam.

[…]

Fund 8:
    Beantworte die offene Frage im Brief, nur mit dem, was Lebenslauf oder bestätigte Angaben tragen; erfinde keinen Grund. Fundstelle im Lebenslauf: „zeitraum: 2021–2026“ (ändere den Brief, nicht den Lebenslauf) (aus einer früheren Lesung)
    Zitat: zeitraum: 2021–2026

[…]

## Eindruck eines Lesers ohne Vorwissen

[…]

- invite: Würdest du einladen? Was spricht dafür, was dagegen?

    Ja, ich würde einladen. Dafür sprechen rund fünf Jahre Python-Webdienste, eingeführte automatische Tests, SQL-Erfahrung seit dem Werkstudium, Deutsch als Muttersprache und eine glaubhafte Bindung an Musterstadt. Dagegen spricht nur, dass die Erfahrung mit der Auslieferung offenbleibt und das Anschreiben zu Planung oder Touren nichts Konkretes sagt.
```

Die Funde 4 bis 6 sind Einwände, die die Korrektur mit Grund stehen ließ;
Fund 8 und Fund 9 stammen aus einer früheren Lesung.

## 4. Freigeben

Ohne unbelegte Aussage braucht `freigeben` weder `confirmed` noch
`rejected`; die Antwort ist der Befehl hinter `Fortsetzen:`:

```sh
ki-dev -f bewerbung.toml resume 0001 \
  --answer '{"event": "freigeben"}' \
  --runs-dir beispiele/fall/laeufe
```

Der Lauf endete ohne weiteren Aufruf:

```text
  "status": "finished",
  "state": "finished",
    "calls": 13,
    "tokens": 224774,
    "cost_usd": 2.6291651,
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

ich bewerbe mich bei Ihnen auf die Stelle Softwareentwicklung (w/m/d) im Planungsteam.

Bei der Nordlicht Software AG habe ich automatische Tests im Team eingeführt, und zwar an den Webdiensten, die ich dort über mehrere Jahre in Python entwickelt habe.  Darauf aufbauend möchte ich bei Ihnen auch die Pflege der Auslieferung übernehmen.

Mit SQL arbeite ich seit meinem früheren Werkstudium bei der Datenhof eG, wo ich Berichte damit erstellt habe; bei Nordlicht habe ich später Datenbankabfragen beschleunigt. Zur Beispielwerk GmbH zieht mich der Ort: Ich arbeite seit Jahren in Musterstadt und möchte an einem Dienst mitbauen, der den Lieferverkehr in meiner eigenen Stadt verändert.

Meinen Lebenslauf finden Sie in der Anlage.

Über eine Einladung zu einem Gespräch freue ich mich.

Mit freundlichen Grüßen
{{kontakt.name}}
```

`ausgabe/email.md`:

```text
An:
Betreff: Bewerbung: Softwareentwicklung (w/m/d)

Guten Tag,

ich bewerbe mich bei Ihnen auf die Stelle Softwareentwicklung (w/m/d) im Planungsteam. Bei der Nordlicht Software AG habe ich über mehrere Jahre Webdienste in Python entwickelt und dort automatische Tests im Team eingeführt. Anschreiben und Lebenslauf finden Sie in der Anlage. Über eine Einladung zu einem Gespräch freue ich mich.

Mit freundlichen Grüßen
{{kontakt.name}}
```

Die Plätze `{{kontakt.…}}` setzt erst das Skript
[Kontaktdaten einsetzen](kontaktdaten.md#kontaktdaten-einsetzen) ein. Die
Funde des Prüfers und der Leser sind nicht geprüft; was davon stimmt, ändert der
Mensch mit `brief_aendern`.
