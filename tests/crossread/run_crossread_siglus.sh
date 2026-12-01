#!/usr/bin/env bash
# Read-only cross-read of a Siglus scene pack (Scene.pck / Scene-loc.pck).
#
# Usage: run_crossread_siglus.sh <scene-pck>
#        run_crossread_siglus.sh selftest
#
# The probe links the CrySirror Siglus reader crate (ScenePck container loader +
# SceneStream text reader) from a throwaway cargo workspace; nothing in the
# CrySirror tree is modified and every build artifact stays in the shared
# crossread cache. Exit 0 means the reader parsed the pack, decoded every scene
# chunk and read every text unit; any other code means it did not, and the
# reason is printed.
#
# The shared entry point may route here with `run_crossread.sh siglus <path>`;
# this script stays usable on its own.
set -euo pipefail

if [[ $# -ne 1 ]]; then
    echo "usage: $0 <scene-pck>|selftest" >&2
    exit 2
fi

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
# shellcheck source=tests/crossread/common.sh
. "$SCRIPT_DIR/common.sh"
PROBE_SRC="$SCRIPT_DIR/siglus"

if [[ ! -d "$CRYSIRROR_ROOT/crates/crysirror-siglus-vm" ]]; then
    echo "crossread-siglus: CrySirror Siglus VM sources not found under $CRYSIRROR_ROOT" >&2
    exit 3
fi
if [[ ! -f "$PROBE_SRC/Cargo.toml.in" || ! -f "$PROBE_SRC/src/main.rs" ]]; then
    echo "crossread-siglus: probe sources missing under $PROBE_SRC" >&2
    exit 3
fi
if ! crossread_select_toolchain; then
    echo "crossread-siglus: no cargo/rustc >= $(crossread_required_version) found (CrySirror requires it); the reader cannot be built" >&2
    exit 3
fi
REQUIRED="$(crossread_required_version)"

if [[ "$1" == "selftest" ]]; then
    echo "selftest: ok (cargo=$CROSSREAD_CARGO toolchain=${CROSSREAD_TOOLCHAIN:-default} required=$REQUIRED crysirror=$CRYSIRROR_ROOT cache=$(crossread_cache_dir siglus))"
    exit 0
fi

TARGET="$1"
if [[ ! -f "$TARGET" ]]; then
    echo "crossread-siglus: pack not found: $TARGET" >&2
    exit 2
fi

CACHE=$(crossread_cache_dir siglus) || exit 3
TARGET_DIR=$(crossread_target_dir) || exit 3
mkdir -p "$CACHE/src"
crossread_render "$PROBE_SRC/Cargo.toml.in" "$CACHE/Cargo.toml" "$CRYSIRROR_ROOT" || exit 3
crossread_render "$PROBE_SRC/src/main.rs" "$CACHE/src/main.rs" "$CRYSIRROR_ROOT" || exit 3
if grep -q '@CRYSIRROR@' "$CACHE/Cargo.toml" "$CACHE/src/main.rs"; then
    echo "crossread-siglus: probe rendering left an unresolved placeholder" >&2
    exit 3
fi

if ! crossread_build "$CACHE/Cargo.toml" "$TARGET_DIR" "$CACHE/build.log"; then
    echo "crossread-siglus: probe build failed (log: $CACHE/build.log)" >&2
    tail -n 20 "$CACHE/build.log" >&2
    exit 3
fi

exec "$TARGET_DIR/release/siglus-crossread" "$TARGET"
