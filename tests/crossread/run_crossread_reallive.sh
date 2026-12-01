#!/usr/bin/env bash
# Read-only RealLive cross-read of a localization override.
#
# Usage: run_crossread_reallive.sh <override-dir|scenario|Seen.txt>
#
# The probe compiles the CrySirror RealLive VM modules (no engine tree is
# modified; build output stays in the shared crossread cache) and decodes the
# artifact the way the engine does on boot. Exit 0 means every scenario
# decompressed, every bytecode element decoded and every jump target resolved.
set -euo pipefail

if [[ $# -ne 1 ]]; then
    echo "usage: $0 <override-dir|scenario|Seen.txt>" >&2
    exit 2
fi
TARGET="$1"
if [[ ! -e "$TARGET" ]]; then
    echo "crossread-reallive: path does not exist: $TARGET" >&2
    exit 2
fi

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
ROOT="$(cd "$SCRIPT_DIR/../.." && pwd)"
# shellcheck source=tests/crossread/common.sh
. "$SCRIPT_DIR/common.sh"
PROBE_SRC="$SCRIPT_DIR/reallive/probe"

if [[ ! -d "$CRYSIRROR_ROOT/crates/crysirror-reallive/src/vm" ]]; then
    echo "crossread-reallive: CrySirror RealLive sources not found under $CRYSIRROR_ROOT" >&2
    exit 3
fi
if ! crossread_select_toolchain; then
    echo "crossread-reallive: no cargo/rustc >= $(crossread_required_version) found; the Rust reader cannot be linked" >&2
    exit 3
fi

CACHE=$(crossread_cache_dir reallive) || exit 3
TARGET_DIR=$(crossread_target_dir) || exit 3
mkdir -p "$CACHE/src"
crossread_render "$PROBE_SRC/Cargo.toml" "$CACHE/Cargo.toml" "$CRYSIRROR_ROOT" || exit 3
crossread_render "$PROBE_SRC/src/main.rs" "$CACHE/src/main.rs" "$CRYSIRROR_ROOT" || exit 3
if grep -q '@CRYSIRROR@' "$CACHE/Cargo.toml" "$CACHE/src/main.rs"; then
    echo "crossread-reallive: probe rendering left an unresolved placeholder" >&2
    exit 3
fi

if ! crossread_build "$CACHE/Cargo.toml" "$TARGET_DIR" "$CACHE/build.log"; then
    echo "crossread-reallive: probe build failed (log: $CACHE/build.log)" >&2
    tail -n 20 "$CACHE/build.log" >&2
    exit 3
fi

exec "$TARGET_DIR/release/reallive-crossread" "$TARGET"
