"""Prepare and verify reviewed releases without modifying protected master."""

import argparse
import re
import subprocess
from datetime import datetime, timezone
from pathlib import Path

from scripts.changelog import finalize
from scripts.changelog_fragments import merge_fragments, parse_fragment, read_fragments

TITLE = re.compile(r"chore\(release\): (v\d+\.\d+\.\d+)")
TAG = re.compile(r"v(\d+)\.(\d+)\.(\d+)")


def git(*args: str) -> str:
    """Read Git data without altering refs."""
    return subprocess.check_output(["git", *args], text=True).rstrip("\n")


def next_version(base: str) -> str:
    """Compute the highest Conventional Commit bump since the latest reachable tag."""
    tags = [
        tag for tag in git("tag", "--merged", base).splitlines() if TAG.fullmatch(tag)
    ]
    previous = max(
        tags, key=lambda tag: tuple(map(int, tag[1:].split("."))), default=""
    )
    major, minor, patch = map(int, (previous or "v0.0.0")[1:].split("."))
    revision_range = f"{previous}..{base}" if previous else base
    messages = git("log", "--first-parent", "--format=%B%x00", revision_range).split(
        "\0"
    )
    if any(
        re.search(r"^\s*feat(?:\([^)]*\))?!:|^BREAKING CHANGE:", m, re.I | re.M)
        for m in messages
    ):
        return f"v{major + 1}.0.0"
    if any(re.search(r"^\s*feat(?:\([^)]*\))?:", m, re.I) for m in messages):
        return f"v{major}.{minor + 1}.0"
    return f"v{major}.{minor}.{patch + 1}"


def base_fragments(base: str) -> dict[str, dict[str, list[str]]]:
    """Collect exactly the fragments committed on the selected base."""
    fragments = {}
    paths = git("ls-tree", "-r", "--name-only", base, "--", "changelog.d").splitlines()
    for path in paths:
        if path == "changelog.d/README.md":
            continue
        name = Path(path).name
        if path != f"changelog.d/{name}":
            raise ValueError(f"Unexpected nested fragment: {path}")
        fragments[name] = parse_fragment(
            git("show", f"{base}:{path}").lstrip("\ufeff")
        )
    return fragments


def prepare() -> str:
    """Assemble all pending notes on a clean checkout and remove consumed files."""
    if git("status", "--porcelain"):
        raise ValueError("Prepare a release on a clean branch from current master")
    tag = next_version("HEAD")
    directory = Path("changelog.d")
    fragments = read_fragments(directory)
    changelog = Path("CHANGELOG.md")
    date = datetime.now(timezone.utc).date().isoformat()
    updated = finalize(
        merge_fragments(changelog.read_text(encoding="utf-8"), fragments), tag, date
    )
    temporary = changelog.with_suffix(".md.tmp")
    temporary.write_text(updated, encoding="utf-8")
    temporary.replace(changelog)
    for name in fragments:
        (directory / name).unlink()
    return tag


def verify(base: str, title: str) -> str:
    """Require the reviewed archive to exactly match the base's pending notes."""
    match = TITLE.fullmatch(title)
    if not match:
        raise ValueError("Use the exact release title: chore(release): vX.Y.Z")
    tag = match[1]
    expected = next_version(base)
    if tag != expected:
        raise ValueError(
            f"Expected {expected} from {base}; refresh release preparation"
        )
    fragments = base_fragments(base)
    if read_fragments(Path("changelog.d")):
        raise ValueError("Release preparation must consume all pending fragments")
    text = Path("CHANGELOG.md").read_text(encoding="utf-8")
    heading = re.search(
        rf"^## \[{re.escape(tag)}\] - (\d{{4}}-\d{{2}}-\d{{2}})$", text, re.M
    )
    if not heading:
        raise ValueError(f"Finalize CHANGELOG.md for {tag} in the release PR")
    datetime.strptime(heading[1], "%Y-%m-%d")
    expected_text = finalize(
        merge_fragments(git("show", f"{base}:CHANGELOG.md") + "\n", fragments),
        tag,
        heading[1],
    )
    if text != expected_text:
        raise ValueError(
            "Changelog does not match pending base notes; regenerate the release PR"
        )
    # Restrict the release PR to the archive and exact consumed fragment paths.
    changed = set(git("diff", "--name-only", base, "HEAD").splitlines())
    expected_paths = {"CHANGELOG.md", *(f"changelog.d/{name}" for name in fragments)}
    if changed != expected_paths:
        raise ValueError(
            "Release PR must contain only the changelog and consumed fragment deletions"
        )
    return tag


def validate_pr(base: str, title: str) -> None:
    """Validate ordinary PR fragments or the exact reviewed release archive."""
    if TITLE.fullmatch(title):
        verify(base, title)
        return
    if title.startswith("chore(release)"):
        raise ValueError("Use the exact release title: chore(release): vX.Y.Z")
    fragments = read_fragments(Path("changelog.d"))
    changed = git("diff", "--name-status", "--no-renames", base, "HEAD").splitlines()
    new_fragment = False
    relevant = False
    for entry in changed:
        status, path = entry.split("\t", 1)
        if path == "CHANGELOG.md":
            raise ValueError(
                "Use changelog fragments; only release preparation edits CHANGELOG.md"
            )
        if path.startswith("changelog.d/") and path != "changelog.d/README.md":
            if status == "D":
                raise ValueError(
                    "Only a release preparation PR may delete pending fragments"
                )
            new_fragment |= status == "A" and Path(path).name in fragments
        elif path != "requirements-dev.txt" and not path.endswith(".md"):
            relevant = True
    if relevant and not new_fragment:
        raise ValueError(
            "Add a new curated changelog fragment for release-producing changes"
        )


def main() -> None:
    """Run local release preparation or the read-only validation gates."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("prepare", "validate", "verify"))
    parser.add_argument("--base", default="HEAD^")
    parser.add_argument("--title", default="")
    args = parser.parse_args()
    try:
        if args.action == "prepare":
            print(f"chore(release): {prepare()}")
        elif args.action == "verify":
            print(verify(args.base, args.title))
        else:
            validate_pr(args.base, args.title)
    except (ValueError, OSError, subprocess.CalledProcessError) as error:
        parser.exit(1, f"{error}\n")


if __name__ == "__main__":
    main()
