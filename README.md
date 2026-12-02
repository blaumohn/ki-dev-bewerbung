# ki-dev-bewerbung

Ablauf-Paket für [ki-dev](https://github.com/blaumohn/ki-dev): Aus einer Stelle, den eigenen
Lebenslauf-Daten und einer Anschreiben-Vorlage entsteht ein Vorschlag.
Ein zweiter Agent prüft ihn nur lesend gegen die Daten, dann gibt der
Mensch frei.

**Stand: Entwurf.** Es gibt noch keinen Ablauf und keinen Code. Die
Arbeit steht in den Vorgängen (Präfix `bewerbung`, Epic `bewerbung-wml`).

## Gedanke

- **Allgemein:** Das Paket enthält keine Daten einer bestimmten Person.
  Beispiele und Tests nutzen erfundene Stellen und erfundene Daten.
- **Kontaktdaten bleiben draußen:** Der Agent sieht nur Platzhalter
  wie `{{kontakt.telefon}}`. Ein Skript ohne KI setzt die echten Werte
  lokal ein, außerhalb der Agenten-Container.
- **Prüfen statt glauben:** Jede Aussage im Entwurf muss in den
  Lebenslauf-Daten stehen; Erfundenes wird zurückgewiesen.
- **Klein anfangen:** Erste Scheibe sind Entwerfer, Prüfer und Halt zur
  Freigabe. Stellenseiten lesen und der Update-Ablauf kommen danach.

## Abgrenzung

- Inhalte der eigenen Bewerbung liegen in einem eigenen Repo
  (Karriere-Seite, echte Bewerbungen), nicht hier.
- Den Renderer für den Lebenslauf liefert ein Vorlage-Repo; dieses
  Paket bringt ihn nicht mit.
