# ki-dev-bewerbung

Ablauf-Paket für [ki-dev](https://github.com/blaumohn/ki-dev): Aus einer Stelle, den eigenen
Lebenslauf-Daten und einer Anschreiben-Vorlage entstehen ein Vorschlag,
ein Anschreiben und eine angepasste Lebenslauf-Fassung.
Ein zweiter Agent prüft den Entwurf nur lesend gegen die Daten, dann
gibt der Mensch frei.

**Stand: Entwurf.** Der Ablauf schreibt einen Entwurf, prüft Belege und
Platzhalter und legt ihn ab. Ein zweiter Agent prüft ihn gegen die
Lebenslauf-Daten, dann hält der Lauf zur Freigabe. Die Arbeit steht in
den Vorgängen (Präfix `bewerbung`, Epic `bewerbung-wml`).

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

## Start

Der Ablauf braucht ki-dev und `bd`. Diese Befehle laufen im Ordner
dieses Repos:

```sh
ki-dev workdir init /tmp/fall --bead-title "Bewerbung" \
  --handoff-max-chars 20000 \
  --copy beispiele/fall/stelle.md \
  --copy beispiele/fall/lebenslauf.yaml \
  --copy beispiele/fall/vorlage.md
(cd /tmp/fall && bd update VORGANG --description "Erfundene Bewerbung")
ki-dev -f bewerbung start VORGANG --profile profil.toml
```

`VORGANG` ist die Kennung, die der erste Befehl ausgibt. Die
Beschreibung ist Pflicht. `--handoff-max-chars` setzt, wie lang Stelle,
Lebenslauf-Daten und Vorlage zusammen sein dürfen; ohne Angabe gelten
5000 Zeichen.

Ein Beispiel für `profil.toml`; das Modell wählst du selbst:

```toml
workdir = "/tmp/fall"
access_profile = "write"

[finalization]
target_workdir = "/tmp/fall"
target_ref = "refs/heads/main"
commit_message = "Bewerbung"

[entwerfer]
executor = "claude"
model = "MODELL"
effort = "medium"

[pruefer]
executor = "claude"
model = "MODELL"
effort = "medium"
```

Am Halt liegen `ausgabe/vorschlag.yaml`, `ausgabe/anschreiben.md` und
`ausgabe/lebenslauf.yaml` im Fallordner. Lies alle drei und antworte
dann:

```sh
ki-dev -f bewerbung resume LAUF --answer '{"event": "freigeben"}'
```

`LAUF` steht in der Ausgabe von `start`. Statt `freigeben` geht auch
`ablehnen`. Beides beendet den Lauf, die Dateien bleiben liegen.

## Lebenslauf-Fassung

Den Aufbau von `lebenslauf.yaml` bestimmst du. Die KI wählt und ordnet
nur die Elemente der Listen, etwa Stationen oder Stichpunkte. Sie nennt
dafür Verweise wie `lebenslauf:stationen.1` (gezählt ab 0). Das Programm
kopiert die Werte in `ausgabe/lebenslauf.yaml`; eine Liste, die die KI
nicht nennt, bleibt ganz. Platzhalter wie `{{kontakt.name}}` bleiben
stehen. Ein Datum ohne Anführungszeichen wird zu Text.

Jeder Verweis muss genau eine Stelle meinen. Sonst hält der Lauf beim
Einlesen und nennt den Verweis. Das passiert nur, wenn ein Schlüssel
selbst einen Punkt enthält: In `{a: {b: [x]}, a.b: [y]}` meint
`lebenslauf:a.b` zwei Listen. Benenne dann den Schlüssel mit Punkt um.

Ein **freier Platz** ist ein Wert, der ganz in spitzen Klammern steht.
Nur dort schreibt die KI eigenen Text:

```yaml
profil:
  motivation: "<Motivation: zwei Sätze>"
```

Jeder freie Platz der Fassung muss gefüllt werden. Der Text darf keine
doppelten geschweiften Klammern enthalten. Der Prüfer liest ihn gegen
Lebenslauf-Daten und Stelle.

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
`$XDG_CONFIG_HOME/ki-dev-bewerbung/kontakt.yaml`, sonst unter
`~/.config/ki-dev-bewerbung/kontakt.yaml`:

```sh
mkdir -p -m 700 ~/.config/ki-dev-bewerbung
touch ~/.config/ki-dev-bewerbung/kontakt.yaml
chmod 600 ~/.config/ki-dev-bewerbung/kontakt.yaml
```

Trage deine Werte im Aufbau von `beispiele/kontakt.yaml` ein. Jeder Wert
muss Text sein; setze Zahlen in Anführungszeichen. Dürfen Gruppe oder
andere die Datei lesen oder ist sie ein symbolischer Link, bricht das
Skript ab.

**3. Einsetzen.** Gib den Ausgabeordner der Bewerbung an:

```sh
python3 ~/bewerbung-skript/einsetzen.py /tmp/fall/ausgabe
```

Das Skript ersetzt die Platzhalter in `anschreiben.md` und
`lebenslauf.yaml`. Die fertigen Dateien liegen unter
`$XDG_DATA_HOME/ki-dev-bewerbung/fall/`, sonst unter
`~/.local/share/ki-dev-bewerbung/fall/`; `fall` ist der Name des Ordners
über `ausgabe`. Fehlt ein Wert, nennt das Skript den Platzhalter und
schreibt nichts. Ebenso bricht es bei einem kaputten Platzhalter wie
`{{kontakt.name}` ab und nennt die Datei.

- `--ziel ORDNER` schreibt nach `ORDNER/fall/` statt in den
  Standardordner. Nur der Ordner `fall` bekommt die Rechte 700;
  bestehende Ordner darüber bleiben, wie sie sind. Das Ziel darf nicht
  im Bewerbungsordner liegen.
- `--ueberschreiben` ersetzt bestehende Dateien im Ziel.

**Demo-Lauf.** Ohne Kontaktdatei setzt das Skript eingebaute Demo-Daten
ein und sagt es. Das geht mit jedem Benutzer, auch ohne Ablauf, hier mit
den Beispieldaten des Repos:

```sh
XDG_CONFIG_HOME=$(mktemp -d) python3 kontakt/einsetzen.py \
  beispiele/fall --ziel "$(mktemp -d)"
```

## Abgrenzung

- Inhalte der eigenen Bewerbung liegen in einem eigenen Repo
  (Karriere-Seite, echte Bewerbungen), nicht hier.
- Den Renderer für den Lebenslauf liefert ein Vorlage-Repo; dieses
  Paket bringt ihn nicht mit.
