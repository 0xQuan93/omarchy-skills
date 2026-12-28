#!/usr/bin/env python3
from __future__ import annotations

import os
import shutil
import stat
import subprocess
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


class WatchTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tmpdir = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmpdir.cleanup)
        self.home = Path(self.tmpdir.name) / "home"
        self.home.mkdir()
        self.repo = Path(self.tmpdir.name) / "repo"
        shutil.copytree(
            ROOT,
            self.repo,
            ignore=shutil.ignore_patterns(".git", "__pycache__", "*.pyc"),
            symlinks=True,
        )
        watch = self.repo / "scripts" / "watch.sh"
        watch.chmod(watch.stat().st_mode | stat.S_IXUSR)

    def run_watch(self, *args: str, check: bool = True) -> subprocess.CompletedProcess[str]:
        env = os.environ.copy()
        env["HOME"] = str(self.home)
        env["XDG_STATE_HOME"] = str(self.home / ".local" / "state")
        return subprocess.run(
            ["bash", str(self.repo / "scripts" / "watch.sh"), *args],
            cwd=self.repo,
            env=env,
            text=True,
            capture_output=True,
            check=check,
        )

    def write_source_skill(self, name: str, catalog: str | None = "public") -> Path:
        skill_dir = self.home / ".agents" / "skills" / name
        skill_dir.mkdir(parents=True)
        catalog_line = f"catalog: {catalog}\n" if catalog else ""
        (skill_dir / "SKILL.md").write_text(
            f"---\nname: {name}\ndescription: Example {name} skill.\n{catalog_line}---\n\nbody\n",
            encoding="utf-8",
        )
        return skill_dir

    def isolated_bin_path(self, names: list[str]) -> str:
        """Build a PATH dir with only the named executables (no inotifywait)."""
        bin_dir = Path(self.tmpdir.name) / "isolated-bin"
        bin_dir.mkdir(exist_ok=True)
        for name in names:
            source = shutil.which(name)
            self.assertIsNotNone(source, f"required executable missing for test isolation: {name}")
            dest = bin_dir / name
            if not dest.exists():
                dest.symlink_to(source)
        self.assertIsNone(
            shutil.which("inotifywait", path=str(bin_dir)),
            "isolated PATH must not expose inotifywait",
        )
        return str(bin_dir)

    def test_help_exits_zero(self) -> None:
        result = self.run_watch("--help")
        self.assertEqual(result.returncode, 0)
        self.assertIn("--once", result.stdout)
        self.assertIn("--no-push", result.stdout)

    def test_unknown_option_fails(self) -> None:
        result = self.run_watch("--not-a-flag", check=False)
        self.assertEqual(result.returncode, 2)
        self.assertIn("unknown option", result.stderr)

    def test_no_sources_exits_quietly(self) -> None:
        result = self.run_watch("--once", check=False)
        self.assertEqual(result.returncode, 0)
        self.assertIn("no skill source directories found", result.stderr)

    def test_once_dry_run_publishes_plan(self) -> None:
        self.write_source_skill("watch-example")
        result = self.run_watch("--once", "--dry-run")
        self.assertEqual(result.returncode, 0, result.stderr + result.stdout)
        log = (self.home / ".local" / "state" / "omarchy-skills" / "watch.log").read_text(
            encoding="utf-8"
        )
        self.assertIn("publish --dry-run", log)
        # Dry-run must not rewrite the copied catalog tree.
        self.assertFalse((self.repo / "skills" / "watch-example").exists())

    def test_once_no_commit_writes_catalog_locally(self) -> None:
        self.write_source_skill("watch-example")
        result = self.run_watch("--once", "--no-commit")
        self.assertEqual(result.returncode, 0, result.stderr + result.stdout)
        exported = self.repo / "skills" / "watch-example" / "SKILL.md"
        self.assertTrue(exported.is_file())
        log = (self.home / ".local" / "state" / "omarchy-skills" / "watch.log").read_text(
            encoding="utf-8"
        )
        self.assertIn("publish", log)
        self.assertNotIn("--push", log)
        self.assertNotIn("--commit", log)

    def test_once_no_push_logs_commit_only(self) -> None:
        self.write_source_skill("watch-example")
        # No .git in the copied repo, so --commit will fail; watcher must log that
        # and exit non-zero for --once, without attempting a push.
        result = self.run_watch("--once", "--no-push", check=False)
        self.assertNotEqual(result.returncode, 0)
        log = (self.home / ".local" / "state" / "omarchy-skills" / "watch.log").read_text(
            encoding="utf-8"
        )
        self.assertIn("publish --commit", log)
        self.assertNotIn("--push", log)
        self.assertIn("publish failed:", log)

    def test_watch_loop_requires_inotifywait(self) -> None:
        self.write_source_skill("watch-example")
        env = os.environ.copy()
        env["HOME"] = str(self.home)
        env["XDG_STATE_HOME"] = str(self.home / ".local" / "state")
        # Controlled PATH: binaries needed before the inotifywait check only.
        # Do not include /usr/bin:/bin — a real inotifywait would start the
        # live watcher and hang forever. python3 is resolved via /usr/bin/python3.
        env["PATH"] = self.isolated_bin_path(["bash", "dirname", "mkdir"])
        result = subprocess.run(
            ["bash", str(self.repo / "scripts" / "watch.sh")],
            cwd=self.repo,
            env=env,
            text=True,
            capture_output=True,
            check=False,
            timeout=5,
        )
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("inotifywait not found", result.stderr)
        self.assertIn("--once", result.stderr)


if __name__ == "__main__":
    unittest.main()
