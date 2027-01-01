# Contributing

This catalog is generated from opted-in local skills. Do not hand-edit files
under `skills/` unless you are fixing a sanitizer bug; they will be overwritten
on the next publish.

## Add a skill

1. Write `SKILL.md` with YAML frontmatter (`name`, `description`).
2. Put `catalog: public` in that frontmatter only if other Omarchy users can
   follow the workflow on their machine.
3. Keep secrets, tokens, companion-overlay internals, and memory-vault rules
   out of the file.
4. From this clone, run `python3 scripts/publish.py --commit --push`.
   `./install.sh --watch` installs a user service that does this when
   `SKILL.md` files change.

Never-publish names: `shared-memory`, `zephyr-local`. Vendor trees under
`/usr/share/` are skipped even when marked public.

## What the publisher changes

- `$HOME` becomes `~`
- Markdown links into `sessions/` or `Agent-Memory/sessions/` keep their link
  text and lose the URL
- A short list of first-person machine phrases is generalized
- Leftover `/home/...` paths, GitHub tokens, or private keys fail the run

Handwritten journal entries belong in the learning-log section of
`JOURNAL.md`. The catalog-history block between HTML comments is generated.

## Tests

```bash
bash -n install.sh
bash -n scripts/watch.sh
python3 -m unittest discover -s tests -v
python3 scripts/publish.py --check
```

`--check` (also run in CI) validates the committed export only: required
`SKILL.md` frontmatter (`name`, `description`, `catalog: public`), no private
material, and that `catalog.json` matches `skills/` plus the generated
`README.md` / `JOURNAL.md` catalog blocks. It does not read local source
skill directories. `tests/test_install.py` exercises `install.sh` against a
temporary `$HOME` (symlinks, dry-run, protected names, invalid skill slugs,
`--uninstall`, and `--watch --no-push` unit rendering).
`tests/test_watch.py` covers `scripts/watch.sh` one-shot / offline flags
(`--once`, `--dry-run`, `--no-commit`, `--no-push`) and the missing
`inotifywait` failure path without needing a live watch loop.

## Watcher notes

`./install.sh --watch` installs a systemd user unit that runs
`scripts/watch.sh` (commit + push by default). Install a local-only watcher
that commits without pushing:

```bash
./install.sh --watch --no-link --no-push
```

For a one-shot refresh without network:

```bash
scripts/watch.sh --once --no-push
```

`--once` does not need `inotify-tools`. The long-running watcher does, and
exits with a clear error if `inotifywait` is missing. Reverse install with
`./install.sh --uninstall` (skill links) and
`./install.sh --uninstall --watch --no-link` (watcher units). Uninstall only
removes symlinks that resolve into this clone.
