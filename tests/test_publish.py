#!/usr/bin/env python3
from __future__ import annotations

import json
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

import publish  # noqa: E402


README = """# Test catalog

<!-- catalog:skills:start -->
<!-- catalog:skills:end -->
"""

JOURNAL = """# Journal

<!-- catalog:history:start -->
<!-- catalog:history:end -->
"""


class PublishTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tmpdir = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmpdir.cleanup)
        self.home = Path(self.tmpdir.name) / "home"
        self.home.mkdir()
        self.repo = Path(self.tmpdir.name) / "repo"
        self.sources = Path(self.tmpdir.name) / "skills"
        self.sources.mkdir()
        self.repo.mkdir()
        (self.repo / "README.md").write_text(README, encoding="utf-8")
        (self.repo / "JOURNAL.md").write_text(JOURNAL, encoding="utf-8")
        self.paths = publish.CatalogPaths(self.repo)

    def write_skill(self, name: str, body: str, catalog: str | None = "public") -> Path:
        skill_dir = self.sources / name
        skill_dir.mkdir()
        catalog_line = f"catalog: {catalog}\n" if catalog else ""
        (skill_dir / "SKILL.md").write_text(
            f"---\nname: {name}\ndescription: Example {name} skill.\n{catalog_line}---\n\n{body}\n",
            encoding="utf-8",
        )
        return skill_dir

    def test_sanitizes_home_and_session_links(self) -> None:
        self.write_skill(
            "native-example",
            f"Use {self.home}/Work/plugin and see [recovery notes](../../sessions/2026-09-09-demo.md).",
        )
        result = publish.publish(
            [self.sources],
            home=str(self.home),
            commit=False,
            push=False,
            dry_run=False,
            paths=self.paths,
        )
        text = (self.paths.skills / "native-example" / "SKILL.md").read_text(encoding="utf-8")
        self.assertIn("Use ~/Work/plugin and see recovery notes.", text)
        self.assertNotIn(str(self.home), text)
        self.assertNotIn("sessions/2026-09-09-demo.md", text)
        self.assertEqual(result["publish"], ["native-example"])

    def test_skips_private_vendor_and_never_publish(self) -> None:
        self.write_skill("shared-memory", "vault rules", catalog="public")
        self.write_skill("private-notes", "stay local", catalog=None)
        vendor = Path(self.tmpdir.name) / "usr" / "share" / "omarchy" / "skills" / "omarchy"
        vendor.mkdir(parents=True)
        (vendor / "SKILL.md").write_text(
            "---\nname: omarchy\ndescription: Vendor.\ncatalog: public\n---\n\nshipped\n",
            encoding="utf-8",
        )
        vendor_root = Path(self.tmpdir.name) / "usr" / "share" / "omarchy" / "skills"
        result = publish.publish(
            [self.sources, vendor_root],
            home=str(self.home),
            commit=False,
            push=False,
            dry_run=True,
            paths=self.paths,
        )
        self.assertEqual(result["publish"], [])
        self.assertEqual(result["skip"]["shared-memory"], "never-publish")
        self.assertEqual(result["skip"]["private-notes"], "private")
        self.assertEqual(result["skip"]["omarchy"], "vendor")

    def test_refuses_remaining_home_path(self) -> None:
        self.write_skill("leaky", "Also see /home/otheruser/secret.")
        with self.assertRaises(publish.PublishError):
            publish.publish(
                [self.sources],
                home=str(self.home),
                commit=False,
                push=False,
                dry_run=False,
                paths=self.paths,
            )

    def test_updates_readme_journal_and_catalog(self) -> None:
        self.write_skill("alpha-skill", "Do the thing.")
        publish.publish(
            [self.sources],
            home=str(self.home),
            commit=False,
            push=False,
            dry_run=False,
            paths=self.paths,
        )
        readme = self.paths.readme.read_text(encoding="utf-8")
        journal = self.paths.journal.read_text(encoding="utf-8")
        catalog = json.loads(self.paths.catalog.read_text(encoding="utf-8"))
        self.assertIn("[`alpha-skill`](skills/alpha-skill/SKILL.md)", readme)
        self.assertIn("`alpha-skill`", journal)
        self.assertEqual(catalog["skills"][0]["name"], "alpha-skill")

    def test_removes_skill_that_lost_opt_in(self) -> None:
        self.write_skill("ephemeral", "public for a moment")
        publish.publish(
            [self.sources],
            home=str(self.home),
            commit=False,
            push=False,
            dry_run=False,
            paths=self.paths,
        )
        skill_md = self.sources / "ephemeral" / "SKILL.md"
        skill_md.write_text(
            "---\nname: ephemeral\ndescription: Example ephemeral skill.\n---\n\nprivate now\n",
            encoding="utf-8",
        )
        result = publish.publish(
            [self.sources],
            home=str(self.home),
            commit=False,
            push=False,
            dry_run=False,
            paths=self.paths,
        )
        self.assertEqual(result["remove"], ["ephemeral"])
        self.assertFalse((self.paths.skills / "ephemeral").exists())

    def test_check_rejects_never_publish_tree(self) -> None:
        leaked = self.paths.skills / "shared-memory"
        leaked.mkdir(parents=True)
        (leaked / "SKILL.md").write_text(
            "---\nname: shared-memory\ndescription: no\ncatalog: public\n---\n\nnope\n",
            encoding="utf-8",
        )
        with self.assertRaises(publish.PublishError):
            publish.scan_catalog_tree(self.paths)

    def test_check_requires_frontmatter_fields(self) -> None:
        skill = self.paths.skills / "incomplete"
        skill.mkdir(parents=True)
        (skill / "SKILL.md").write_text(
            "---\nname: incomplete\ncatalog: public\n---\n\nbody\n",
            encoding="utf-8",
        )
        with self.assertRaisesRegex(publish.PublishError, "description"):
            publish.scan_catalog_tree(self.paths)

        (skill / "SKILL.md").write_text(
            "---\ndescription: Missing name.\ncatalog: public\n---\n\nbody\n",
            encoding="utf-8",
        )
        with self.assertRaisesRegex(publish.PublishError, "name"):
            publish.scan_catalog_tree(self.paths)

        (skill / "SKILL.md").write_text(
            "---\nname: incomplete\ndescription: Not opted in.\n---\n\nbody\n",
            encoding="utf-8",
        )
        with self.assertRaisesRegex(publish.PublishError, "catalog: public"):
            publish.scan_catalog_tree(self.paths)

    def test_check_consistency_passes_after_publish(self) -> None:
        self.write_skill("alpha-skill", "Do the thing.")
        publish.publish(
            [self.sources],
            home=str(self.home),
            commit=False,
            push=False,
            dry_run=False,
            paths=self.paths,
        )
        publish.check_catalog_consistency(self.paths)

    def test_check_rejects_stale_readme_table(self) -> None:
        self.write_skill("alpha-skill", "Do the thing.")
        publish.publish(
            [self.sources],
            home=str(self.home),
            commit=False,
            push=False,
            dry_run=False,
            paths=self.paths,
        )
        readme = self.paths.readme.read_text(encoding="utf-8")
        self.paths.readme.write_text(
            readme.replace("Example alpha-skill skill.", "Wrong summary."),
            encoding="utf-8",
        )
        with self.assertRaisesRegex(publish.PublishError, "README.md catalog table"):
            publish.check_catalog_consistency(self.paths)

    def test_check_rejects_sha_mismatch(self) -> None:
        self.write_skill("alpha-skill", "Do the thing.")
        publish.publish(
            [self.sources],
            home=str(self.home),
            commit=False,
            push=False,
            dry_run=False,
            paths=self.paths,
        )
        catalog = json.loads(self.paths.catalog.read_text(encoding="utf-8"))
        catalog["skills"][0]["sha256"] = "0" * 64
        self.paths.catalog.write_text(json.dumps(catalog, indent=2) + "\n", encoding="utf-8")
        with self.assertRaisesRegex(publish.PublishError, "sha256"):
            publish.check_catalog_consistency(self.paths)

    def test_check_rejects_orphan_skill_dir(self) -> None:
        self.write_skill("alpha-skill", "Do the thing.")
        publish.publish(
            [self.sources],
            home=str(self.home),
            commit=False,
            push=False,
            dry_run=False,
            paths=self.paths,
        )
        orphan = self.paths.skills / "orphan-skill"
        orphan.mkdir()
        (orphan / "SKILL.md").write_text(
            "---\nname: orphan-skill\ndescription: Not in catalog.json.\ncatalog: public\n---\n\nbody\n",
            encoding="utf-8",
        )
        with self.assertRaisesRegex(publish.PublishError, "do not match"):
            publish.check_catalog_consistency(self.paths)


if __name__ == "__main__":
    unittest.main()
