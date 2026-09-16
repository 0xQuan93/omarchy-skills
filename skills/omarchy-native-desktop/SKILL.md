---
name: omarchy-native-desktop
description: Build or refine Omarchy desktop widgets with native Omarchy components and unified theme styling. Use for Omarchy shell UI work; not generic websites or packaged Omarchy source development.
catalog: public
---

# Native desktop work

Follow the installed `omarchy` skill for system configuration, alongside this local design workflow. Current local choices take precedence.

## Use the installed design system

Read the relevant components under `/usr/share/omarchy/shell/Ui/` and tokens in `Commons/Style.qml`, `Color.qml`, and `Border.qml` before designing controls. Their APIs may change; inspect the installed version.

- Use `qs.Ui.Button` for shared hover, pressed, border, focus, and keyboard behavior. Set `focusable` where Tab navigation is appropriate.
- Use `qs.Ui.BorderSurface` with the relevant `Border` surface/control specification to preserve themed gradient and per-side borders. A plain `Rectangle.border.color` does not capture the full border system.
- Use `Style.font` typography, shared spacing or `Style.space`, `Style.cornerRadius`, and `Color` surface roles. Color matching alone is not native integration.
- `PopupCard` requires a bar and anchor; inspect its contract rather than substituting it for an independent desktop overlay. Native `PanelWindow` with shared surface components fits that case.
- Keep necessary original scientific imagery available with its scale intact; make it an optional source view when a unified default presentation is wanted. Label generated artwork as artwork.

## Install and verify

Maintain source in the workspace and install to user-owned plugin/config paths. Preserve unrelated shell entries and back up changed config. Never edit packaged Omarchy files for this workflow.

Validate manifest and QML syntax, then inspect the running widget: compact/full views, text fit, controls, actual theme, and relevant stale/error states. Syntax validation does not establish runtime success. Allow compositor layout to settle before capturing.

If rescan leaves old code visible, inspect the current Quickshell instance's `log.log` under `/run/user/<uid>/quickshell/by-id/`. In this installation, old QML and `File name case mismatch` persisted after an entry-point rename; `omarchy restart shell` cleared the cache. Use that recovery when evidence calls for it, not as a universal prerequisite. Do not assume a systemd journal unit exists for the shell.

Sandbox denial of the session bus or localhost is not proof the host service stopped. After an interrupted tool call, check completion and actual files before retrying. Build reviewable local changes before requesting required installation access; an earlier interruption does not grant approval or justify bypassing restrictions.

When diagnosing Python helpers inside an installed plugin directory, use `python3 -B` so bytecode writes do not trigger plugin hot reload. For event-driven sensing, compare actual state instead of invalidating work on every raw compositor event: repeated fullscreen/focus events can discard every valid asynchronous result. For native reminder cancellation, stop the specific listed timer; its service may not be loaded before the first firing. Verified in Wisp input/reminder work.

Verified example: a user-owned plugin tree (verified example: Earth Resonance). Evidence: native UI and AI session and runtime recovery.

## Native service tools

Inspect installed first-party service IPC before adding dependencies for desktop actions. In the verified Wisp integration, Omarchy already exposed `media` methods `play`, `pause`, `playPause`, `next` and read-only `status`; using them removed an unnecessary missing-playerctl failure. `ok` means handled, while `unhandled` is not successful execution even though the IPC command exits zero. Recheck the installed service implementation before building a bridge; do not assume old Hyprland dispatch strings still work. Current verified workspace actions use fixed `hl.dsp.focus({ workspace = "e+1" })` / `e-1` Lua expressions. Evidence: Wisp awareness and tools.
