"""Gemeinsamer Zugriff der Tests auf die Doku: README.md und docs/*.md."""

from pathlib import Path

WURZEL = Path(__file__).resolve().parent.parent


def doku_dateien(wurzel=WURZEL):
    """README.md und alle docs/*.md unter `wurzel`, in fester Reihenfolge."""
    return [wurzel / "README.md", *sorted((wurzel / "docs").glob("*.md"))]


def doku_text():
    """Der Text aller Doku-Dateien zusammen, für dateiübergreifende Prüfungen."""
    return "\n".join(p.read_text("utf-8") for p in doku_dateien())
