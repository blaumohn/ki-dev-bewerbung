# Kontaktdaten

Diese Datei beschreibt, wie ein Skript ohne KI die echten Kontaktdaten lokal einsetzt.
Zurück zum [README](../README.md).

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
[Aufbau](daten.md#aufbau-von-lebenslauf-und-kontaktdatei). Jeder Wert muss Text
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
  `{{link.NAME}}` aus dem [Vermerk](daten.md#vermerk) in allen Dateien durch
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
