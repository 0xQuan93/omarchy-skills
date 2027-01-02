#!/usr/bin/env bash
# Install public catalog skills into local agent skill directories.
set -euo pipefail

repo_root="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
skills_root="$repo_root/skills"
watch=0
dry_run=0
link_skills=1
do_push=1
uninstall=0
selected=()

usage() {
  cat <<'EOF'
Usage: ./install.sh [--watch] [--no-push] [--dry-run] [skill-name ...]
       ./install.sh --uninstall [--watch] [--dry-run] [skill-name ...]

Symlink catalog skills into ~/.agents/skills, ~/.claude/skills,
~/.codex/skills, ~/.pi/agent/skills, and ~/.hermes/skills when those
directories exist or can be created. Omarchy's shipped omarchy and
diagnose-crash skills are never replaced.

  --watch       Also install a systemd --user watcher that republishes
                opted-in local skills into this clone when SKILL.md files
                change. With --uninstall, remove those watcher units.
  --no-push     With --watch, install a local-only watcher (commit, no
                git push). Offline-friendly; matches scripts/watch.sh
                --no-push.
  --no-link     Skip skill symlinks (useful with --watch).
  --uninstall   Remove catalog skill symlinks that point into this clone.
                With --watch, also stop and remove the watcher units.
  --dry-run     Print planned changes without writing.
EOF
}

valid_skill_name() {
  # Catalog skill dirs are simple slugs; reject path traversal and odd names.
  [[ $1 =~ ^[a-zA-Z0-9][a-zA-Z0-9_-]*$ ]]
}

while [[ $# -gt 0 ]]; do
  case "$1" in
    --watch) watch=1 ;;
    --no-link) link_skills=0 ;;
    --no-push) do_push=0 ;;
    --uninstall) uninstall=1 ;;
    --dry-run) dry_run=1 ;;
    -h|--help) usage; exit 0 ;;
    --*) echo "unknown option: $1" >&2; usage >&2; exit 2 ;;
    *) selected+=("$1") ;;
  esac
  shift
done

if [[ $do_push -eq 0 && $watch -eq 0 ]]; then
  echo "--no-push requires --watch" >&2
  usage >&2
  exit 2
fi

if [[ $uninstall -eq 1 ]]; then
  if [[ $link_skills -eq 0 && $watch -eq 0 ]]; then
    echo "nothing to do: --uninstall --no-link requires --watch" >&2
    usage >&2
    exit 2
  fi
elif [[ $link_skills -eq 0 && $watch -eq 0 ]]; then
  echo "nothing to do: --no-link requires --watch" >&2
  usage >&2
  exit 2
fi

if [[ $link_skills -eq 1 && ! -d $skills_root ]]; then
  echo "skills/ is missing in $repo_root" >&2
  exit 1
fi

protected=(omarchy diagnose-crash)
is_protected() {
  local name="$1"
  local item
  for item in "${protected[@]}"; do
    [[ $item == "$name" ]] && return 0
  done
  return 1
}

skill_dirs=()
if [[ $link_skills -eq 1 ]]; then
  if [[ ${#selected[@]} -eq 0 ]]; then
    while IFS= read -r dir; do
      skill_dirs+=("$dir")
    done < <(find "$skills_root" -mindepth 1 -maxdepth 1 -type d | sort)
  else
    for name in "${selected[@]}"; do
      if ! valid_skill_name "$name"; then
        echo "invalid skill name: $name" >&2
        exit 1
      fi
      if [[ ! -f $skills_root/$name/SKILL.md ]]; then
        echo "unknown skill: $name" >&2
        exit 1
      fi
      skill_dirs+=("$skills_root/$name")
    done
  fi
fi

agent_dirs=(
  "$HOME/.agents/skills"
  "$HOME/.claude/skills"
  "$HOME/.codex/skills"
  "$HOME/.pi/agent/skills"
  "$HOME/.hermes/skills"
)

link_skill() {
  local source="$1"
  local dest="$2"
  local name
  name="$(basename "$source")"
  if is_protected "$name"; then
    echo "skip protected $dest"
    return
  fi
  if [[ -e $dest || -L $dest ]]; then
    if [[ -L $dest && $(readlink -f "$dest") == $(readlink -f "$source") ]]; then
      echo "ok $dest"
      return
    fi
    if [[ -L $dest ]]; then
      echo "replace symlink $dest"
      [[ $dry_run -eq 1 ]] && return
      ln -sfn "$source" "$dest"
      return
    fi
    echo "skip existing non-symlink $dest" >&2
    return
  fi
  echo "link $dest -> $source"
  [[ $dry_run -eq 1 ]] && return
  mkdir -p "$(dirname "$dest")"
  ln -sfn "$source" "$dest"
}

unlink_skill() {
  local source="$1"
  local dest="$2"
  local name
  name="$(basename "$source")"
  if is_protected "$name"; then
    echo "skip protected $dest"
    return
  fi
  if [[ ! -e $dest && ! -L $dest ]]; then
    echo "absent $dest"
    return
  fi
  if [[ ! -L $dest ]]; then
    echo "skip existing non-symlink $dest" >&2
    return
  fi
  if [[ $(readlink -f "$dest") != $(readlink -f "$source") ]]; then
    echo "skip foreign symlink $dest" >&2
    return
  fi
  echo "unlink $dest"
  [[ $dry_run -eq 1 ]] && return
  rm -f "$dest"
}

if [[ $uninstall -eq 1 ]]; then
  if [[ ${#skill_dirs[@]} -gt 0 ]]; then
    for source in "${skill_dirs[@]}"; do
      name="$(basename "$source")"
      [[ -f $source/SKILL.md ]] || continue
      for agent_dir in "${agent_dirs[@]}"; do
        unlink_skill "$source" "$agent_dir/$name"
      done
    done
  fi
else
  if [[ ${#skill_dirs[@]} -gt 0 ]]; then
    for source in "${skill_dirs[@]}"; do
      name="$(basename "$source")"
      [[ -f $source/SKILL.md ]] || continue
      for agent_dir in "${agent_dirs[@]}"; do
        link_skill "$source" "$agent_dir/$name"
      done
    done
  fi
fi

if [[ $watch -eq 1 ]]; then
  publish_unit_in="$repo_root/systemd/omarchy-skills-publish.service.in"
  watch_unit_in="$repo_root/systemd/omarchy-skills-watch.service.in"
  unit_dir="$HOME/.config/systemd/user"
  publish_unit="$unit_dir/omarchy-skills-publish.service"
  watch_unit="$unit_dir/omarchy-skills-watch.service"

  if [[ $uninstall -eq 1 ]]; then
    echo "remove watcher units in $unit_dir"
    if [[ $dry_run -eq 0 ]]; then
      if command -v systemctl >/dev/null 2>&1; then
        systemctl --user disable --now omarchy-skills-watch.service >/dev/null 2>&1 || true
        systemctl --user disable --now omarchy-skills-publish.path >/dev/null 2>&1 || true
        systemctl --user disable --now omarchy-skills-publish.service >/dev/null 2>&1 || true
      fi
      rm -f "$watch_unit" "$publish_unit" "$unit_dir/omarchy-skills-publish.path"
      if command -v systemctl >/dev/null 2>&1; then
        systemctl --user daemon-reload >/dev/null 2>&1 || true
      fi
    fi
  else
    if [[ ! -f $publish_unit_in || ! -f $watch_unit_in ]]; then
      echo "systemd unit templates missing under $repo_root/systemd" >&2
      exit 1
    fi
    watch_args=""
    publish_args="--commit --push"
    if [[ $do_push -eq 0 ]]; then
      watch_args=" --no-push"
      publish_args="--commit"
      echo "install local-only watcher units in $unit_dir"
    else
      echo "install watcher units in $unit_dir"
    fi
    if [[ $dry_run -eq 0 ]]; then
      mkdir -p "$unit_dir"
      sed "s|@REPO@|$repo_root|g; s|@HOME@|$HOME|g; s|@PUBLISH_ARGS@|$publish_args|g" \
        "$publish_unit_in" \
        >"$publish_unit"
      sed "s|@REPO@|$repo_root|g; s|@HOME@|$HOME|g; s|@WATCH_ARGS@|$watch_args|g" \
        "$watch_unit_in" \
        >"$watch_unit"
      if command -v systemctl >/dev/null 2>&1; then
        systemctl --user disable --now omarchy-skills-publish.path >/dev/null 2>&1 || true
        rm -f "$unit_dir/omarchy-skills-publish.path"
        systemctl --user daemon-reload
        # enable --now does not restart an already-active unit; watch.sh
        # freezes publish flags at startup, so restart after rewriting the
        # unit so --no-push / push mode changes take effect immediately.
        systemctl --user enable omarchy-skills-watch.service
        systemctl --user restart omarchy-skills-watch.service
      else
        echo "systemctl not found; wrote unit files only" >&2
      fi
    fi
  fi
fi
