#!/usr/bin/env bash
# Read-only crossread probe: let the CrySirror reader crates parse a
# localization override pack. Nothing in the CrySirror tree is modified; the
# throwaway cargo workspace and every build artifact live under the shared
# cache directory (see common.sh).
#
#   run_crossread.sh selftest            structural self-check, exit 0
#   run_crossread.sh <engine> <path>     parse <path> with the <engine> reader
#
# Exit 0 means the reader parsed the archive; any other code means it did not,
# and the reason is printed. A missing reader or a failed build is reported as
# a failure, never as a pass.
set -uo pipefail

ROOT=$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)
PROBE="$ROOT/tests/crossread/probe"
. "$ROOT/tests/crossread/common.sh"

usage() {
    echo "usage: run_crossread.sh selftest | <engine> <path>" >&2
}

crate_for() {
    case "$1" in
        krkr) echo crysirror-formats-arc ;;
        *) return 1 ;;
    esac
}

check_probe() {
    local engine=$1 dir=$2 manifest=$3 crate
    shift 3
    [ -f "$dir/$manifest" ] || {
        echo "selftest: missing $dir/$manifest" >&2
        return 1
    }
    [ -f "$dir/src/main.rs" ] || {
        echo "selftest: missing $dir/src/main.rs" >&2
        return 1
    }
    for crate in "$@"; do
        [ -d "$CRYSIRROR_ROOT/crates/$crate" ] || {
            echo "selftest: missing crate $crate for $engine" >&2
            return 1
        }
    done
}

selftest() {
    local status=0 required cache
    [ -d "$CRYSIRROR_ROOT/crates" ] || {
        echo "selftest: CrySirror tree not found at $CRYSIRROR_ROOT" >&2
        status=1
    }
    check_probe krkr "$ROOT/tests/crossread/probe" Cargo.toml.in \
        crysirror-core crysirror-resource crysirror-formats-arc || status=1
    check_probe reallive "$ROOT/tests/crossread/reallive/probe" Cargo.toml \
        crysirror-reallive || status=1
    check_probe malie "$ROOT/tests/crossread/malie/probe" Cargo.toml.template \
        crysirror-core crysirror-resource crysirror-formats-arc || status=1
    check_probe siglus "$ROOT/tests/crossread/siglus" Cargo.toml.in \
        crysirror-siglus-vm || status=1
    required=$(crossread_required_version)
    if ! crossread_select_toolchain; then
        echo "selftest: no cargo/rustc >= $required found" >&2
        status=1
    fi
    cache=$(crossread_cache_dir krkr)
    [ "$status" -eq 0 ] || return "$status"
    echo "selftest: ok (cargo=$CROSSREAD_CARGO toolchain=${CROSSREAD_TOOLCHAIN:-default} required=$required crysirror=$CRYSIRROR_ROOT cache=$cache)"
}

main() {
    if [ "$#" -eq 1 ] && [ "$1" = selftest ]; then
        selftest
        return $?
    fi
    if [ "$#" -ne 2 ]; then
        usage
        return 2
    fi
    local engine=$1 path=$2 crate cache target
    local delegate="$ROOT/tests/crossread/run_crossread_${engine}.sh"
    if [ "$engine" != krkr ] && [ -f "$delegate" ]; then
        exec bash "$delegate" "$path"
    fi
    if ! crate=$(crate_for "$engine"); then
        echo "crossread: no CrySirror reader registered for engine '$engine' in this slice" >&2
        return 3
    fi
    if [ ! -f "$path" ]; then
        echo "crossread: archive not found: $path" >&2
        return 2
    fi
    if [ ! -d "$CRYSIRROR_ROOT/crates/$crate" ]; then
        echo "crossread: CrySirror crate $crate not found under $CRYSIRROR_ROOT" >&2
        return 4
    fi
    if ! crossread_select_toolchain; then
        echo "crossread: no cargo/rustc >= $(crossread_required_version) found" >&2
        return 4
    fi
    cache=$(crossread_cache_dir krkr) || return 4
    target=$(crossread_target_dir) || return 4
    crossread_render "$PROBE/Cargo.toml.in" "$cache/Cargo.toml" "$CRYSIRROR_ROOT" || return 4
    crossread_render "$PROBE/src/main.rs" "$cache/src/main.rs" "$CRYSIRROR_ROOT" || return 4
    if grep -q '@CRYSIRROR@' "$cache/Cargo.toml" "$cache/src/main.rs"; then
        echo "crossread: probe rendering left an unresolved placeholder" >&2
        return 4
    fi
    if ! crossread_build "$cache/Cargo.toml" "$target" "$cache/build.log"; then
        echo "crossread: probe build failed for $engine (see $cache/build.log)" >&2
        tail -n 20 "$cache/build.log" >&2
        return 2
    fi
    exec "$target/release/crossread" "$path"
}

main "$@"
exit $?
