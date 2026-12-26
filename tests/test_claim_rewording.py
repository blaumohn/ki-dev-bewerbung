"""Ein ersetzter Wortlaut kommt mit ``uebernehmen`` nicht als Aussage zurück."""

from ablage_hilfen import Ablage, antwort


def _status(ablage):
    return {a["text"]: a["status"] for a in ablage.objekte("aussagen").values()}


def test_alter_text_kommt_nach_neuem_wortlaut_nicht_wieder(tmp_path):
    ablage = Ablage(tmp_path / "daten", {
        "angaben/0001.yaml": [{"text": "Er betreut 40 Server."}],
        "angaben/0001-antwort.yaml": {"confirmed": [], "rejected": [1]},
    })
    ablage.gut("uebernehmen")
    ablage.gut(
        "urteil", ablage.aussage("Er betreut 40 Server.")["id"], "--bestaetigt",
        "--grund", "Gezählt.", "--text", "Er betreut 12 Server.",
    )
    ablage.lege("confirmed/neu.yaml", [{"text": "Er betreut 12 Server."}])
    vorher = ablage.stand()

    ablage.gut("uebernehmen")

    assert ablage.stand() == vorher
    assert _status(ablage) == {"Er betreut 12 Server.": "bestaetigt"}


def test_ersetzter_text_bei_eigener_kennung_kommt_nicht_wieder(tmp_path):
    ablage = Ablage(tmp_path / "daten", {
        "aussagen/s.yaml": {"art": "aussage", "id": "s", "text": "Alt.",
                            "status": "offen"},
        "antworten/0001.yaml": [antwort("Alt.")],
    })
    ablage.gut("urteil", "s", "--bestaetigt", "--grund", "Besser.", "--text", "Neu.")
    vorher = ablage.stand()

    assert "Neue Aussagen: 0 " in ablage.gut("uebernehmen")

    assert ablage.stand() == vorher
    assert _status(ablage) == {"Neu.": "bestaetigt"}


def test_zweimal_ersetzter_text_kommt_nicht_wieder(tmp_path):
    ablage = Ablage(tmp_path / "daten", {"angaben/0001.yaml": [{"text": "Eins."}]})
    ablage.gut("uebernehmen")
    kennung = ablage.aussage("Eins.")["id"]
    for text in ("Zwei.", "Drei."):
        ablage.gut("urteil", kennung, "--abgelehnt", "--grund", "x", "--text", text)
    ablage.lege("confirmed/a.yaml", [{"text": "Zwei."}, {"text": "Eins."}])
    vorher = ablage.stand()

    assert "Neue Aussagen: 0 " in ablage.gut("uebernehmen")

    assert ablage.stand() == vorher
    assert _status(ablage) == {"Drei.": "abgelehnt"}
    ablage.gut("objekte")


def test_heutiger_wortlaut_geht_dem_frueheren_einer_anderen_aussage_vor(tmp_path):
    ablage = Ablage(tmp_path / "daten", {
        "aussagen/a.yaml": {"art": "aussage", "id": "a", "text": "Eins.",
                            "status": "offen"},
        "aussagen/b.yaml": {"art": "aussage", "id": "b", "text": "Zwei.",
                            "status": "offen", "frueher": ["Eins."]},
        "confirmed/a.yaml": [{"text": "Eins."}],
    })

    ablage.gut("uebernehmen")

    assert _status(ablage) == {"Eins.": "bestaetigt", "Zwei.": "offen"}
