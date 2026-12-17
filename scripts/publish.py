#!/usr/bin/env python3
"""Export opted-in local agent skills into the public omarchy-skills catalog."""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import subprocess
import sys
from dataclasses import dataclass
from datetime import date, datetime, timezone
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
LOCK_DIR = Path.home() / ".local" / "state" / "omarchy-skills"
LOCK_PATH = LOCK_DIR / "publish.lock"


@dataclass(frozen=True)
class CatalogPaths:
    root: Path

    @property
    def skills(self) -> Path:
        return self.root / "skills"

    @property
    def catalog(self) -> Path:
        return self.root / "catalog.json"

    @property
    def readme(self) -> Path:
        return self.root / "README.md"

    @property
    def journal(self) -> Path:
        return self.root / "JOURNAL.md"

NEVER_PUBLISH = frozenset({"shared-memory", "zephyr-local"})
VENDOR_PREFIXES = ("/usr/share/",)
SKIP_DIR_NAMES = frozenset({".git", "__pycache__", ".mypy_cache"})
SKIP_FILE_SUFFIXES = (".pyc", ".pyo")
TEXT_SUFFIXES = {".md", ".txt", ".py", ".sh", ".toml", ".yml", ".yaml", ".json", ".js", ".qml"}

SKILLS_MARK_START = "<!-- catalog:skills:start -->"
SKILLS_MARK_END = "<!-- catalog:skills:end -->"
HISTORY_MARK_START = "<!-- catalog:history:start -->"
HISTORY_MARK_END = "<!-- catalog:history:end -->"

SESSION_LINK_RE = re.compile(
    r"\[([^\]]+)\]\((?:\.\./)*sessions/[^)]+\)"
    r"|\[([^\]]+)\]\([^)\s]*Agent-Memory/sessions/[^)]+\)"
)
SECRET_PATTERNS = (
    re.compile(r"/home/[A-Za-z0-9._-]+"),
    re.compile(r"ghp_[A-Za-z0-9]{20,}"),
    re.compile(r"gho_[A-Za-z0-9]{20,}"),
    re.compile(r"github_pat_[A-Za-z0-9_]{20,}"),
    re.compile(r"-----BEGIN (?:RSA |OPENSSH |EC )?PRIVATE KEY-----"),
)

PHRASE_REPLACEMENTS = (
    ("Quan's desktop widgets", "Omarchy desktop widgets"),
    ("for Quan's tools", "for Omarchy desktop tools"),
    ("Quan's tools", "Omarchy desktop tools"),
    ("for personal shell UI work", "for Omarchy shell UI work"),
    (
        "Quan explicitly chose native Omarchy styling for future desktop additions on 2026-09-09. ",
        "",
    ),
    (
        "Quan wants the machine to contribute artistically; that does not require pretending the artwork is a measurement.",
        "The machine can contribute artistically without pretending the artwork is a measurement.",
    ),
    ("When Quan asks", "When the user asks"),
    ("Current user choices take precedence.", "Current local choices take precedence."),
    (
        "`~/Work/quan-workbench/earth-resonance/server.py`",
        "the widget's local generation server",
    ),
    (
        "`~/Work/quan-workbench/earth-resonance/`",
        "a user-owned plugin tree (verified example: Earth Resonance)",
    ),
)


class PublishError(RuntimeError):
    """A catalog update that must not be written or pushed."""


def default_source_dirs() -> list[Path]:
    home = Path.home()
    return [
        home / "Work" / "Agent-Memory" / "skills",
        home / "Work" / ".grok" / "skills",
        home / ".agents" / "skills",
    ]


def split_frontmatter(text: str) -> tuple[dict[str, str], str]:
    if not text.startswith("---\n") and not text.startswith("---\r\n"):
        return {}, text
    lines = text.splitlines(keepends=True)
    if not lines or lines[0].strip() != "---":
        return {}, text
    closing = None
    for index, line in enumerate(lines[1:], start=1):
        if line.strip() == "---":
            closing = index
            break
    if closing is None:
        return {}, text
    raw = "".join(lines[1:closing])
    body = "".join(lines[closing + 1 :])
    return parse_simple_frontmatter(raw), body


def parse_simple_frontmatter(raw: str) -> dict[str, str]:
    data: dict[str, str] = {}
    current_key: str | None = None
    current_folded: list[str] = []
    folded = False

    def flush() -> None:
        nonlocal current_key, current_folded, folded
        if current_key is None:
            return
        value = " ".join(part.strip() for part in current_folded).strip()
        data[current_key] = value
        current_key = None
        current_folded = []
        folded = False

    for line in raw.splitlines():
        if folded and (line.startswith("  ") or line.startswith("\t")):
            current_folded.append(line.strip())
            continue
        match = re.match(r"^([A-Za-z0-9_-]+):\s*(.*)$", line)
        if not match:
            if folded and line.strip() == "":
                continue
            flush()
            continue
        flush()
        key, value = match.group(1), match.group(2)
        if value in (">", "|", ">-", "|-"):
            current_key = key
            current_folded = []
            folded = True
            continue
        data[key] = value.strip().strip('"').strip("'")
        current_key = None
        folded = False
    flush()
    return data


def first_sentence(text: str) -> str:
    cleaned = re.sub(r"\s+", " ", text).strip()
    if not cleaned:
        return ""
    match = re.match(r"(.+?[.!?])(?:\s|$)", cleaned)
    return (match.group(1) if match else cleaned).strip()


def sanitize_text(text: str, home: str) -> str:
    def replace_link(match: re.Match[str]) -> str:
        return match.group(1) or match.group(2) or ""

    text = SESSION_LINK_RE.sub(replace_link, text)
    if home:
        text = text.replace(home, "~")
    for old, new in PHRASE_REPLACEMENTS:
        text = text.replace(old, new)
    return text


def secret_hits(text: str) -> list[str]:
    hits: list[str] = []
    for pattern in SECRET_PATTERNS:
        found = pattern.search(text)
        if found:
            hits.append(found.group(0))
    return hits


def is_vendor_path(path: Path) -> bool:
    try:
        resolved = str(path.resolve())
    except OSError:
        resolved = str(path)
    if resolved.startswith(VENDOR_PREFIXES):
        return True
    return "/usr/share/omarchy/" in resolved + "/"


def iter_skill_dirs(source_dirs: list[Path]) -> list[tuple[str, Path]]:
    found: list[tuple[str, Path]] = []
    seen: set[str] = set()
    for root in source_dirs:
        if not root.is_dir():
            continue
        for child in sorted(root.iterdir(), key=lambda item: item.name):
            skill_file = child / "SKILL.md"
            if not skill_file.is_file():
                continue
            name = child.name
            if name in seen:
                continue
            seen.add(name)
            found.append((name, child))
    return found


def should_publish(name: str, skill_dir: Path, frontmatter: dict[str, str]) -> str | None:
    if name in NEVER_PUBLISH:
        return "never-publish"
    if is_vendor_path(skill_dir):
        return "vendor"
    if frontmatter.get("catalog") != "public":
        return "private"
    return None


def copy_skill(source_dir: Path, dest_dir: Path, home: str) -> None:
    dest_dir.mkdir(parents=True, exist_ok=True)
    expected: set[Path] = set()
    for current_root, dir_names, file_names in os.walk(source_dir, followlinks=True):
        dir_names[:] = [name for name in dir_names if name not in SKIP_DIR_NAMES]
        rel_root = Path(current_root).relative_to(source_dir)
        for file_name in file_names:
            if file_name.endswith(SKIP_FILE_SUFFIXES):
                continue
            source_path = Path(current_root) / file_name
            dest_path = dest_dir / rel_root / file_name
            dest_path.parent.mkdir(parents=True, exist_ok=True)
            raw = source_path.read_bytes()
            if source_path.suffix.lower() in TEXT_SUFFIXES or file_name == "SKILL.md":
                sanitized = sanitize_text(raw.decode("utf-8"), home)
                hits = secret_hits(sanitized)
                if hits:
                    raise PublishError(
                        f"{source_path} still contains private material after sanitizing: {hits[0]}"
                    )
                dest_path.write_text(sanitized, encoding="utf-8")
            else:
                dest_path.write_bytes(raw)
            expected.add(dest_path)
    if dest_dir.exists():
        for path in dest_dir.rglob("*"):
            if path.is_file() and path not in expected:
                path.unlink()


def skill_entry(name: str, dest_dir: Path, previous: dict) -> dict:
    skill_md = dest_dir / "SKILL.md"
    text = skill_md.read_text(encoding="utf-8")
    frontmatter, _body = split_frontmatter(text)
    digest = hashlib.sha256(text.encode("utf-8")).hexdigest()
    today = date.today().isoformat()
    added = previous.get("added", today)
    updated = today if previous.get("sha256") != digest else previous.get("updated", today)
    return {
        "name": name,
        "description": frontmatter.get("description", "").strip(),
        "path": f"skills/{name}/SKILL.md",
        "added": added,
        "updated": updated,
        "sha256": digest,
    }


def marked_block_inner(text: str, start: str, end: str) -> str:
    if start not in text or end not in text:
        raise PublishError(f"missing markers {start} / {end}")
    _before, rest = text.split(start, 1)
    inner, _after = rest.split(end, 1)
    return inner.strip("\n")


def replace_marked_block(text: str, start: str, end: str, inner: str) -> str:
    if start not in text or end not in text:
        raise PublishError(f"missing markers {start} / {end}")
    before, rest = text.split(start, 1)
    _old, after = rest.split(end, 1)
    block = inner.strip("\n")
    return f"{before}{start}\n{block}\n{end}{after}"


def render_skills_table(entries: list[dict]) -> str:
    lines = [
        "| Skill | What it teaches | Added |",
        "| --- | --- | --- |",
    ]
    for entry in entries:
        summary = first_sentence(entry.get("description") or "") or "Agent skill"
        name = entry["name"]
        path = entry["path"]
        lines.append(f"| [`{name}`]({path}) | {summary} | {entry['added']} |")
    return "\n".join(lines)


def render_history(entries: list[dict]) -> str:
    lines = []
    for entry in sorted(entries, key=lambda item: (item["added"], item["name"]), reverse=True):
        lines.append(
            f"- **{entry['added']}** — `{entry['name']}`"
            + (f" (updated {entry['updated']})" if entry["updated"] != entry["added"] else "")
        )
    return "\n".join(lines) if lines else "- _No public skills published yet._"


def load_previous_catalog(paths: CatalogPaths) -> dict:
    if not paths.catalog.is_file():
        return {"skills": []}
    return json.loads(paths.catalog.read_text(encoding="utf-8"))


def write_catalog(paths: CatalogPaths, entries: list[dict]) -> None:
    payload = {
        "repository": "omarchy-skills",
        "generated": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "skills": entries,
    }
    paths.catalog.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")


def update_documents(paths: CatalogPaths, entries: list[dict]) -> None:
    readme = paths.readme.read_text(encoding="utf-8")
    paths.readme.write_text(
        replace_marked_block(readme, SKILLS_MARK_START, SKILLS_MARK_END, render_skills_table(entries)),
        encoding="utf-8",
    )
    journal = paths.journal.read_text(encoding="utf-8")
    paths.journal.write_text(
        replace_marked_block(
            journal, HISTORY_MARK_START, HISTORY_MARK_END, render_history(entries)
        ),
        encoding="utf-8",
    )


def git(args: list[str], cwd: Path, check: bool = True) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        ["git", *args],
        cwd=cwd,
        check=check,
        text=True,
        capture_output=True,
        env={**os.environ, "GIT_TERMINAL_PROMPT": "0"},
    )


def commit_and_push(paths: CatalogPaths, changed_names: list[str], push: bool) -> str:
    git(["add", "skills", "catalog.json", "README.md", "JOURNAL.md"], cwd=paths.root)
    status = git(["status", "--porcelain"], cwd=paths.root, check=True)
    if not status.stdout.strip():
        return "No catalog changes to commit."
    if changed_names:
        title = "Publish " + ", ".join(changed_names[:5])
        if len(changed_names) > 5:
            title += f" (+{len(changed_names) - 5} more)"
    else:
        title = "Refresh Omarchy skills catalog"
    git(["commit", "-m", title + "\n\nGenerated by scripts/publish.py."], cwd=paths.root)
    if not push:
        return f"Committed: {title}"
    pushed = git(["push", "origin", "HEAD"], cwd=paths.root, check=False)
    if pushed.returncode != 0:
        raise PublishError(pushed.stderr.strip() or pushed.stdout.strip() or "git push failed")
    return f"Pushed: {title}"


def acquire_lock() -> int:
    LOCK_DIR.mkdir(parents=True, exist_ok=True)
    fd = os.open(LOCK_PATH, os.O_CREAT | os.O_RDWR, 0o644)
    try:
        import fcntl

        fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except BlockingIOError as exc:
        os.close(fd)
        raise PublishError("another publish run is in progress") from exc
    return fd


def iter_committed_skill_dirs(paths: CatalogPaths) -> list[Path]:
    if not paths.skills.is_dir():
        raise PublishError("skills/ is missing")
    return sorted(
        [
            child
            for child in paths.skills.iterdir()
            if child.is_dir() and (child / "SKILL.md").is_file()
        ],
        key=lambda item: item.name,
    )


def scan_catalog_tree(paths: CatalogPaths) -> None:
    if not paths.skills.is_dir():
        raise PublishError("skills/ is missing")
    for path in paths.skills.rglob("*"):
        if not path.is_file():
            continue
        if path.suffix.lower() not in TEXT_SUFFIXES and path.name != "SKILL.md":
            continue
        text = path.read_text(encoding="utf-8")
        hits = secret_hits(text)
        if hits:
            raise PublishError(f"{path.relative_to(paths.root)} contains private material: {hits[0]}")
        if path.name != "SKILL.md":
            continue
        frontmatter, _ = split_frontmatter(text)
        name = path.parent.name
        if name in NEVER_PUBLISH:
            raise PublishError(f"never-publish skill committed: {name}")
        skill_name = (frontmatter.get("name") or "").strip()
        if not skill_name:
            raise PublishError(f"{path.relative_to(paths.root)} is missing required frontmatter field 'name'")
        if skill_name != name:
            raise PublishError(
                f"{path.relative_to(paths.root)} name {skill_name!r} does not match directory {name!r}"
            )
        description = (frontmatter.get("description") or "").strip()
        if not description:
            raise PublishError(
                f"{path.relative_to(paths.root)} is missing required frontmatter field 'description'"
            )
        if frontmatter.get("catalog") != "public":
            raise PublishError(
                f"{path.relative_to(paths.root)} must set catalog: public in the committed export"
            )


def check_catalog_consistency(paths: CatalogPaths) -> None:
    """Validate committed skills, catalog.json, and generated README/JOURNAL blocks."""
    scan_catalog_tree(paths)
    skill_dirs = iter_committed_skill_dirs(paths)
    if not paths.catalog.is_file():
        raise PublishError("catalog.json is missing")
    try:
        catalog = json.loads(paths.catalog.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        raise PublishError(f"catalog.json is not valid JSON: {exc}") from exc
    entries = catalog.get("skills")
    if not isinstance(entries, list):
        raise PublishError("catalog.json is missing a skills list")

    disk_names = [path.name for path in skill_dirs]
    catalog_names = [entry.get("name") for entry in entries]
    if any(not isinstance(name, str) or not name for name in catalog_names):
        raise PublishError("catalog.json contains a skill entry without a name")
    if sorted(disk_names) != sorted(catalog_names):
        raise PublishError(
            "catalog.json skills do not match skills/: "
            f"disk={disk_names} catalog={sorted(catalog_names)}"
        )
    if catalog_names != sorted(catalog_names):
        raise PublishError("catalog.json skills must be sorted by name")

    by_name = {entry["name"]: entry for entry in entries}
    for skill_dir in skill_dirs:
        name = skill_dir.name
        entry = by_name[name]
        text = (skill_dir / "SKILL.md").read_text(encoding="utf-8")
        frontmatter, _ = split_frontmatter(text)
        digest = hashlib.sha256(text.encode("utf-8")).hexdigest()
        expected_path = f"skills/{name}/SKILL.md"
        if entry.get("path") != expected_path:
            raise PublishError(f"catalog.json path for {name} should be {expected_path!r}")
        if entry.get("sha256") != digest:
            raise PublishError(f"catalog.json sha256 for {name} does not match skills/{name}/SKILL.md")
        if entry.get("description", "").strip() != frontmatter.get("description", "").strip():
            raise PublishError(f"catalog.json description for {name} does not match SKILL.md frontmatter")
        for field in ("added", "updated"):
            value = entry.get(field)
            if not isinstance(value, str) or not re.fullmatch(r"\d{4}-\d{2}-\d{2}", value or ""):
                raise PublishError(f"catalog.json {field} for {name} must be YYYY-MM-DD")

    if not paths.readme.is_file():
        raise PublishError("README.md is missing")
    if not paths.journal.is_file():
        raise PublishError("JOURNAL.md is missing")
    expected_table = render_skills_table(entries)
    actual_table = marked_block_inner(paths.readme.read_text(encoding="utf-8"), SKILLS_MARK_START, SKILLS_MARK_END)
    if actual_table != expected_table:
        raise PublishError("README.md catalog table does not match catalog.json; run scripts/publish.py")
    expected_history = render_history(entries)
    actual_history = marked_block_inner(
        paths.journal.read_text(encoding="utf-8"), HISTORY_MARK_START, HISTORY_MARK_END
    )
    if actual_history != expected_history:
        raise PublishError("JOURNAL.md catalog history does not match catalog.json; run scripts/publish.py")


def publish(
    source_dirs: list[Path],
    home: str,
    commit: bool,
    push: bool,
    dry_run: bool,
    paths: CatalogPaths | None = None,
) -> dict:
    paths = paths or CatalogPaths(REPO_ROOT)
    previous = {item["name"]: item for item in load_previous_catalog(paths).get("skills", [])}
    selected: list[tuple[str, Path]] = []
    skipped: dict[str, str] = {}
    for name, skill_dir in iter_skill_dirs(source_dirs):
        text = (skill_dir / "SKILL.md").read_text(encoding="utf-8")
        frontmatter, _ = split_frontmatter(text)
        reason = should_publish(name, skill_dir, frontmatter)
        if reason:
            skipped[name] = reason
            continue
        selected.append((name, skill_dir))

    selected_names = {name for name, _ in selected}
    removed = (
        [
            path
            for path in paths.skills.iterdir()
            if path.is_dir() and path.name not in selected_names
        ]
        if paths.skills.is_dir()
        else []
    )

    if dry_run:
        return {
            "publish": [name for name, _ in selected],
            "skip": skipped,
            "remove": [path.name for path in removed],
        }

    paths.skills.mkdir(parents=True, exist_ok=True)
    for stale in removed:
        for child in sorted(stale.rglob("*"), reverse=True):
            if child.is_file() or child.is_symlink():
                child.unlink()
            elif child.is_dir():
                child.rmdir()
        stale.rmdir()

    entries: list[dict] = []
    changed: list[str] = []
    for name, skill_dir in selected:
        dest = paths.skills / name
        copy_skill(skill_dir, dest, home)
        entry = skill_entry(name, dest, previous.get(name, {}))
        if previous.get(name, {}).get("sha256") != entry["sha256"]:
            changed.append(name)
        entries.append(entry)

    entries.sort(key=lambda item: item["name"])
    if changed or removed or not previous:
        write_catalog(paths, entries)
        update_documents(paths, entries)
    scan_catalog_tree(paths)

    message = "Catalog already up to date." if not (changed or removed or not previous) else "Catalog written."
    if commit and (changed or removed or not previous):
        message = commit_and_push(paths, changed or [name for name, _ in selected], push=push)
    elif commit:
        message = "No catalog changes to commit."
    return {
        "publish": [name for name, _ in selected],
        "changed": changed,
        "skip": skipped,
        "remove": [path.name for path in removed],
        "message": message,
    }


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--source",
        action="append",
        type=Path,
        help="Skill source directory (repeatable). Defaults to Agent-Memory, .grok, and ~/.agents.",
    )
    parser.add_argument("--commit", action="store_true", help="Commit catalog output if it changed.")
    parser.add_argument("--push", action="store_true", help="Push HEAD to origin after committing.")
    parser.add_argument("--dry-run", action="store_true", help="Print the planned publish set and exit.")
    parser.add_argument(
        "--check",
        action="store_true",
        help=(
            "Validate committed skills: frontmatter, secrets, and consistency of "
            "catalog.json with the README/JOURNAL catalog blocks. Does not read local sources."
        ),
    )
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    if args.check:
        try:
            check_catalog_consistency(CatalogPaths(REPO_ROOT))
        except PublishError as exc:
            print(f"error: {exc}", file=sys.stderr)
            return 1
        print("Catalog check passed.")
        return 0

    fd = acquire_lock()
    try:
        result = publish(
            source_dirs=[path.expanduser() for path in (args.source or default_source_dirs())],
            home=str(Path.home()),
            commit=args.commit,
            push=args.push,
            dry_run=args.dry_run,
        )
        print(json.dumps(result, indent=2, sort_keys=True))
        return 0
    except PublishError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    finally:
        os.close(fd)


if __name__ == "__main__":
    sys.exit(main())
