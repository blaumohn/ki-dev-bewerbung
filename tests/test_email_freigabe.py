"""E-Mail sichtbar: Prüfer, Freigabe, Rollentexte und README."""

import tomllib

import yaml
from ablauf_beispiele import (
    ADRESSE,
    AUSGESCHLOSSEN,
    AUSSCHLUSS,
    ERSTER_BRIEF,
    FREIGABE_TEXT,
    MIT_EMAIL,
    ZWEITE_EMAIL,
    _aendere,
    _befund,
    _email_md,
    _ersetzung,
    _stelle_ergaenzen,
    _stelle_mit_adresse,
)
from ablauf_hilfen import (
    ABLAUF,
    OHNE_BEFUND,
    PRUEFER_TEXT,
    SCHREIBER_TEXT,
    WURZEL,
    _abgelegt,
    _antwort,
    _brief,
    _ohne_bogen,
)

PRUEFER_EMAIL = "\n## E-Mail\n"


FREIGABE_MIT_EMAIL = "Die E-Mail liegt in ausgabe/email.md."


FREIGABE_AUSGESCHLOSSEN = "Keine E-Mail: Die Stelle schließt sie aus."


FREIGABE_OHNE_ANSCHREIBEN = "Keine E-Mail: Es gibt kein Anschreiben."


FREIGABE_ZEILEN = (
    FREIGABE_MIT_EMAIL, FREIGABE_AUSGESCHLOSSEN, FREIGABE_OHNE_ANSCHREIBEN,
)


def _pruefer_email(uebergabe):
    """Die E-Mail aus dem Abschnitt E-Mail beim Prüfer, sonst ``None``."""
    if PRUEFER_EMAIL not in uebergabe:
        return None
    teil = uebergabe.partition(PRUEFER_EMAIL)[2].partition("\n## ")[0]
    return yaml.safe_load(teil)


def _freigabe_zeilen(meldung):
    """Welche der Zeilen zur E-Mail die Freigabe-Meldung nennt."""
    rest = meldung.removeprefix(FREIGABE_TEXT.rstrip())
    return [zeile for zeile in FREIGABE_ZEILEN if zeile in rest]


def _eben(text):
    return " ".join(text.split())


def test_pruefer_sieht_die_email_mit_betreff_an_und_text(fall):
    _stelle_mit_adresse(fall.ordner)

    status = fall.starte(_antwort(), schreiber=(_brief(email=MIT_EMAIL),))

    assert status["state"] == "freigabe"
    (pruefung,) = fall.uebergaben(PRUEFER_TEXT)
    email = _pruefer_email(pruefung)
    assert email == MIT_EMAIL
    assert (email["an"], email["betreff"], email["text"]) == (
        ADRESSE, MIT_EMAIL["betreff"], MIT_EMAIL["text"],
    )
    # Das Anschreiben bleibt der Schluss der Übergabe.
    gebaut = pruefung.partition("## Anschreiben")[2]
    assert gebaut.strip() == _abgelegt(fall)[1].strip()


def test_pruefer_sieht_ohne_bogen_keine_email_auch_keine_alte(gross):
    _stelle_mit_adresse(gross.ordner)
    gross.starte(
        _antwort(), _ohne_bogen(),
        schreiber=(_brief(email=MIT_EMAIL),), pruefer=(OHNE_BEFUND,) * 2,
    )

    _aendere(gross, "Ohne Anschreiben.")

    erste, zweite = gross.uebergaben(PRUEFER_TEXT)
    assert _pruefer_email(erste) == MIT_EMAIL
    assert _pruefer_email(zweite) is None
    assert "kein Anschreiben" in zweite.partition("## Anschreiben")[2]


def test_pruefer_sieht_nach_korrekturrunde_die_neue_email(fall):
    _stelle_mit_adresse(fall.ordner)

    status = fall.starte(
        _antwort(),
        schreiber=(
            _brief(ERSTER_BRIEF, email=MIT_EMAIL),
            _ersetzung(email_neu=ZWEITE_EMAIL),
        ),
        pruefer=(_befund("brief", "Erster."), OHNE_BEFUND),
    )

    assert status["state"] == "freigabe"
    erste, zweite = fall.uebergaben(PRUEFER_TEXT)
    assert _pruefer_email(erste) == MIT_EMAIL
    assert _pruefer_email(zweite) == ZWEITE_EMAIL


def test_freigabe_nennt_email_md(fall):
    _stelle_mit_adresse(fall.ordner)

    fall.starte(_antwort(), schreiber=(_brief(email=MIT_EMAIL),))

    assert _email_md(fall).exists()
    (meldung,) = fall.uebergaben(FREIGABE_TEXT)
    assert _freigabe_zeilen(meldung) == [FREIGABE_MIT_EMAIL]


def test_freigabe_sagt_dass_die_stelle_email_ausschliesst(fall):
    _stelle_ergaenzen(fall.ordner, AUSSCHLUSS)

    fall.starte(_antwort(), schreiber=(_brief(email=AUSGESCHLOSSEN),))

    assert not _email_md(fall).exists()
    (meldung,) = fall.uebergaben(FREIGABE_TEXT)
    assert _freigabe_zeilen(meldung) == [FREIGABE_AUSGESCHLOSSEN]


def test_freigabe_ohne_bogen_keine_email_trotz_alter_email(gross):
    _stelle_mit_adresse(gross.ordner)
    gross.starte(
        _antwort(), _ohne_bogen(),
        schreiber=(_brief(email=MIT_EMAIL),), pruefer=(OHNE_BEFUND,) * 2,
    )
    (erste,) = gross.uebergaben(FREIGABE_TEXT)
    assert _freigabe_zeilen(erste) == [FREIGABE_MIT_EMAIL]

    status = _aendere(gross, "Ohne Anschreiben.")

    assert status["state"] == "freigabe"
    meldung = gross.uebergaben(FREIGABE_TEXT)[-1]
    assert _freigabe_zeilen(meldung) == [FREIGABE_OHNE_ANSCHREIBEN]
    assert "kein Anschreiben" in meldung


def test_freigabe_liest_die_email_aus_den_laufdaten():
    ablauf = tomllib.loads(ABLAUF.read_text("utf-8"))
    zustaende = {z["id"]: z for z in ablauf["state"]}
    eingang = zustaende["freigabe"]["operation"][0]["input"]
    assert eingang["email"] == {
        "from": ["brief", "previous"], "optional": True,
    }


def test_texte_nennen_den_begleittext_und_die_pruefung_der_email():
    schreiber = _eben(SCHREIBER_TEXT)
    pruefer = _eben(PRUEFER_TEXT)
    freigabe = _eben(FREIGABE_TEXT)

    assert "Begleittext mit drei bis vier Sätzen" in schreiber
    assert "Brief und Lebenslauf liegen als Anlage bei." in schreiber
    assert "Stellentitel wie in der Anzeige" in schreiber
    assert "Kennzahl, Adresse und Stellentitel stehen wörtlich" in schreiber
    assert "nur als {{kontakt.FELD}}" in schreiber
    assert '"email": {' in schreiber
    assert ("Prüfe jede Tatsache über die Person im Begleittext der E-Mail "
            "wie im Anschreiben gegen die gebaute Fassung und die Belege."
            ) in pruefer
    assert ("Nennt die Stelle eine Kennzahl oder eine Adresse oder schließt "
            "sie E-Mail aus, und die E-Mail übergeht das, ist das ein Befund "
            "mit ziel brief.") in pruefer
    assert "- ausgabe/email.md" in FREIGABE_TEXT
    assert ("email.md fehlt, wenn die Stelle E-Mail ausschließt oder es "
            "kein Anschreiben gibt.") in freigabe


def test_readme_beschreibt_email_md_pruefungen_und_einsetzen():
    readme = _eben((WURZEL / "README.md").read_text("utf-8"))

    assert "`ausgabe/email.md`" in readme
    assert ("Sie fehlt, wenn die Stelle E-Mail ausschließt oder es kein "
            "Anschreiben gibt") in readme
    for feld in ("`kanal`", "`fundstelle`", "`an`", "`kennzahl`",
                 "`stellentitel`", "`betreff`", "`text`"):
        assert feld in readme, feld
    assert "Vor der Ablage prüft das Programm" in readme
    assert "stehen wörtlich in der Stelle" in readme
    assert ("Das Skript ersetzt die Platzhalter in `anschreiben.md`, "
            "`lebenslauf.yaml` und `email.md`") in readme
