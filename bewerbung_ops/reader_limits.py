"""Obergrenze der Fragen je Leser; ein neutrales Modul für beide Leser.

Die Fragenlisten von ``letter_check`` und ``blind_read`` zeigen einen
Blickwinkel je Leser (Logik, HR-Lesart). Eine neue Frage ersetzt eine alte;
die Zahl steht hier einmal, die Prüfung beim Lesen der Liste ebenso.
"""

MAX_READER_QUESTIONS = 4

# Eigenes Teilschema (``allOf``) mit eigener Meldung, damit ``pruefen`` die
# Obergrenze nennt und nicht „Liste erwartet“.
QUESTION_LIMIT_SCHEMA = {
    "maxItems": MAX_READER_QUESTIONS,
    "description": f"höchstens {MAX_READER_QUESTIONS} Fragen",
}
