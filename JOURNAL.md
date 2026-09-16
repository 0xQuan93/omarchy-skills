# Journal

A public progress log of Omarchy skills and the desktop craft behind them.
Private notebook entries, companion-overlay internals, and unpublished drafts
do not belong here. Dates are when the learning was verified on this machine.

## Learning log

### 2026-09-16 — A catalog instead of a pile of notes

Agent skills only help other people if they can be found, installed, and
updated. This repository is that surface: opted-in `SKILL.md` files, a
generated catalog table, and a publisher that sanitizes `$HOME` and refuses
to ship private paths. Official Omarchy skills stay with the distribution.
Machine-only overlay notes stay private.

### 2026-09-15 — Native widgets still need a restart sometimes

Quickshell hot-reload is real, and it is not a proof of success. An omitted
QML import failed the first hot load of a bar widget; syntax checks had not
caught the runtime hole. Backup directories must live outside plugin
discovery, or the shell will try to load the backup as a plugin. Visual
acceptance after `omarchy restart shell` is still the honest check.

### 2026-09-14 — Read user files, do not vacuum them

A native writing room that lists drafts should read them in place. Copying
or moving someone's documents into a plugin tree is a different product, and
the wrong one. Source/install parity, helper tests, and live IPC still
matter after the UI looks right.

### 2026-09-13 — Themes are a registry, plugins are a marketplace

A finished theme needs a collision-free install slug, a validator-clean
tree, and artwork provenance written down. Official third-party art is not
automatically redistributable. Theme submission and plugin marketplace
review are separate queues; passing a local validator is not a listing.

### 2026-09-12 — Design-system widgets, not color-matched rectangles

Native Omarchy UI means `qs.Ui.Button`, `qs.Ui.BorderSurface`, `Style`
spacing/typography, and `Color` roles — not a `Rectangle` with a copied
hex. `PopupCard` needs a bar and an anchor; an independent desktop overlay
wants `PanelWindow` plus the shared surfaces. `python3 -B` when probing
installed plugin Python, otherwise bytecode writes retrigger hot reload.
`ok` from a service IPC is handled; `unhandled` can still exit zero.

### 2026-09-10 — First-party IPC before extra dependencies

Inspect the installed Omarchy services before adding playerctl, extra
dispatch strings, or a new daemon. Workspace focus on this generation is
Lua `hl.dsp.focus({ workspace = "e+1" })` / `e-1`. Reminder cancellation
has to stop the listed timer; the service may not be loaded before the
first firing.

### 2026-09-09 — Never edit `/usr/share/omarchy`

User-owned plugins and config live under `~/.config/`. Packaged files come
back on the next `omarchy update`. Clone a built-in plugin before changing
it. If a renamed QML entry point logs `File name case mismatch` and keeps
serving old code, `omarchy restart shell` clears the instance cache; do not
assume a systemd journal unit exists for the shell.

### 2026-09-08 — Public extras have to be portable

A public plugin collection cannot carry home paths, personal reading lists,
or hardcoded identity. Preview-by-default installers, timestamped backups,
and XDG config/data/state directories are the difference between a gift and
a footgun.

## Catalog history

<!-- catalog:history:start -->
- **2026-09-16** — `omarchy-skill-catalog`
- **2026-09-16** — `omarchy-native-desktop`
- **2026-09-16** — `local-data-art`
<!-- catalog:history:end -->
