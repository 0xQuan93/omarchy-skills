---
name: omarchy-skill-catalog
description: >
  Publish and update the public Omarchy skills catalog whenever a reusable
  agent skill is created or edited. Use when creating a new skill, adding
  catalog: public, publishing Omarchy skills, updating the skills journal,
  or running /omarchy-skill-catalog. Triggers: new skill, create skill,
  publish skill, omarchy-skills repo, skill catalog, portfolio of skills.
catalog: public
---

# Public Omarchy skill catalog

The public catalog lives in a git clone of `omarchy-skills` (default
`~/Work/omarchy-skills`). It is a shareable skill library and a learning
journal. Local working copies stay where agents already load them; the
publisher copies opted-in skills into the catalog after sanitizing private
detail.

## When this skill MUST be used

After creating or materially editing any agent skill, decide catalog
membership before ending the task. Do not wait to be asked to publish a
skill that is already marked `catalog: public`.

## Decide public vs private

Publish only when all of these are true:

- The skill teaches a reusable Omarchy (or Omarchy-adjacent agent) workflow
  that someone else could follow on their machine.
- It contains no secrets, tokens, private overlay internals, or memory-vault
  rules.
- Private absolute paths either are not required or will sanitize cleanly
  to `~`.

Never publish:

- `shared-memory`
- `zephyr-local`
- Vendor skills whose real path is under `/usr/share/` (including Omarchy's
  shipped `omarchy` and `diagnose-crash`)
- Skills that only work because of one machine's companion overlay, identity,
  or private notebook

Default is private. Absence of `catalog: public` means do not publish.

## Author the local skill

Write the working copy where your agents already load skills. On this
machine that is usually:

```text
~/Work/Agent-Memory/skills/<name>/SKILL.md
```

Also valid: `~/.agents/skills/<name>/SKILL.md`, or a Grok project skill at
`<repo>/.grok/skills/<name>/SKILL.md`. Put `catalog: public` in the YAML
frontmatter when the skill should be exported. Keep the working copy
specific enough for local agents; the publisher rewrites `$HOME` to `~`
and strips session-note links.

Link the local skill into agent skill directories only when discovery needs
it. Do not replace Omarchy's shipped `omarchy` or `diagnose-crash` symlinks.
Do not install the sanitized catalog copy over a more specific local skill.

## Publish

From the catalog clone:

```bash
python3 scripts/publish.py --commit --push
```

`--check` only scans the committed catalog (used in CI). `--dry-run` prints
what would change. The script refuses to write if sanitizing leaves home
directories, private keys, or token patterns in the output.

A systemd user watcher (`./install.sh --watch`) republishes when opted-in
`SKILL.md` files change. If the watcher is not installed, running the
publisher from this skill is the update.

After a successful publish, record the public repo path and which skills
changed in the session note. Do not claim a GitHub push succeeded without
the command output.

## Journal

The catalog's `JOURNAL.md` is the public progress log. When a new skill is
first published, the publisher records it in the generated history block.
If the work produced a durable, non-private learning that is not already
in that journal, add a short dated paragraph to the handwritten learning
log — what was verified, not a transcript.
