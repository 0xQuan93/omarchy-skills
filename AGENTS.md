# Agent notes

This repository is the public export of opted-in Omarchy agent skills.

- Source of truth for working copies is the author's local skill directories,
  not `skills/` in this clone.
- Run `python3 scripts/publish.py` to regenerate the catalog. Use `--commit
  --push` only when the export should go to GitHub.
- Never add `shared-memory`, `zephyr-local`, or anything from `/usr/share/`.
- Do not put secrets, private overlay files, or unpublished session notes in
  this tree.
- Keep `README.md` and `JOURNAL.md` handwritten sections intact; only the
  `<!-- catalog:... -->` blocks are generated.
