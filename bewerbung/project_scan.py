"""Textstellen, Sprachen und Paketdateien eines Projekts; ohne Ein-/Ausgabe.

Alle Funktionen bekommen Pfade und Text ausdrücklich. Pfade sind relativ zur
Wurzel des Projekts, mit ``/`` getrennt.
"""

import re
from collections import defaultdict
from fnmatch import fnmatchcase
from pathlib import PurePosixPath

README_NAMES = ("readme.md", "readme.rst", "readme.txt", "readme")
PACKAGE_FILES = (
    "pyproject.toml", "requirements*.txt", "package.json", "composer.json",
    "Cargo.toml", "go.mod", "pom.xml", "build.gradle", "Gemfile",
)
# Dateiendungen je Sprache; Daten- und Textformate zählen nicht.
EXTENSIONS = {
    "Bash/Shell": (".sh", ".bash", ".zsh"),
    "C": (".c", ".h"),
    "C#": (".cs",),
    "C++": (".cc", ".cpp", ".cxx", ".hpp"),
    "CSS": (".css", ".scss", ".sass", ".less"),
    "Dart": (".dart",),
    "Elixir": (".ex", ".exs"),
    "Go": (".go",),
    "Groovy": (".groovy", ".gradle"),
    "HTML": (".html", ".htm"),
    "Haskell": (".hs",),
    "Java": (".java",),
    "JavaScript": (".js", ".jsx", ".mjs", ".cjs"),
    "Julia": (".jl",),
    "Kotlin": (".kt", ".kts"),
    "Lua": (".lua",),
    "PHP": (".php",),
    "Perl": (".pl", ".pm"),
    "PowerShell": (".ps1",),
    "Python": (".py",),
    "R": (".r",),
    "Ruby": (".rb",),
    "Rust": (".rs",),
    "SQL": (".sql",),
    "Scala": (".scala",),
    "Svelte": (".svelte",),
    "Swift": (".swift",),
    "TypeScript": (".ts", ".tsx"),
    "Vue": (".vue",),
}
_LANGUAGES = {
    ending: language
    for language, endings in EXTENSIONS.items() for ending in endings
}

_HEADING = re.compile(r" {0,3}#{1,6}(?:[ \t]+(?P<title>.*))?$")
_CLOSING_MARKS = re.compile(r"(?:^|[ \t]+)#+[ \t]*$")
# Überschrift mit Strichen in der Zeile darunter; kein Listenpunkt, Zitat
# oder Tabellenkopf.
_UNDERLINED = re.compile(
    r"(?![ \t]*(?:[-*+>|]|\d+[.)][ \t])) {0,3}(?=\S)(?=.*\w)"
)
_UNDERLINE = re.compile(r" {0,3}(?:={2,}|-{2,})[ \t]*$")
# Ein Zaun darf eingerückt sein und in einem Zitat oder Listenpunkt stehen.
_FENCE = re.compile(
    r"[\s>]*(?:(?:[-*+]|\d{1,9}[.)])\s+)?(?P<mark>`{3,}(?=[^`]*$)|~{3,})"
)


def readme(files):
    """Pfad der README in der Wurzel oder ``None``; ``.md`` geht vor."""
    names = {}
    for path in files:
        if "/" not in path:
            names.setdefault(path.lower(), path)
    return next((names[n] for n in README_NAMES if n in names), None)


def passages(path, text):
    """Blöcke zwischen Leerzeilen mit Fundstelle und Überschrift darüber.

    Der Text ist zeilengenau; Zeilenenden sind immer ``\\n``. Überschriften
    mit ``#`` stehen nur in ``section``. Eine unterstrichene Überschrift ist
    dazu eine eigene Stelle: Sie kann auch ein Absatz vor einer Trennlinie
    sein. Ein Codeblock ist samt Zäunen und Leerzeilen eine Stelle.
    """
    lines = text.replace("\r\n", "\n").removesuffix("\n").split("\n")
    found, section, start = [], None, 0
    while start < len(lines):
        if not lines[start].strip():
            start += 1
            continue
        heading = _HEADING.match(lines[start])
        if heading:
            title = _CLOSING_MARKS.sub("", heading["title"] or "").strip()
            section = title or None
            start += 1
            continue
        underlined = _is_underlined(lines, start)
        end = start + 2 if underlined else _block_end(lines, start)
        found.append({
            "source": _place(path, start + 1, end), "section": section,
            "text": "\n".join(lines[start:end]),
        })
        if underlined:
            section = lines[start].strip()
        start = end
    return found


def _is_underlined(lines, start):
    """Ob ab ``start`` eine Überschrift mit Strichen darunter steht."""
    return (
        start + 1 < len(lines) and not _FENCE.match(lines[start])
        and bool(_UNDERLINED.match(lines[start]))
        and bool(_UNDERLINE.match(lines[start + 1]))
    )


def _block_end(lines, start):
    """Zeile nach dem Absatz oder Codeblock ab ``start``."""
    fence = _FENCE.match(lines[start])
    if fence:
        return _fence_end(lines, start, fence["mark"])
    end = start + 1
    while end < len(lines) and _continues(lines[end]):
        end += 1
    return end


def _continues(line):
    """Ob die Zeile einen begonnenen Absatz fortsetzt."""
    return bool(line.strip()) and not _FENCE.match(line) and not (
        _HEADING.match(line)
    )


def _fence_end(lines, start, mark):
    """Zeile nach dem Endzaun; ohne Endzaun das Dateiende."""
    closing = re.compile(rf"[\s>]*{re.escape(mark[0])}{{{len(mark)},}}\s*$")
    for number in range(start + 1, len(lines)):
        if closing.match(lines[number]):
            return number + 1
    return len(lines)


def _place(path, first, last):
    return f"{path}:{first}" if first == last else f"{path}:{first}-{last}"


def parts(files):
    """Je oberstem Ordner (``.`` für die Wurzel) und Sprache ein Eintrag."""
    groups = defaultdict(list)
    for path in sorted(files):
        language = _LANGUAGES.get(PurePosixPath(path).suffix.lower())
        if language is not None:
            top, slash, _ = path.partition("/")
            groups[top if slash else ".", language].append(path)
    return [
        {"path": folder, "language": language, "files": len(paths),
         "source": paths[0]}
        for (folder, language), paths in sorted(groups.items())
    ]


def packages(files):
    """Pfade der Paketdateien in jedem Ordner, sortiert."""
    return sorted(
        path for path in files
        if any(fnmatchcase(PurePosixPath(path).name, p) for p in PACKAGE_FILES)
    )
