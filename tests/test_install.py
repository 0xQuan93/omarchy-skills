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

    def test_no_push_requires_watch(self) -> None:
        result = self.run_install("--no-push", check=False)
        self.assertEqual(result.returncode, 2)
        self.assertIn("--no-push requires --watch", result.stderr)

    def isolated_bin_path(self, names: list[str]) -> str:
        """PATH dir with only the named executables (no systemctl)."""
        bin_dir = Path(self.tmpdir.name) / "isolated-bin"
        bin_dir.mkdir(exist_ok=True)
        for name in names:
            source = shutil.which(name)
            self.assertIsNotNone(source, f"required executable missing: {name}")
            dest = bin_dir / name
            if not dest.exists():
                dest.symlink_to(source)
        self.assertIsNone(
            shutil.which("systemctl", path=str(bin_dir)),
            "isolated PATH must not expose systemctl",
        )
        return str(bin_dir)

    def run_install_without_systemctl(
        self, *args: str, check: bool = True
    ) -> subprocess.CompletedProcess[str]:
        env = os.environ.copy()
        env["HOME"] = str(self.home)
        env["PATH"] = self.isolated_bin_path(
            ["bash", "dirname", "mkdir", "sed", "rm", "ln", "find", "sort", "readlink", "basename"]
        )
        return subprocess.run(
            ["bash", str(self.repo / "install.sh"), *args],
            cwd=self.repo,
            env=env,
            text=True,
            capture_output=True,
            check=check,
        )

    def install_fake_systemctl(self) -> Path:
        """Install a logging fake systemctl on an isolated PATH; return the log path."""
        bin_dir = Path(self.isolated_bin_path(
            ["bash", "dirname", "mkdir", "sed", "rm", "ln", "find", "sort", "readlink", "basename"]
        ))
        log_path = Path(self.tmpdir.name) / "systemctl.log"
        fake = bin_dir / "systemctl"
        fake.write_text(
            "#!/usr/bin/env bash\n"
            f'echo "$*" >>"{log_path}"\n'
            "exit 0\n",
            encoding="utf-8",
        )
        fake.chmod(fake.stat().st_mode | stat.S_IXUSR)
        self._fake_systemctl_bin = str(bin_dir)
        self._fake_systemctl_log = log_path
        return log_path

    def run_install_with_fake_systemctl(
        self, *args: str, check: bool = True
    ) -> subprocess.CompletedProcess[str]:
        if not hasattr(self, "_fake_systemctl_bin"):
            self.install_fake_systemctl()
        env = os.environ.copy()
        env["HOME"] = str(self.home)
        env["PATH"] = self._fake_systemctl_bin
        return subprocess.run(
            ["bash", str(self.repo / "install.sh"), *args],
            cwd=self.repo,
            env=env,
            text=True,
            capture_output=True,
            check=check,
        )

    def test_watch_no_push_writes_local_only_units(self) -> None:
        result = self.run_install_without_systemctl("--watch", "--no-link", "--no-push")
        self.assertEqual(result.returncode, 0, result.stderr + result.stdout)
        self.assertIn("local-only watcher", result.stdout)
        self.assertIn("systemctl not found", result.stderr)
        unit_dir = self.home / ".config" / "systemd" / "user"
        watch_unit = (unit_dir / "omarchy-skills-watch.service").read_text(encoding="utf-8")
        publish_unit = (unit_dir / "omarchy-skills-publish.service").read_text(encoding="utf-8")
        self.assertIn("scripts/watch.sh --no-push", watch_unit)
        self.assertIn("publish.py --commit\n", publish_unit)
        self.assertNotIn("--push", publish_unit)

    def test_watch_default_still_pushes(self) -> None:
        result = self.run_install_without_systemctl("--watch", "--no-link")
        self.assertEqual(result.returncode, 0, result.stderr + result.stdout)
        self.assertIn("install watcher units", result.stdout)
        self.assertNotIn("local-only", result.stdout)
        unit_dir = self.home / ".config" / "systemd" / "user"
        watch_unit = (unit_dir / "omarchy-skills-watch.service").read_text(encoding="utf-8")
        publish_unit = (unit_dir / "omarchy-skills-publish.service").read_text(encoding="utf-8")
        self.assertIn("scripts/watch.sh\n", watch_unit)
        self.assertNotIn("--no-push", watch_unit)
        self.assertIn("publish.py --commit --push", publish_unit)

    def test_watch_reinstall_restarts_active_unit(self) -> None:
        # enable --now would leave an already-running watcher on the old
        # ExecStart; install must restart so --no-push takes effect.
        log_path = self.install_fake_systemctl()
        result = self.run_install_with_fake_systemctl("--watch", "--no-link", "--no-push")
        self.assertEqual(result.returncode, 0, result.stderr + result.stdout)
        self.assertNotIn("systemctl not found", result.stderr)
        log = log_path.read_text(encoding="utf-8")
        self.assertIn("--user daemon-reload", log)
        self.assertIn("--user enable omarchy-skills-watch.service", log)
        self.assertIn("--user restart omarchy-skills-watch.service", log)
        self.assertNotIn("enable --now omarchy-skills-watch.service", log)
        # Restart must come after enable so a newly written unit is loaded.
        self.assertLess(
            log.index("--user enable omarchy-skills-watch.service"),
            log.index("--user restart omarchy-skills-watch.service"),
        )
        watch_unit = (
            self.home / ".config" / "systemd" / "user" / "omarchy-skills-watch.service"
        ).read_text(encoding="utf-8")
        self.assertIn("scripts/watch.sh --no-push", watch_unit)

    def test_uninstall_removes_catalog_symlinks(self) -> None:
        self.run_install("local-data-art")
        dest = self.agent_skill(".agents/skills", "local-data-art")
        self.assertTrue(dest.is_symlink())
        result = self.run_install("--uninstall", "local-data-art")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("unlink ", result.stdout)
        self.assertFalse(dest.exists())
        self.assertFalse(dest.is_symlink())
        # Other catalog skills were not installed; uninstall of one name is enough.
        self.assertFalse(self.agent_skill(".agents/skills", "omarchy-native-desktop").exists())

    def test_uninstall_skips_foreign_and_real_trees(self) -> None:
        skills = self.home / ".agents" / "skills"
        skills.mkdir(parents=True)
        foreign_target = Path(self.tmpdir.name) / "other-skill"
        foreign_target.mkdir()
        foreign = skills / "local-data-art"
        foreign.symlink_to(foreign_target)
        real = skills / "omarchy-native-desktop"
        real.mkdir()
        (real / "SKILL.md").write_text("local working copy\n", encoding="utf-8")
        result = self.run_install("--uninstall", "local-data-art", "omarchy-native-desktop")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("skip foreign symlink", result.stderr)
        self.assertIn("skip existing non-symlink", result.stderr)
        self.assertTrue(foreign.is_symlink())
        self.assertEqual(foreign.resolve(), foreign_target.resolve())
        self.assertTrue(real.is_dir())
        self.assertEqual((real / "SKILL.md").read_text(encoding="utf-8"), "local working copy\n")

    def test_uninstall_watch_removes_units(self) -> None:
        unit_dir = self.home / ".config" / "systemd" / "user"
        unit_dir.mkdir(parents=True)
        watch_unit = unit_dir / "omarchy-skills-watch.service"
        publish_unit = unit_dir / "omarchy-skills-publish.service"
        watch_unit.write_text("placeholder\n", encoding="utf-8")
        publish_unit.write_text("placeholder\n", encoding="utf-8")
        result = self.run_install_without_systemctl("--uninstall", "--watch", "--no-link")
        self.assertEqual(result.returncode, 0, result.stderr + result.stdout)
        self.assertIn("remove watcher units", result.stdout)
        self.assertFalse(watch_unit.exists())
        self.assertFalse(publish_unit.exists())

    def test_uninstall_no_link_without_watch_fails(self) -> None:
        result = self.run_install("--uninstall", "--no-link", check=False)
        self.assertEqual(result.returncode, 2)
        self.assertIn("--uninstall --no-link requires --watch", result.stderr)


if __name__ == "__main__":
    unittest.main()
