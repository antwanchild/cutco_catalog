"""Exercise release tagging against an isolated protected remote."""

import os
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path


@unittest.skipUnless(
    shutil.which("git") and shutil.which("bash"), "Requires git and bash"
)
class ReleaseTagTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.repo = self.root / "repo"
        self.remote = self.root / "remote.git"
        self.repo.mkdir()
        self.env = {
            **os.environ,
            "GIT_CONFIG_NOSYSTEM": "1",
            "GIT_CONFIG_GLOBAL": os.devnull,
            "GITHUB_OUTPUT": str(self.root / "output"),
            "GITHUB_STEP_SUMMARY": str(self.root / "summary"),
            "RELEASE_COMMIT_MSG": "chore(release): v1.0.1",
        }
        self.git("init", "--initial-branch=master")
        self.git("config", "user.name", "Release Test")
        self.git("config", "user.email", "release@example.invalid")
        (self.repo / "seed").write_text("seed\n")
        (self.repo / ".gitignore").write_text("__pycache__/\n")
        self.git("add", ".")
        self.git("commit", "-m", "initial")
        self.git("tag", "v1.0.0")
        (self.repo / "scripts").mkdir()
        source = Path(__file__).resolve().parents[1] / "scripts"
        for name in (
            "release_tag.sh",
            "changelog.py",
            "changelog_fragments.py",
            "prepare_release.py",
        ):
            shutil.copy(source / name, self.repo / "scripts" / name)
        (self.repo / "CHANGELOG.md").write_text("# Changelog\n\n## [Unreleased]\n")
        fragments = self.repo / "changelog.d"
        fragments.mkdir()
        (fragments / "README.md").write_text("# Fragments\n")
        (fragments / "fix.md").write_text("### Fixed\n\n- Release safely.\n")
        self.git("add", ".")
        self.git("commit", "-m", "fix: release safely")
        result = subprocess.run(
            ["python3", "-m", "scripts.prepare_release", "prepare"],
            cwd=self.repo,
            env=self.env,
            capture_output=True,
            text=True,
            check=True,
        )
        self.assertIn("chore(release): v1.0.1", result.stdout)
        self.git("add", ".")
        self.git("commit", "-m", "chore(release): v1.0.1")
        self.approved_sha = self.git("rev-parse", "HEAD")
        self.git("init", "--bare", str(self.remote))
        self.git("remote", "add", "origin", str(self.remote))
        self.git("push", "origin", "master", "--tags")
        hook = self.remote / "hooks" / "pre-receive"
        hook.write_text(
            "#!/bin/sh\nwhile read old new ref; do\n"
            'case "$ref" in refs/heads/*) echo "Protected branch" >&2; exit 1;; esac\n'
            "done\n"
        )
        hook.chmod(0o755)

    def git(self, *args):
        return subprocess.check_output(
            ["git", *args],
            cwd=self.repo,
            env=self.env,
            stderr=subprocess.PIPE,
            text=True,
        ).strip()

    def release(self, *args):
        return subprocess.run(
            ["bash", "scripts/release_tag.sh", *args],
            cwd=self.repo,
            env=self.env,
            capture_output=True,
            text=True,
            check=False,
        )

    def test_publish_tags_approved_commit_without_touching_protected_branch(self):
        result = self.release()
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertEqual(self.git("rev-parse", "HEAD"), self.approved_sha)
        self.assertEqual(self.git("rev-parse", "v1.0.1"), self.approved_sha)
        self.assertIn(
            self.approved_sha, self.git("ls-remote", "origin", "refs/tags/v1.0.1")
        )
        self.assertEqual(self.git("status", "--porcelain"), "")
        # The remote really rejects branch writes, while accepting release tags.
        blocked = subprocess.run(
            ["git", "push", "origin", "HEAD:refs/heads/blocked"],
            cwd=self.repo,
            env=self.env,
            capture_output=True,
            check=False,
        )
        self.assertNotEqual(blocked.returncode, 0)
        rerun = self.release()
        self.assertEqual(rerun.returncode, 0, rerun.stdout + rerun.stderr)
        self.assertIn("rerun=true", (self.root / "output").read_text())

    def test_check_does_not_create_tags_or_modify_checkout(self):
        result = self.release("--check")
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertEqual(self.git("tag", "--list", "v1.0.1"), "")
        self.assertEqual(self.git("ls-remote", "origin", "refs/tags/v1.0.1"), "")
        self.assertEqual(self.git("status", "--porcelain"), "")

    def test_tampered_archive_fails_before_tag(self):
        path = self.repo / "CHANGELOG.md"
        tampered = path.read_text().replace("Release safely.", "Unreviewed notes.")
        path.write_text(tampered)
        result = self.release("--check")
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("does not match pending base notes", result.stderr)
        self.assertEqual(self.git("tag", "--list", "v1.0.1"), "")

    def test_wrong_version_fails(self):
        self.env["RELEASE_COMMIT_MSG"] = "chore(release): v1.0.2"
        result = self.release("--check")
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("Expected v1.0.1", result.stderr)

    def validate(self, base, title):
        return subprocess.run(
            [
                "python3",
                "-m",
                "scripts.prepare_release",
                "validate",
                "--base",
                base,
                "--title",
                title,
            ],
            cwd=self.repo,
            env=self.env,
            capture_output=True,
            text=True,
            check=False,
        )

    def test_ordinary_pr_requires_new_fragment_but_not_for_dev_dependencies(self):
        self.git("checkout", "--detach", "HEAD^")
        base = self.git("rev-parse", "HEAD")
        (self.repo / "requirements-dev.txt").write_text("test-only==1\n")
        self.git("add", ".")
        self.git("commit", "-m", "chore: test dependency")
        self.assertEqual(self.validate(base, "chore: test dependency").returncode, 0)
        (self.repo / "app.py").write_text("print('new feature')\n")
        self.git("add", ".")
        self.git("commit", "-m", "feat: improve app")
        missing = self.validate(base, "feat: improve app")
        self.assertNotEqual(missing.returncode, 0)
        (self.repo / "changelog.d" / "feature.md").write_text(
            "### Added\n\n- New feature.\n"
        )
        self.git("add", ".")
        self.git("commit", "-m", "docs: curate notes")
        valid = self.validate(base, "feat: improve app")
        self.assertEqual(valid.returncode, 0, valid.stderr)
        result = subprocess.run(
            ["python3", "-m", "scripts.prepare_release", "prepare"],
            cwd=self.repo,
            env=self.env,
            capture_output=True,
            text=True,
            check=True,
        )
        self.assertIn("chore(release): v1.1.0", result.stdout)
        text = (self.repo / "CHANGELOG.md").read_text()
        self.assertIn("- New feature.", text)
        self.assertIn("- Release safely.", text)
        self.assertFalse((self.repo / "changelog.d" / "feature.md").exists())

    def test_rejects_archive_if_new_fragments_merge(self):
        (self.repo / "changelog.d" / "new.md").write_text("### Fixed\n- New fix.\n")
        result = self.release("--check")
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("consume all pending fragments", result.stderr)

    def test_missing_notes_fail_before_creating_tag(self):
        (self.repo / "CHANGELOG.md").write_text("## [Unreleased]\n- Pending.\n")
        result = self.release()
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("Finalize CHANGELOG.md for v1.0.1", result.stderr)
        self.assertEqual(self.git("tag", "--list", "v1.0.1"), "")
        self.assertEqual(self.git("ls-remote", "origin", "refs/tags/v1.0.1"), "")
