#!/usr/bin/env bash
# Make .claude/ self-contained: replace the symlinks that OpenSpec creates in
# .claude/skills/ (pointing to .agents/skills/) with real copies, then remove
# .agents/. Symlinks are not portable (Windows), so run this after every
# `openspec init` or `openspec update`.
set -euo pipefail
cd "$(dirname "$0")/.."
for link in .claude/skills/*; do
  if [ -L "$link" ]; then
    target="$(readlink -f "$link")"
    rm "$link"
    cp -r "$target" "$link"
  fi
done
rm -rf .agents
find .claude -type l | grep . && { echo "symlinks remain in .claude" >&2; exit 1; } || echo ".claude is self-contained"
