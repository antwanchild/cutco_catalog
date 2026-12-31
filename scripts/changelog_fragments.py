"""Validate and collect curated changelog fragments for Cutco Vault."""

from pathlib import Path
import re

CATEGORIES = ("Added", "Changed", "Deprecated", "Removed", "Fixed", "Security", "Docs")
NAME = re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]*\.md")


def parse_fragment(text):
    """Require unique categories and single-line, nonempty bullets."""
    entries = {}
    current = None
    for line in text.splitlines():
        if not line.strip():
            continue
        if line.startswith("### "):
            current = line[4:]
            if current not in CATEGORIES or current in entries:
                raise ValueError(f"Invalid or duplicate category: {current}")
            entries[current] = []
        elif current and line.startswith("- ") and line[2:].strip():
            entries[current].append(line)
        else:
            raise ValueError(
                "Expected a category heading or nonempty single-line bullet"
            )
    if not entries or any(not bullets for bullets in entries.values()):
        raise ValueError("Fragments must contain nonempty categories")
    return entries


def read_fragments(directory):
    """Read in stable filename order; reject symlinks and unexpected files."""
    if directory.is_symlink() or not directory.is_dir():
        raise ValueError(f"Expected fragment directory: {directory}")
    fragments = {}
    for path in sorted(directory.iterdir()):
        if path.is_symlink() or not path.is_file() or not NAME.fullmatch(path.name):
            raise ValueError(f"Invalid fragment path: {path}")
        if path.name == "README.md":
            continue
        try:
            fragments[path.name] = parse_fragment(path.read_text(encoding="utf-8-sig"))
        except ValueError as error:
            raise ValueError(f"{path}: {error}") from error
    return fragments


def merge_fragments(text, fragments):
    """Insert fragments into pending notes while preserving wrapped legacy entries."""
    if not fragments:
        return text
    matches = list(re.finditer(r"^## \[Unreleased\]$", text, re.MULTILINE))
    if len(matches) != 1:
        raise ValueError("Expected exactly one Unreleased section")
    start = matches[0].end()
    boundary = re.search(r"^## |^\[[^]]+\]:", text[start:], re.MULTILINE)
    end = start + boundary.start() if boundary else len(text)
    pending = text[start:end].strip()
    groups = {}
    current = "Changed"
    for line in pending.splitlines():
        if line.startswith("### "):
            current = line[4:]
            if current not in CATEGORIES:
                raise ValueError(f"Unknown existing category: {current}")
        else:
            groups.setdefault(current, []).append(line)
    for fragment in fragments.values():
        for category, bullets in fragment.items():
            groups.setdefault(category, []).extend(bullets)
    notes = "\n\n".join(
        f"### {category}\n\n" + "\n".join(groups[category]).strip()
        for category in CATEGORIES
        if category in groups and "\n".join(groups[category]).strip()
    )
    return text[:start] + "\n\n" + notes + "\n\n" + text[end:]
