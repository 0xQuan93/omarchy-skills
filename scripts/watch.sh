#!/usr/bin/env bash
# Recursively watch opted-in skill sources and republish the public catalog.
set -euo pipefail

repo_root="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
state_dir="${XDG_STATE_HOME:-$HOME/.local/state}/omarchy-skills"
log_file="$state_dir/watch.log"
mkdir -p "$state_dir"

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

publish() {
  echo "$(date -Iseconds) publish" >>"$log_file"
  /usr/bin/python3 "$repo_root/scripts/publish.py" --commit --push >>"$log_file" 2>&1 || \
    echo "$(date -Iseconds) publish failed: $?" >>"$log_file"
}

debounce_pid=""
queue_publish() {
  if [[ -n $debounce_pid ]] && kill -0 "$debounce_pid" 2>/dev/null; then
    kill "$debounce_pid" 2>/dev/null || true
    wait "$debounce_pid" 2>/dev/null || true
  fi
  (
    sleep 2
    publish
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
