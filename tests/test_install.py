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


class InstallTests(unittest.TestCase):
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
        install = self.repo / "install.sh"
        install.chmod(install.stat().st_mode | stat.S_IXUSR)

    def run_install(self, *args: str, check: bool = True) -> subprocess.CompletedProcess[str]:
        env = os.environ.copy()
        env["HOME"] = str(self.home)
        # Keep PATH clean of surprises; install.sh only needs coreutils + bash.
        return subprocess.run(
            ["bash", str(self.repo / "install.sh"), *args],
            cwd=self.repo,
            env=env,
            text=True,
            capture_output=True,
            check=check,
        )

    def agent_skill(self, agent_subdir: str, name: str) -> Path:
        return self.home / agent_subdir / name

    def test_shell_scripts_parse(self) -> None:
        for rel in ("install.sh", "scripts/watch.sh"):
            result = subprocess.run(
                ["bash", "-n", str(self.repo / rel)],
                cwd=self.repo,
                text=True,
                capture_output=True,
                check=False,
            )
            self.assertEqual(result.returncode, 0, f"{rel}: {result.stderr}")

    def test_links_all_catalog_skills(self) -> None:
        result = self.run_install()
        self.assertEqual(result.returncode, 0, result.stderr)
        for name in ("local-data-art", "omarchy-native-desktop", "omarchy-skill-catalog"):
            dest = self.agent_skill(".agents/skills", name)
            self.assertTrue(dest.is_symlink(), f"missing symlink for {name}")
            self.assertEqual(dest.resolve(), (self.repo / "skills" / name).resolve())
            # Same skill should land in every agent tree install.sh knows about.
            for subdir in (
                ".claude/skills",
                ".codex/skills",
                ".pi/agent/skills",
                ".hermes/skills",
            ):
                other = self.agent_skill(subdir, name)
                self.assertTrue(other.is_symlink(), f"missing {subdir}/{name}")
                self.assertEqual(other.resolve(), dest.resolve())

    def test_links_one_selected_skill(self) -> None:
        result = self.run_install("omarchy-native-desktop")
        self.assertEqual(result.returncode, 0, result.stderr)
        linked = self.agent_skill(".agents/skills", "omarchy-native-desktop")
        self.assertTrue(linked.is_symlink())
        self.assertFalse(self.agent_skill(".agents/skills", "local-data-art").exists())

    def test_dry_run_writes_nothing(self) -> None:
        result = self.run_install("--dry-run")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("link ", result.stdout)
        self.assertFalse((self.home / ".agents").exists())

    def test_unknown_skill_fails(self) -> None:
        result = self.run_install("not-a-real-skill", check=False)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("unknown skill", result.stderr)

    def test_rejects_path_traversal_skill_name(self) -> None:
        result = self.run_install("../escape", check=False)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("invalid skill name", result.stderr)
        result = self.run_install("foo/bar", check=False)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("invalid skill name", result.stderr)

    def test_no_link_without_watch_fails(self) -> None:
        result = self.run_install("--no-link", check=False)
        self.assertEqual(result.returncode, 2)
        self.assertIn("--no-link requires --watch", result.stderr)

    def test_skips_existing_non_symlink(self) -> None:
        dest_dir = self.home / ".agents" / "skills" / "local-data-art"
        dest_dir.mkdir(parents=True)
        (dest_dir / "SKILL.md").write_text("local copy\n", encoding="utf-8")
        result = self.run_install("local-data-art")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("skip existing non-symlink", result.stderr)
        self.assertFalse(dest_dir.is_symlink())
        self.assertEqual((dest_dir / "SKILL.md").read_text(encoding="utf-8"), "local copy\n")

    def test_replaces_stale_symlink(self) -> None:
        skills = self.home / ".agents" / "skills"
        skills.mkdir(parents=True)
        stale_target = Path(self.tmpdir.name) / "stale-skill"
        stale_target.mkdir()
        dest = skills / "local-data-art"
        dest.symlink_to(stale_target)
        result = self.run_install("local-data-art")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("replace symlink", result.stdout)
        self.assertEqual(dest.resolve(), (self.repo / "skills" / "local-data-art").resolve())

    def test_never_replaces_protected_names(self) -> None:
        # Plant a protected-name directory next to catalog skills and ensure
        # install refuses to overwrite a real omarchy skill tree.
        fake = self.repo / "skills" / "omarchy"
        fake.mkdir()
        (fake / "SKILL.md").write_text(
            "---\nname: omarchy\ndescription: should stay protected\ncatalog: public\n---\n\nnope\n",
            encoding="utf-8",
        )
        protected = self.home / ".agents" / "skills" / "omarchy"
        protected.mkdir(parents=True)
        (protected / "SKILL.md").write_text("shipped\n", encoding="utf-8")
        result = self.run_install("omarchy")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("skip protected", result.stdout)
        self.assertFalse(protected.is_symlink())
        self.assertEqual((protected / "SKILL.md").read_text(encoding="utf-8"), "shipped\n")

    def test_watch_dry_run_skips_systemd_writes(self) -> None:
        result = self.run_install("--watch", "--no-link", "--dry-run")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("install watcher units", result.stdout)
        self.assertFalse((self.home / ".config").exists())

    def test_watch_requires_unit_templates(self) -> None:
        shutil.rmtree(self.repo / "systemd")
        result = self.run_install("--watch", "--no-link", check=False)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("systemd unit templates missing", result.stderr)


if __name__ == "__main__":
    unittest.main()
