#!/usr/bin/env bash
# Shared conventions for the four crossread probes (krkr, reallive, malie,
# siglus). Source this file from tests/crossread/run_crossread*.sh; it only
# resolves the CrySirror root and defines functions, so sourcing has no other
# side effect.
#
# Environment (one canonical name per knob):
#   CRYSIRROR_ROOT        CrySirror checkout        (default: ~/.pc2android/crysirror)
#   CROSSREAD_CACHE_ROOT  probe build cache root    (default: ${TMPDIR:-/tmp}/pc2android-crossread)
#
# The per-engine names of the first scripts are still honoured once so existing
# shells keep working; new runs should set the two canonical names only:
#   PC2ANDROID_CRYSIRROR (root), CROSSREAD_WORK_ROOT (krkr),
#   PC2ANDROID_CROSSREAD_CACHE (reallive),
#   PC2ANDROID_CROSSREAD_SIGLUS_CACHE (siglus),
#   MALIE_CROSSREAD_BUILD_DIR (malie).

CRYSIRROR_ROOT="${CRYSIRROR_ROOT:-${PC2ANDROID_CRYSIRROR:-$HOME/.pc2android/crysirror}}"

# Print the build cache directory for one engine.
crossread_cache_dir() {
    if [ -n "${CROSSREAD_CACHE_ROOT:-}" ]; then
        printf '%s/%s\n' "$CROSSREAD_CACHE_ROOT" "$1"
        return 0
    fi
    case "$1" in
        krkr) printf '%s/krkr\n' "${CROSSREAD_WORK_ROOT:-${TMPDIR:-/tmp}/pc2android-crossread}" ;;
        reallive) printf '%s\n' "${PC2ANDROID_CROSSREAD_CACHE:-${TMPDIR:-/tmp}/pc2android-crossread/reallive}" ;;
        malie) printf '%s\n' "${MALIE_CROSSREAD_BUILD_DIR:-${TMPDIR:-/tmp}/pc2android-crossread/malie}" ;;
        siglus) printf '%s\n' "${PC2ANDROID_CROSSREAD_SIGLUS_CACHE:-${TMPDIR:-/tmp}/pc2android-crossread/siglus}" ;;
        *) return 1 ;;
    esac
}

# One target directory for all probes: the cheap-to-share dependency graph
# (CrySirror core/resource/arc) is the expensive part, so the second engine
# reuses the first engine's compile.
crossread_target_dir() {
    if [ -n "${CROSSREAD_CACHE_ROOT:-}" ]; then
        printf '%s/target\n' "$CROSSREAD_CACHE_ROOT"
    else
        printf '%s\n' "${CROSSREAD_SHARED_TARGET:-${TMPDIR:-/tmp}/pc2android-crossread/target}"
    fi
}

# The toolchain floor comes from the CrySirror workspace itself, never from a
# hard-coded minor version.
crossread_required_version() {
    local required=""
    if [ -f "$CRYSIRROR_ROOT/Cargo.toml" ]; then
        required=$(sed -n 's/^rust-version *= *"\([0-9][0-9.]*\)".*/\1/p' \
            "$CRYSIRROR_ROOT/Cargo.toml" | head -n 1)
    fi
    printf '%s\n' "${required:-1.0}"
}

crossread_version_at_least() {
    local lowest
    lowest=$(printf '%s\n%s\n' "$2" "$1" | sort -V | head -n 1)
    [ "$lowest" = "$2" ]
}

# Select a cargo that satisfies the CrySirror rust-version. Sets
# CROSSREAD_CARGO (binary path) and CROSSREAD_TOOLCHAIN (rustup name, or empty
# for a plain cargo). Returns 1 when no candidate is new enough.
crossread_select_toolchain() {
    local required candidate version
    required=$(crossread_required_version)
    CROSSREAD_CARGO=""
    CROSSREAD_TOOLCHAIN=""
    if command -v rustup >/dev/null 2>&1; then
        while read -r candidate; do
            [ -n "$candidate" ] || continue
            version=$(rustup run "$candidate" rustc --version 2>/dev/null | awk '{print $2}')
            [ -n "$version" ] || continue
            if crossread_version_at_least "$version" "$required"; then
                CROSSREAD_TOOLCHAIN="$candidate"
                CROSSREAD_CARGO="$HOME/.cargo/bin/cargo"
                return 0
            fi
        done < <(rustup toolchain list 2>/dev/null | awk '{print $1}')
    fi
    if command -v cargo >/dev/null 2>&1; then
        version=$(cargo --version 2>/dev/null | awk '{print $2}')
        if crossread_version_at_least "${version:-0}" "$required"; then
            CROSSREAD_CARGO=$(command -v cargo)
            return 0
        fi
    fi
    return 1
}

# Build one probe; $1 manifest, $2 target dir, $3 log. Always invokes cargo (an
# incremental no-op is cheap); an offline build is tried first, a networked
# build second because the registry cache may lack a crate.
crossread_build() {
    local manifest=$1 target=$2 log=$3
    local -a prefix
    if [ -n "$CROSSREAD_TOOLCHAIN" ]; then
        # rustup run resolves rustc from the selected toolchain, but the shim
        # must come first on PATH or it falls back to the system 1.9x rustc.
        prefix=(env "PATH=$HOME/.cargo/bin:$PATH" rustup run "$CROSSREAD_TOOLCHAIN" cargo)
    else
        prefix=("$CROSSREAD_CARGO")
    fi
    "${prefix[@]}" build --manifest-path "$manifest" --target-dir "$target" \
        --release --quiet --offline >>"$log" 2>&1 && return 0
    "${prefix[@]}" build --manifest-path "$manifest" --target-dir "$target" \
        --release --quiet >>"$log" 2>&1
}

# Render one probe source into place; $1 template, $2 destination, $3 value for
# @CRYSIRROR@. The per-process temp file plus atomic rename keeps the shared
# cache safe when two runs overlap.
crossread_render() {
    local source=$1 destination=$2 root=$3 tmp
    mkdir -p "$(dirname "$destination")" || return 1
    tmp=$(mktemp "$(dirname "$destination")/.render.XXXXXX") || return 1
    if ! sed "s|@CRYSIRROR@|$root|g" "$source" > "$tmp"; then
        rm -f "$tmp"
        return 1
    fi
    if [ -f "$destination" ] && cmp -s "$tmp" "$destination"; then
        rm -f "$tmp"
        return 0
    fi
    mv -f "$tmp" "$destination" || { rm -f "$tmp"; return 1; }
}
