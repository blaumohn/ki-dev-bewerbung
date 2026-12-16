"""Stelle ohne Titel: Der Titel kommt vom Menschen (bewerbung-wml.53)."""

import pytest

from bewerbung_ops.email import email_befunde, given_title

STELLE = "Wir suchen Verstärkung. Bewerbung an jobs@example.org"


def _email(title):
    return {
        "kanal": "email", "fundstelle": None, "an": "jobs@example.org",
        "stellentitel": title, "kennzahl": None,
        "betreff": f"Bewerbung als {title}", "text": "Guten Tag.",
    }


@pytest.mark.parametrize("source", [
    "IT-Betreuer", "Die Stelle heißt IT-Betreuer.",
])
def test_titel_vom_menschen_gilt(source):
    assert email_befunde(STELLE, _email("IT-Betreuer"), [source]) == []


def test_erfundener_titel_bleibt_ein_befund():
    [finding] = email_befunde(STELLE, _email("IT-Leiter"), ["IT-Betreuer"])

    assert "kommt nicht vom Menschen" in finding


@pytest.mark.parametrize(("bewerbung", "title"), [
    (None, None), ({"titel": "Bewerbung 0012"}, None),
    ({"titel": "IT-Betreuer"}, "IT-Betreuer"),
])
def test_ordnername_ist_kein_stellentitel(bewerbung, title):
    assert given_title(bewerbung) == title
