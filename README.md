# Omarchy Skills

A public catalog of agent skills I learned and wrote while living on
[Omarchy](https://omarchy.org/). Each skill is a reusable workflow for coding
agents (Codex, Claude, Grok, Pi, Hermes, and anything else that loads
`SKILL.md`). This repository is also a journal: a record of what broke, what I
verified, and what I would tell my past self.

Maintained by [0xQuan93](https://github.com/0xQuan93). Independent community
work, not an official Omarchy product. MIT licensed.

## Install

```bash
git clone https://github.com/0xQuan93/omarchy-skills.git
cd omarchy-skills
./install.sh
```

That symlinks the catalog into `~/.agents/skills`, `~/.claude/skills`,
`~/.codex/skills`, `~/.pi/agent/skills`, and `~/.hermes/skills` when those
trees exist or can be created. Omarchy's shipped `omarchy` and `diagnose-crash`
skills are never replaced.

Install one skill:

```bash
./install.sh omarchy-native-desktop
```

Remove catalog symlinks that point into this clone (never deletes real skill
trees or foreign links):

```bash
./install.sh --uninstall
./install.sh --uninstall omarchy-native-desktop
```

## Skills

<!-- catalog:skills:start -->
| Skill | What it teaches | Added |
| --- | --- | --- |
| [`local-data-art`](skills/local-data-art/SKILL.md) | Turn measured data into explicitly artistic visuals and local-model prose for Omarchy desktop tools, while retaining source timestamps and uncertainty. | 2026-09-16 |
| [`omarchy-native-desktop`](skills/omarchy-native-desktop/SKILL.md) | Build or refine Omarchy desktop widgets with native Omarchy components and unified theme styling. | 2026-09-16 |
| [`omarchy-skill-catalog`](skills/omarchy-skill-catalog/SKILL.md) | Publish and update the public Omarchy skills catalog whenever a reusable agent skill is created or edited. | 2026-09-16 |
<!-- catalog:skills:end -->

Official Omarchy agent skills ship with the distribution under
`/usr/share/omarchy/default/agents/skills/`. Read those first for Hyprland,
theming, hooks, capture, plugins, and crash diagnosis. This catalog is the
layer on top: native widget craft, data-into-art, and how the catalog itself
stays current.

## Journal

The dated learning log is in [JOURNAL.md](JOURNAL.md). Catalog history (when
each public skill was first published) is generated there too.

Related public Omarchy work:

- [omarchy-extras](https://github.com/0xQuan93/omarchy-extras) — plugins, dashboard, media tools
- [omarchy-pixel-spirit](https://github.com/0xQuan93/omarchy-pixel-spirit) — native machine familiar
- [omarchy-sync-01-theme](https://github.com/0xQuan93/omarchy-sync-01-theme) — unofficial theme

## Keep a catalog updated

Local working skills stay in your own skill directories. Add this to a
skill's YAML frontmatter when it should be exported:

```yaml
catalog: public
```

Then, from this clone:

```bash
python3 scripts/publish.py --commit --push
```

The publisher copies opted-in skills, rewrites `$HOME` to `~`, strips
session-note links, refuses leftover private paths or tokens, regenerates the
table above, and records the skill in the journal history. Machine-only skills
(`shared-memory`, `zephyr-local`) and vendor skills under `/usr/share/` are
never exported, even if marked public.

To republish whenever a source skill changes:

```bash
./install.sh --watch --no-link
```

That installs a systemd user watcher on `SKILL.md` files under
`~/Work/Agent-Memory/skills`, `~/Work/.grok/skills`, and `~/.agents/skills`.
Agents that create a new reusable Omarchy skill should set `catalog: public`
and run the publisher; the watcher is the automatic fallback. The default
live unit commits and pushes. For a local-only watcher that commits without
network:

```bash
./install.sh --watch --no-link --no-push
```

For an offline one-shot refresh of this clone:

```bash
scripts/watch.sh --once --no-push
```

Remove the watcher units (and optionally skill links) with:

```bash
./install.sh --uninstall --watch --no-link
```

`--once` works without `inotify-tools`. The long-running watcher needs
`inotifywait` and refuses to start without it.

See [CONTRIBUTING.md](CONTRIBUTING.md).
