#!/usr/bin/env bash
# Recursively watch opted-in skill sources and republish the public catalog.
set -euo pipefail

repo_root="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
state_dir="${XDG_STATE_HOME:-$HOME/.local/state}/omarchy-skills"
log_file="$state_dir/watch.log"
once=0
dry_run=0
do_commit=1
do_push=1

usage() {
  cat <<'EOF'
Usage: scripts/watch.sh [--once] [--no-push] [--no-commit] [--dry-run]

Watch local SKILL.md trees and republish into this catalog clone.
Defaults match the systemd watcher: commit and push when something changes.

  --once       Run one publish cycle and exit (no inotifywait required).
  --no-push    Commit locally only; skip git push (offline-friendly).
  --no-commit  Write the catalog without git commit or push.
  --dry-run    Print the planned publish set; write nothing.
EOF
}

while [[ $# -gt 0 ]]; do
  case "$1" in
    --once) once=1 ;;
    --no-push) do_push=0 ;;
    --no-commit) do_commit=0; do_push=0 ;;
    --dry-run) dry_run=1; do_commit=0; do_push=0 ;;
    -h|--help) usage; exit 0 ;;
    --*) echo "unknown option: $1" >&2; usage >&2; exit 2 ;;
    *) echo "unexpected argument: $1" >&2; usage >&2; exit 2 ;;
  esac
  shift
done

mkdir -p "$state_dir"

if [[ -x /usr/bin/python3 ]]; then
  python=/usr/bin/python3
elif command -v python3 >/dev/null 2>&1; then
  python="$(command -v python3)"
else
  echo "python3 not found" >&2
  exit 1
fi

sources=()
for dir in \
  "$HOME/Work/Agent-Memory/skills" \
  "$HOME/Work/.grok/skills" \
  "$HOME/.agents/skills"; do
  if [[ -d $dir ]]; then
    sources+=("$dir")
  fi
done

if [[ ${#sources[@]} -eq 0 ]]; then
  echo "no skill source directories found" >&2
  exit 0
fi

publish_args=()
if [[ $dry_run -eq 1 ]]; then
  publish_args+=(--dry-run)
else
  if [[ $do_commit -eq 1 ]]; then
    publish_args+=(--commit)
  fi
  if [[ $do_push -eq 1 ]]; then
    publish_args+=(--push)
  fi
fi

publish() {
  echo "$(date -Iseconds) publish ${publish_args[*]:-}" >>"$log_file"
  # Capture status before any other command; a failed `if cmd` resets $?.
  set +e
  "$python" "$repo_root/scripts/publish.py" ${publish_args[@]+"${publish_args[@]}"} >>"$log_file" 2>&1
  status=$?
  set -e
  if [[ $status -ne 0 ]]; then
    echo "$(date -Iseconds) publish failed: $status" >>"$log_file"
  fi
  return "$status"
}

if [[ $once -eq 1 ]]; then
  publish
  exit $?
fi

if ! command -v inotifywait >/dev/null 2>&1; then
  echo "inotifywait not found (install inotify-tools), or use: $0 --once" >&2
  exit 1
fi

debounce_pid=""
queue_publish() {
  if [[ -n $debounce_pid ]] && kill -0 "$debounce_pid" 2>/dev/null; then
    kill "$debounce_pid" 2>/dev/null || true
    wait "$debounce_pid" 2>/dev/null || true
  fi
  (
    sleep 2
    publish || true
  ) &
  debounce_pid=$!
}

echo "$(date -Iseconds) watching ${sources[*]}" >>"$log_file"

while read -r path event; do
  echo "$(date -Iseconds) $event $path" >>"$log_file"
  queue_publish
done < <(
  inotifywait -m -r \
    -e close_write,create,moved_to,delete \
    --format '%w%f %e' \
    --include 'SKILL\.md$' \
    "${sources[@]}"
)
