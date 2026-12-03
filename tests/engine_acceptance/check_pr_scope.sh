#!/usr/bin/env bash
# PR scope gate for the QLIE hardening branch (design D6/D7).
# Exact allowlist: QLIE adapter crate, authorized shared-scene files, docs/ and
# root-level Markdown. Exit 0 in scope, 1 out of scope or empty diff, 2 base ref missing.
set -euo pipefail
ENGINE=${1:-${CRYSIRROR_SOURCE:-$HOME/.pc2android/crysirror}}
BASE=${PR_BASE_REF:-origin/main}
if ! git -C "$ENGINE" rev-parse --verify --quiet "$BASE" >/dev/null; then
  echo "scope gate: base ref $BASE missing in $ENGINE" >&2
  exit 2
fi
files=$(git -C "$ENGINE" diff --name-only "$BASE"...HEAD)
if [ -z "$files" ]; then
  echo "scope gate: empty diff against $BASE (nothing to submit)" >&2
  exit 1
fi
bad=0
while IFS= read -r file; do
  [ -z "$file" ] && continue
  case "$file" in
    crates/crysirror-qlie/*) continue ;;
    crates/crysirror-scene/src/ui.rs) continue ;;
    crates/crysirror-scene/src/layer.rs) continue ;;
    docs/*) continue ;;
  esac
  # Root-level Markdown only (README.md, AGENTS.md, ...): `*.md` in a plain case
  # pattern also matches crates/x/notes.md, which would let in-scope-looking
  # paths justify changes anywhere in the tree.
  if [[ "$file" == *.md && "$file" != */* ]]; then
    continue
  fi
  echo "scope violation: $file" >&2
  bad=1
done <<< "$files"
exit "$bad"
