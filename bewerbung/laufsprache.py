"""Die Sprache der Bewerbung (``--sprache``) vor dem Anlegen prüfen."""

from bewerbung_ops.sprachen import SPRACHE_SCHEMA
from bewerbung_ops.validierung import pruefen

from .daten import StartFehler


def sprache_pruefen(sprache, sprachen):
    """``sprache`` hat die Form eines Sprachkürzels und eine Datumsform.

    ``sprachen`` sind die Einträge der Orte. Ohne Sprache (``None``) gibt
    es nichts zu prüfen. Sonst ``StartFehler``; das Kürzel steht in der
    Meldung, damit der Anwender seine Eingabe wiedererkennt.
    """
    if sprache is None:
        return
    try:
        pruefen(SPRACHE_SCHEMA, sprache)
    except ValueError as fehler:
        raise StartFehler(f"--sprache {sprache}: {fehler}") from fehler
    if sprache not in sprachen:
        raise StartFehler(
            f"--sprache {sprache}: keine Datumsform; trage "
            f"[sprachen.{sprache}] in config.toml ein"
        )
