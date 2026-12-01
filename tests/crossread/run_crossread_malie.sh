#!/usr/bin/env bash
# Read-only Malie cross-read probe: parse an override pack with CrySirror's
# Malie LIBP reader. Exit 0 iff the reader lists every member and decodes it.
#
#   run_crossread_malie.sh <override.pack>
#
# The probe binary is built once into the shared crossread cache from the
# sources beside this script; it never writes to the game tree or the CrySirror
# checkout.
set -euo pipefail

if [ "$#" -ne 1 ]; then
    echo "usage: $0 <override.pack>" >&2
    exit 2
fi

HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
ROOT="$(cd "$HERE/../.." && pwd)"
# shellcheck source=tests/crossread/common.sh
. "$HERE/common.sh"
PROBE="$HERE/malie/probe"

[ -f "$PROBE/Cargo.toml.template" ] || {
    echo "malie-crossread: probe manifest missing" >&2
    exit 2
}
[ -f "$PROBE/src/main.rs" ] || {
    echo "malie-crossread: probe source missing" >&2
    exit 2
}
[ -d "$CRYSIRROR_ROOT/crates/crysirror-formats-arc" ] || {
    echo "malie-crossread: CrySirror checkout not found at $CRYSIRROR_ROOT" >&2
    exit 2
}
if ! crossread_select_toolchain; then
    echo "malie-crossread: no cargo/rustc >= $(crossread_required_version) found" >&2
    exit 2
fi

CACHE=$(crossread_cache_dir malie) || exit 2
TARGET_DIR=$(crossread_target_dir) || exit 2
mkdir -p "$CACHE/src"
crossread_render "$PROBE/Cargo.toml.template" "$CACHE/Cargo.toml" "$CRYSIRROR_ROOT" || exit 2
crossread_render "$PROBE/src/main.rs" "$CACHE/src/main.rs" "$CRYSIRROR_ROOT" || exit 2

if ! crossread_build "$CACHE/Cargo.toml" "$TARGET_DIR" "$CACHE/build.log"; then
    echo "malie-crossread: probe build failed (log: $CACHE/build.log)" >&2
    tail -n 20 "$CACHE/build.log" >&2
    exit 3
fi

exec "$TARGET_DIR/release/malie-crossread" "$1"
