import concurrent.futures
import hashlib
import importlib.util
import json
import os
import re
import struct
import subprocess
import sys
import tempfile
import unittest
import zlib
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
SCRIPTS_DIR = REPO_ROOT / "skills" / "pc2android" / "scripts"
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

import pc2android  # noqa: E402
import render_evidence  # noqa: E402

def _resolve_change_dir() -> Path:
    active = REPO_ROOT / "openspec" / "changes" / "zero-named-open-m1"
    if active.is_dir():
        return active
    archived = REPO_ROOT / "openspec" / "changes" / "archive" / "2026-12-14-zero-named-open-m1"
    if archived.is_dir():
        return archived
    return active


CHANGE_DIR = _resolve_change_dir()
APK_ENGINE_MAP = {
    "Dragon-CrySirror.apk": "aoi",
    "被隔离的人们-CrySirror.apk": "pasture",
    "新説魔法少女-CrySirror.apk": "srpgstudio",
    "黒の教室-CrySirror.apk": "bishop",
    "七人の孕女-CrySirror.apk": "artemis",
    "九人-CrySirror.apk": "willplus",
    "上老王论坛当老王-催眠游戏-CrySirror.apk": "qlie",
    "膣内の異物-CrySirror.apk": "krkr",
}
SIX_APKS = tuple(APK_ENGINE_MAP.keys())
CARRYOVER_ENGINES = ("aoi", "pasture", "artemis", "bishop", "willplus")
DERIVED_DELIVERY_ENGINES = CARRYOVER_ENGINES + ("srpgstudio", "qlie", "krkr")
RGSS_ENGINES = ("rgss1", "rgss2", "rgss3")
WEBVIEW_ENGINES = ("rmmv", "rmmz", "electron", "nwjs")
STALE_M2_DOWNLOADS_SHAS = {
    "Dragon-CrySirror.apk": "9ab25855ab9f81bc973d70a1fbcb3bc043a89eb7b69fd8165957f5a41e00ec1c",
    "被隔离的人们-CrySirror.apk": "f0745f9a4602552d65bb7cd6bd9d04e80489d7d833adc302f0942aade113a3e9",
    "七人の孕女-CrySirror.apk": "02d2b560516f8a237564f4b3e7dbeac93e7666be56b7ca9f36c8baf50c4d57dd",
    "黒の教室-CrySirror.apk": "edb9da7518e7be9427f90f5eabcb19ef3f071a7ce9def40715a21068a4b713c1",
    "九人-CrySirror.apk": "f9627a70b2fe3640287f65dd370b9b7c08cceec36f3d68d9fdeca28161b58a24",
    "新説魔法少女-CrySirror.apk": "b467095251a66c4410dca156278b5cfb14469df22515b39653fb559ce0488a41",
    "膣内の異物-CrySirror.apk": "e335cbef9d5cdd0a6b7da9b225cb8b4f1f6156fab21e5a111045451b0437a1e6",
}


def _stale_sha(apk: str) -> str:
    return STALE_M2_DOWNLOADS_SHAS.get(apk, "0" * 64)


def _resolve_carryover_acceptance_dir() -> Path:
    active = (
        REPO_ROOT / "openspec" / "changes" / "t1-t3-engine-maturity-unification"
        / "acceptance" / "carryover-delivery"
    )
    if active.is_dir():
        return active
    archive_root = REPO_ROOT / "openspec" / "changes" / "archive"
    if archive_root.is_dir():
        for candidate in sorted(
            archive_root.glob("*-t1-t3-engine-maturity-unification"), reverse=True
        ):
            acc = candidate / "acceptance" / "carryover-delivery"
            if acc.is_dir():
                return acc
    return active


CARRYOVER_ACCEPTANCE_DIR = _resolve_carryover_acceptance_dir()


def render_evidence_root() -> Path:
    return Path(
        os.environ.get("PC2A_RENDER_EVIDENCE_DIR")
        or (Path.home() / ".pc2android" / "render-evidence-2026-12-17")
    )


def crysirror_root() -> Path:
    env = os.environ.get("CRYSIRROR_SOURCE")
    if env:
        return Path(env)
    for candidate in (Path.home() / ".pc2android" / "crysirror", REPO_ROOT.parent / "crysirror"):
        if (candidate / "crates" / "crysirror-srpgstudio").is_dir():
            return candidate
    raise unittest.SkipTest("CRYSIRROR_SOURCE unavailable for M1 zero-open audit")


def downloads_dir() -> Path:
    return Path(os.environ.get("PC2A_DOWNLOADS_DIR") or (Path.home() / "Downloads"))


def staging_dir() -> Path:
    explicit = os.environ.get("PC2A_STAGING_DIR")
    if explicit:
        return Path(explicit)
    latest = Path.home() / ".pc2android" / "unqualified-staging-2026-12-17"
    if latest.is_dir():
        return latest
    return Path.home() / ".pc2android" / "unqualified-staging-2026-12-12"


# ---- Shared gate evaluators (invoked identically by both positive and negative anchors) ----

def evaluate_steps_tsv_zero_gap(tsv_text: str) -> list[str]:
    blockers: list[str] = []
    lines = [l for l in tsv_text.splitlines() if l.strip()]
    for line in lines[1:]:
        cols = line.split("\t")
        if len(cols) < 5:
            continue
        sid, status = cols[0], cols[4].strip()
        note = cols[5] if len(cols) > 5 else ""
        if status not in ("passed", "absent", "state"):
            blockers.append(f"{sid}:{status}:{note[:80]}")
    return blockers


def evaluate_audio_plane_evidence(audio_records: list[dict]) -> list[str]:
    errors: list[str] = []
    if not audio_records:
        return ["audio-plane:missing-playback-evidence"]
    played = [r for r in audio_records if r.get("non_silent") and not r.get("open_error")]
    if not played:
        errors.append("audio-plane:all-silent-or-open-error")
    for r in audio_records:
        if r.get("open_error"):
            errors.append(f"audio-plane:open-error:{r.get('open_error')}")
    return errors


_LARGE_FILE_SHA_CACHE: dict[tuple[str, int, int, int], str] = {}
_LOCAL_RENDER_BOUND_CACHE: dict[tuple, list[str]] = {}


def _file_fingerprint(path: Path) -> tuple[str, int, int, int] | None:
    try:
        resolved = path.resolve()
        st = resolved.stat()
    except OSError:
        return None
    return (str(resolved), st.st_ino, st.st_size, st.st_mtime_ns)


def _sha256_file(path: Path) -> str:
    st = path.stat()
    cache_key = None
    if st.st_size >= 16 * 1024 * 1024:
        cache_key = (str(path.resolve()), st.st_ino, st.st_size, st.st_mtime_ns)
        cached = _LARGE_FILE_SHA_CACHE.get(cache_key)
        if cached is not None:
            return cached
    with path.open("rb") as handle:
        if hasattr(hashlib, "file_digest"):
            digest_hex = hashlib.file_digest(handle, "sha256").hexdigest().lower()
        else:
            digest = hashlib.sha256()
            for chunk in iter(lambda: handle.read(1 << 20), b""):
                digest.update(chunk)
            digest_hex = digest.hexdigest().lower()
    if cache_key is not None:
        _LARGE_FILE_SHA_CACHE[cache_key] = digest_hex
    return digest_hex


def _local_archive_cache_key(
    manifest_path: Path,
    engine: str,
    evidence_dir: Path | None,
) -> tuple | None:
    if evidence_dir is None:
        return None
    try:
        ev_dir = Path(evidence_dir).resolve()
        archive_root = render_evidence_root().resolve()
    except OSError:
        return None
    if ev_dir.parent != archive_root:
        return None
    m_fp = _file_fingerprint(Path(manifest_path))
    d_fp = _file_fingerprint(ev_dir)
    f_fp = _file_fingerprint(ev_dir / f"delivery-frames-{engine}.tsv")
    r_fp = _file_fingerprint(ev_dir / f"delivery-resources-{engine}.tsv")
    if None in (m_fp, d_fp, f_fp, r_fp):
        return None
    return (engine, m_fp, d_fp, f_fp, r_fp)


def _eval_render_bound_worker(args: tuple[str, str, str]) -> list[str]:
    manifest_str, engine, ev_dir_str = args
    return list(
        pc2android.evaluate_render_evidence_bound(
            Path(manifest_str), engine, Path(ev_dir_str)
        )
    )


def _warm_local_render_evidence_cache(
    manifest_path: Path,
    ev_dirs: dict[str, Path],
) -> None:
    pending: list[tuple[str, Path, tuple]] = []
    for engine, ev_dir in ev_dirs.items():
        key = _local_archive_cache_key(manifest_path, engine, ev_dir)
        if key is not None and key not in _LOCAL_RENDER_BOUND_CACHE:
            pending.append((engine, ev_dir, key))
    if len(pending) < 2:
        return
    work_items = [(str(manifest_path), eng, str(ev_dir)) for eng, ev_dir, _ in pending]
    try:
        workers = min(len(pending), os.cpu_count() or 4)
        with concurrent.futures.ProcessPoolExecutor(max_workers=workers) as pool:
            results = list(pool.map(_eval_render_bound_worker, work_items))
    except (OSError, PermissionError):
        results = [_eval_render_bound_worker(item) for item in work_items]
    for (_, _, key), errs in zip(pending, results):
        _LOCAL_RENDER_BOUND_CACHE[key] = errs


def _parse_staged_manifest_shas(manifest_text: str) -> dict[str, str]:
    shas: dict[str, str] = {}
    fn_idx, sha_idx = 1, 5
    for line in manifest_text.splitlines():
        if not line.strip() or line.startswith("#"):
            continue
        cols = line.split("\t")
        if "filename" in cols and "sha256" in cols:
            fn_idx = cols.index("filename")
            sha_idx = cols.index("sha256")
            continue
        if len(cols) > max(fn_idx, sha_idx):
            filename = cols[fn_idx].strip()
            sha = cols[sha_idx].strip().lower()
            if filename and sha:
                shas[filename] = sha
    return shas


def _find_runtime_evidence_row(manifest_path: Path, engine: str) -> list[str] | None:
    if not manifest_path.is_file():
        return None
    text = manifest_path.read_text(encoding="utf-8")
    for line in text.splitlines():
        if not line.strip() or line.startswith("#") or line.startswith("engine\t"):
            continue
        cols = line.split("\t")
        if cols[0] == engine:
            return cols
    return None


def _is_qualified_downloads_apk(
    apk_path: Path,
    apk: str,
    staged_shas: dict[str, str],
    evidence_manifest: Path | None,
    evidence_dir: Path | None = None,
) -> bool:
    if evidence_manifest is None or not evidence_manifest.is_file() or not apk_path.is_file():
        return False
    engine = APK_ENGINE_MAP.get(apk)
    if not engine:
        return False
    actual_sha = _sha256_file(apk_path)
    old_sha = staged_shas.get(apk)
    if old_sha and actual_sha == old_sha:
        return False
    stale_m2 = STALE_M2_DOWNLOADS_SHAS.get(apk)
    if stale_m2 and actual_sha == stale_m2:
        return False
    if evaluate_runtime_evidence_bound(evidence_manifest, engine):
        return False
    if evaluate_frame_evidence_bound(evidence_manifest, engine, evidence_dir):
        return False
    if evaluate_resource_evidence_bound(evidence_manifest, engine, evidence_dir):
        return False
    row = _find_runtime_evidence_row(evidence_manifest, engine)
    if not row or len(row) < 6:
        return False
    return row[2].strip().lower() == actual_sha


def evaluate_downloads_clean(
    dl_dir: Path,
    st_dir: Path,
    apks=SIX_APKS,
    evidence_manifest: Path | None = None,
    evidence_dirs: dict[str, Path] | None = None,
) -> list[str]:
    issues: list[str] = []
    staged_shas: dict[str, str] = {}
    manifest = st_dir / "staged-manifest.tsv"
    if not manifest.is_file():
        issues.append(f"missing-staged-manifest:{manifest}")
    else:
        mtext = manifest.read_text(encoding="utf-8")
        staged_shas = _parse_staged_manifest_shas(mtext)
        for apk in apks:
            if (st_dir / apk).is_file() and apk not in mtext:
                issues.append(f"manifest-missing:{apk}")
    for apk in apks:
        apk_path = dl_dir / apk
        engine = APK_ENGINE_MAP.get(apk)
        ev_dir = evidence_dirs.get(engine) if (evidence_dirs and engine) else None
        if apk_path.exists() and not _is_qualified_downloads_apk(
            apk_path, apk, staged_shas, evidence_manifest, evidence_dir=ev_dir
        ):
            issues.append(f"unqualified-apk-still-in-downloads:{apk}")
    return issues


def evaluate_runtime_evidence_bound(manifest_path: Path, engine: str) -> list[str]:
    if not manifest_path.is_file():
        return [f"missing-runtime-evidence:{engine}"]
    cols = _find_runtime_evidence_row(manifest_path, engine)
    if cols is None:
        return [f"engine-not-bound:{engine}"]
    if len(cols) < 6:
        return [f"malformed-evidence-row:{engine}"]
    art_sha, inst_sha, audio_ok, gap_cnt = cols[2], cols[3], cols[4], cols[5]
    errs = []
    if not art_sha or art_sha != inst_sha:
        errs.append(f"sha-mismatch:{engine}:{art_sha}!={inst_sha}")
    if audio_ok != "non-silent":
        errs.append(f"audio-not-verified:{engine}:{audio_ok}")
    if gap_cnt != "0":
        errs.append(f"nonzero-engine-gap:{engine}:{gap_cnt}")
    return errs


def _derived_resource_inventory_blockers(
    manifest_path: Path,
    engine: str,
    evidence_dir: Path | None = None,
) -> list[str]:
    if (engine not in DERIVED_DELIVERY_ENGINES and engine not in RGSS_ENGINES
            and engine not in WEBVIEW_ENGINES and engine != "godot"):
        return []
    base = Path(evidence_dir) if evidence_dir is not None else Path(manifest_path).parent
    res_path = base / f"delivery-resources-{engine}.tsv"
    if not res_path.is_file():
        return []
    meta_source = "unavailable"
    for line in res_path.read_text(encoding="utf-8").splitlines():
        if not line.startswith("#"):
            break
        key_val = line[1:].strip()
        if key_val.startswith("inventory_source="):
            meta_source = key_val.split("=", 1)[1].strip() or "unavailable"
            break
    if meta_source != "derived":
        return [
            f"resource-inventory-mismatch:{engine}:"
            f"inventory_source={meta_source}(expected-derived)"
        ]
    return []


def _derived_title_asset_blockers(
    manifest_path: Path,
    engine: str,
    evidence_dir: Path | None = None,
) -> list[str]:
    if (engine not in DERIVED_DELIVERY_ENGINES and engine not in RGSS_ENGINES
            and engine not in WEBVIEW_ENGINES and engine != "godot"):
        return []
    base = Path(evidence_dir) if evidence_dir is not None else Path(manifest_path).parent
    frames_path = base / f"delivery-frames-{engine}.tsv"
    if not frames_path.is_file():
        return []
    for line in frames_path.read_text(encoding="utf-8").splitlines():
        if not line.strip() or line.startswith("#") or line.startswith("engine\t"):
            continue
        cols = line.split("\t")
        if len(cols) >= 7 and cols[1].strip() == "title":
            asset = cols[4].strip()
            if asset != "title-background":
                return [
                    f"frame-asset-failed:{engine}:title:"
                    f"asset={asset or 'missing'}(expected-title-background)"
                ]
    return []


def _dedupe_errs(items: list[str]) -> list[str]:
    seen: set[str] = set()
    out: list[str] = []
    for item in items:
        if item not in seen:
            seen.add(item)
            out.append(item)
    return out


def evaluate_frame_evidence_bound(
    manifest_path: Path,
    engine: str,
    evidence_dir: Path | None = None,
) -> list[str]:
    """Material render-evidence gate: delivery-frames-<engine>.tsv and
    delivery-resources-<engine>.tsv must bind to the runtime-evidence row's
    artifact_sha and pass frame/resource checks (including derived title-background
    and derived resource inventory for carryover five engines + SRPG)."""
    cache_key = _local_archive_cache_key(manifest_path, engine, evidence_dir)
    if cache_key is not None and cache_key in _LOCAL_RENDER_BOUND_CACHE:
        errs = list(_LOCAL_RENDER_BOUND_CACHE[cache_key])
    else:
        errs = list(pc2android.evaluate_render_evidence_bound(
            manifest_path, engine, evidence_dir))
        if cache_key is not None:
            _LOCAL_RENDER_BOUND_CACHE[cache_key] = list(errs)
    errs.extend(_derived_title_asset_blockers(manifest_path, engine, evidence_dir))
    errs.extend(_derived_resource_inventory_blockers(manifest_path, engine, evidence_dir))
    return _dedupe_errs(errs)


def evaluate_resource_evidence_bound(
    manifest_path: Path,
    engine: str,
    evidence_dir: Path | None = None,
) -> list[str]:
    """Resource inventory gate: exact expected set (no more, no less), all
    image/audio/video/font category rows passed, registered format/asset
    substitutions without anomaly, and derived inventory_source required for
    carryover five engines + SRPG."""
    errs = list(render_evidence.evaluate_resource_evidence_bound(
        manifest_path, engine, evidence_dir))
    errs.extend(_derived_resource_inventory_blockers(manifest_path, engine, evidence_dir))
    return _dedupe_errs(errs)


def evaluate_engine_delivery_bound(
    manifest_path: Path,
    engine: str,
    evidence_dir: Path | None = None,
) -> list[str]:
    """All gates together: runtime-evidence 6-col binding + frame evidence +
    resource inventory evidence."""
    return (evaluate_runtime_evidence_bound(manifest_path, engine)
            + evaluate_frame_evidence_bound(manifest_path, engine, evidence_dir))


def _rgss_fixnum(value):
    if value == 0:
        return b"\x00"
    if 0 < value < 123:
        return bytes([value + 5])
    if value > 0:
        length = (value.bit_length() + 7) // 8
        return bytes([length]) + value.to_bytes(length, "little")
    length = ((value ^ -1).bit_length() + 7) // 8
    return bytes([256 - length]) + (value & ((1 << (8 * length)) - 1)).to_bytes(
        length, "little")


def _rgss_marshal_system(field, value):
    def symbol(name):
        payload = name.encode("utf-8")
        return b":" + _rgss_fixnum(len(payload)) + payload

    text = value.encode("utf-8")
    return (
        b"\x04\x08o" + symbol("RPG::System") + _rgss_fixnum(1)
        + symbol(field) + b'"' + _rgss_fixnum(len(text)) + text
    )


def _load_rgss_evidence_tool():
    path = REPO_ROOT / "tools" / "rgss3_runtime_evidence.py"
    spec = importlib.util.spec_from_file_location(
        "zero_open_gate_rgss_evidence_tool", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _write_rgb_png(path: Path, width: int = 8, height: int = 8) -> None:
    rows = []
    for y in range(height):
        row = bytearray()
        for x in range(width):
            row.extend(((x * 37 + 20) % 256, (y * 53 + 60) % 256,
                        ((x + y) * 29 + 90) % 256))
        rows.append(row)

    def chunk(tag: bytes, payload: bytes) -> bytes:
        body = tag + payload
        return (struct.pack(">I", len(payload)) + body
                + struct.pack(">I", zlib.crc32(body) & 0xFFFFFFFF))

    raw = b"".join(b"\x00" + bytes(row) for row in rows)
    Path(path).write_bytes(
        b"\x89PNG\r\n\x1a\n"
        + chunk(b"IHDR", struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0))
        + chunk(b"IDAT", zlib.compress(raw, 6))
        + chunk(b"IEND", b""))


def _write_solid_png(path: Path, rgb=(0, 0, 0), width: int = 8,
                     height: int = 8) -> None:
    rows = [bytearray(bytes(rgb) * width) for _ in range(height)]

    def chunk(tag: bytes, payload: bytes) -> bytes:
        body = tag + payload
        return (struct.pack(">I", len(payload)) + body
                + struct.pack(">I", zlib.crc32(body) & 0xFFFFFFFF))

    raw = b"".join(b"\x00" + bytes(row) for row in rows)
    Path(path).write_bytes(
        b"\x89PNG\r\n\x1a\n"
        + chunk(b"IHDR", struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0))
        + chunk(b"IDAT", zlib.compress(raw, 6))
        + chunk(b"IEND", b""))


def _write_passing_frames(root: Path, engine: str, artifact_sha: str) -> Path:
    title = f"{engine}-title.png"
    play = f"{engine}-play-after.png"
    _write_rgb_png(root / title, width=8, height=8)
    _write_rgb_png(root / play, width=9, height=8)
    asset = "title-background" if engine in DERIVED_DELIVERY_ENGINES else "visible"
    rows = [
        {"engine": engine, "step": "title", "frame": title,
         "sha256": _sha256_file(root / title), "asset": asset,
         "score": 0.9, "verdict": "passed"},
        {"engine": engine, "step": "play-scene", "frame": play,
         "sha256": _sha256_file(root / play), "asset": "visible",
         "score": 0.8, "verdict": "passed"},
    ]
    return render_evidence.write_frames_manifest(
        root / f"delivery-frames-{engine}.tsv", rows, engine=engine,
        artifact_sha=artifact_sha)


def _write_passing_resources(
    root: Path,
    engine: str,
    artifact_sha: str,
    inventory_source: str | None = None,
) -> Path:
    if inventory_source is None:
        inventory_source = "derived" if engine in DERIVED_DELIVERY_ENGINES else "unavailable"
    rows = []
    for kind in ("image", "audio", "font"):
        rows.append({
            "engine": engine, "state": "category", "kind": kind, "name": "-",
            "expected": 1, "observed": 1, "substitution": 0,
            "verdict": "passed", "detail": f"{kind} fixture",
        })
        rows.append({
            "engine": engine, "state": "resource", "kind": kind,
            "name": f"{kind}:fixture", "expected": "ok", "observed": "ok",
            "substitution": "none", "verdict": "passed",
            "detail": "fixture",
        })
    rows.append({
        "engine": engine, "state": "category", "kind": "video", "name": "-",
        "expected": 0, "observed": 0, "substitution": 0,
        "verdict": "passed", "detail": "video_count=0;no video resources",
    })
    return render_evidence.write_resources_manifest(
        root / f"delivery-resources-{engine}.tsv", rows, engine=engine,
        artifact_sha=artifact_sha, inventory_source=inventory_source)


def check_willplus_layers(layers: str, vm: str, doc: str) -> list[str]:
    errs = []
    if "lua_Layers:add with text-style arguments" in layers:
        errs.append("willplus:layers-add-text-style-unconnected")
    if "Groups 10/11 have no connected visual meaning" in vm:
        errs.append("willplus:0x46-groups-10-11-unconnected")
    if "Attributes retained; visible semantics not connected" in doc:
        errs.append("willplus:0x42-attributes-unconnected")
    return errs


def check_willplus_ops(doc: str) -> list[str]:
    errs = []
    for token in (
        "AdvHD 0x01 comparison operator",
        "AdvHD 0x09 operator",
        "AdvHD 0x1B system screen",
    ):
        if f"| Partial | {token}" in doc:
            errs.append(f"willplus:partial:{token}")
    return errs


def check_willplus_weather_and_doc(doc: str) -> list[str]:
    errs = []
    partial_rows = [l for l in doc.splitlines() if "| Partial |" in l]
    if partial_rows:
        errs.append(f"willplus:partial-rows:{len(partial_rows)}")
    if "Weather semantics inferred from script usage" in doc:
        errs.append("willplus:weather-inferred-partial")
    return errs


def check_aoi_bgm(native: str, doc: str) -> list[str]:
    errs = []
    if "a BGM track has no derivable asset path" in native:
        errs.append("aoi:bgm-title-no-path")
    if re.search(r"^\|\s*`0x40`\s*\|\s*`0x40428f`\s*\|\s*open\s*\|", doc, re.M):
        errs.append("aoi:opcode-0x40-open")
    return errs


def check_aoi_native_save(satd: str) -> list[str]:
    return ["aoi:dragon-sav-open"] if "no export/import is implemented" in satd else []


def check_aoi_ui_menu(satd: str) -> list[str]:
    errs = []
    if "UI menu state (`0x60`..`0x77`, `0x80`, `0x81`)" in satd:
        errs.append("aoi:ui-menu-satd-open")
    if "22 captured (`Open`) opcodes" in satd:
        errs.append("aoi:22-captured-open-opcodes")
    return errs


def check_aoi_sprites_and_wait(satd: str) -> list[str]:
    errs = []
    if "`0x52`/`0x53` sprite operands and transition" in satd:
        errs.append("aoi:sprites-transition-open")
    if "`0x07` wait unit" in satd:
        errs.append("aoi:wait-unit-open")
    return errs


def check_aoi_movie(satd: str) -> list[str]:
    return ["aoi:iv50-movie-degraded"] if "Indeo 5 (`iv50`) movie frames" in satd else []


def check_pasture_four_screens_and_audio(adapter: str, sites: str) -> list[str]:
    errs = []
    for marker in (
        "Open: the gallery screen behind title item 2 is not recovered",
        "Open: the commission row action",
        "Open: the network cell action",
        "Open: the skills action",
    ):
        if marker in adapter:
            errs.append(f"pasture:screen-open:{marker[:40]}")
    open_sites = re.findall(r"site\([^)]*,\s*None\)", sites)
    if open_sites:
        errs.append(f"pasture:open-audio-sites:{len(open_sites)}")
    return errs


def check_pasture_examination(rules: str) -> list[str]:
    errs = []
    for name in ("examination-flow", "patient-records", "choice-menus"):
        if re.search(rf'name:\s*"{name}"[^}}]*status:\s*Open\b', rules):
            errs.append(f"pasture:behaviour-open:{name}")
    return errs


def check_pasture_story(satd: str, story: str = "") -> list[str]:
    errs = []
    if "delete the 08.16 delivery bridge" in satd:
        errs.append("pasture:delivery-bridge-open")
    if "is not implemented for script record" in story:
        errs.append("pasture:story-record-open")
    return errs


def check_pasture_save_dat(satd: str, save: str = "") -> list[str]:
    errs = []
    if "the bytes stay opaque until the accessing bodies fix each one" in satd:
        errs.append("pasture:save-dat-opaque-satd")
    if "no statically established meaning; SATD-pasture-save-import" in save:
        errs.append("pasture:save-dat-open-span")
    return errs


def check_srpgstudio_audio(host_api: str, sound: str) -> list[str]:
    errs = []
    if "fn decode" not in sound:
        errs.append("srpgstudio:sound-decode-missing")
    if re.search(r'root_row\(\s*"querySoundHandle"[\s\S]{0,600}?Status::Open', host_api):
        errs.append("srpgstudio:querySoundHandle-open")
    return errs


def check_srpgstudio_save(js: str) -> list[str]:
    return ["srpgstudio:load-save-manager-open"] if "srpgstudio: LoadSaveManager.{} is Open" in js else []


def check_srpgstudio_battle_map(js: str) -> list[str]:
    return ["srpgstudio:map-list-open"] if "BaseData.getMapList is Open" in js else []


def check_srpgstudio_event_body(satd: str) -> list[str]:
    errs = []
    if re.search(r"## SATD-srpgstudio-event-command-body\s*$", satd, re.M):
        errs.append("srpgstudio:event-command-body-satd-open")
    if re.search(r"the class body is not\s+evaluated", satd):
        errs.append("srpgstudio:event-body-noop")
    return errs


def check_srpgstudio_core_root(host_api: str) -> list[str]:
    errs = []
    for member in (
        "changeScene",
        "drawMapAll",
        "queryGraphicsHandle",
        "getDefaultMessageLayout",
        "startBackgroundChange",
        "resetGame",
    ):
        if re.search(rf'root_row\(\s*"{member}"[\s\S]{{0,600}}?Status::Open', host_api):
            errs.append(f"srpgstudio:root-open:{member}")
    return errs


def check_artemis_audio_fade(host_map: str) -> list[str]:
    errs = []
    for tag in ("sfadein", "sfadeout", "sefadein", "sefadeout"):
        if re.search(rf'name:\s*"{tag}"[^}}]*Route::Open', host_map, re.S):
            errs.append(f"artemis:fade-open:{tag}")
    return errs


def check_artemis_playable_tags(host_map: str) -> list[str]:
    errs = []
    for tag in ("avoid", "unison", "slider", "uidel", "backloglayer", "fontdefault", "link"):
        if re.search(rf'name:\s*"{tag}"[^}}]*Route::Open', host_map, re.S):
            errs.append(f"artemis:tag-open:{tag}")
    return errs


def check_artemis_native_save(adapter: str) -> list[str]:
    errs = []
    if 'Error::Unsupported("Artemis snapshot")' in adapter:
        errs.append("artemis:snapshot-unsupported")
    if 'Error::Unsupported("Artemis restore")' in adapter:
        errs.append("artemis:restore-unsupported")
    return errs


def check_artemis_transition_anim_video(satd: str) -> list[str]:
    errs = []
    for heading in (
        "## SATD-artemis-screen-transition",
        "## SATD-artemis-animation-timeline",
        "## SATD-artemis-video",
    ):
        if re.search(rf"^{re.escape(heading)}\s*$", satd, re.M):
            errs.append(f"artemis:satd-open:{heading[3:]}")
    return errs


def check_bishop_audio(system: str, has_play_audio: bool) -> list[str]:
    errs = []
    if re.search(r'item:\s*"Audio \(BGM, SE, voice\)"[\s\S]{0,220}?SubsetStatus::Pending', system):
        errs.append("bishop:audio-subset-pending")
    if not has_play_audio:
        errs.append("bishop:zero-play-audio-calls")
    return errs


def check_bishop_save(system: str) -> list[str]:
    if re.search(r'item:\s*"Save OutputData and InputData"[\s\S]{0,220}?SubsetStatus::Pending', system):
        return ["bishop:save-subset-pending"]
    return []


def check_bishop_game_execution(satd: str) -> list[str]:
    if re.search(r"^## SATD-bishop-game-execution\b(?!.*(?:closed|resolved))", satd, re.M | re.I):
        return ["bishop:game-execution-blocked-satd"]
    return []


def check_bishop_options_and_config(title: str, system: str) -> list[str]:
    errs = []
    if "ItemStatus::Disabled" in title:
        errs.append("bishop:title-settings-disabled")
    if re.search(r'item:\s*"Input consumption[^"]*"[\s\S]{0,220}?SubsetStatus::Pending', system):
        errs.append("bishop:input-subset-pending")
    return errs


def check_bishop_layout_animation(satd: str) -> list[str]:
    if re.search(r"^## SATD-bishop-layout\b(?!.*(?:closed|resolved))", satd, re.M | re.I):
        return ["bishop:layout-parse-only-satd"]
    return []


def check_release_docs_and_m2(changelog: str, m2_backlog_exists: bool) -> list[str]:
    errs = []
    if "zero-named-open-m1" not in changelog:
        errs.append("release:changelog-missing-m1-closure")
    if not m2_backlog_exists:
        errs.append("release:m2-backlog-missing")
    return errs


class TestZeroOpenGate(unittest.TestCase):
    def _read_crysirror(self, rel: str) -> str:
        path = crysirror_root() / rel
        self.assertTrue(path.is_file(), f"expected file in CrySirror tree: {rel}")
        return path.read_text(encoding="utf-8")

    def _runtime_table(self, root: Path, engine: str = "srpgstudio",
                       sha: str = "a" * 64) -> Path:
        path = root / "runtime-evidence.tsv"
        path.write_text(
            "engine\tsource_sha\tartifact_sha\tinstalled_sha\taudio\tengine_gaps\tverdict\tnotes\n"
            f"{engine}\t{'1' * 64}\t{sha}\t{sha}\tnon-silent\t0\tpass\tfixture\n",
            encoding="utf-8")
        return path

    def _frames_fixture(self, root: Path, engine: str = "srpgstudio",
                        sha: str = "a" * 64, **options) -> Path:
        title = root / f"{engine}-title.png"
        _write_rgb_png(title, width=8, height=8)
        default_asset = "title-background" if engine in DERIVED_DELIVERY_ENGINES else "visible"
        rows = [{
            "engine": engine, "step": "title", "frame": title.name,
            "sha256": _sha256_file(title),
            "asset": options.get("title_asset", default_asset),
            "score": 0.9, "verdict": options.get("title_verdict", "passed"),
        }]
        if options.get("include_play", True):
            play = root / f"{engine}-play-after.png"
            _write_rgb_png(play, width=9, height=8)
            rows.append({
                "engine": engine, "step": "play-scene", "frame": play.name,
                "sha256": _sha256_file(play), "asset": "visible",
                "score": 0.8, "verdict": options.get("play_verdict", "passed"),
            })
        manifest = root / f"delivery-frames-{engine}.tsv"
        return render_evidence.write_frames_manifest(
            manifest, rows, engine=engine,
            artifact_sha=options.get("meta_sha", sha))

    # ---- 01-delivery-gate ----

    def test_gate_downloads_staging_clean(self):
        self.assertTrue(callable(pc2android.record_remediation))
        dl = downloads_dir()
        st = staging_dir()
        explicit = bool(os.environ.get("PC2A_DOWNLOADS_DIR") or os.environ.get("PC2A_STAGING_DIR"))
        has_local_apks = dl.is_dir() and any((dl / apk).exists() for apk in SIX_APKS)
        if not explicit and not has_local_apks and not st.is_dir():
            self.skipTest("local Downloads/staging fixture absent in clean runner environment")
        carryover_manifest = CARRYOVER_ACCEPTANCE_DIR / "runtime-evidence.tsv"
        ev_root = render_evidence_root()
        ev_dirs = {
            eng: ev_root / eng
            for eng in DERIVED_DELIVERY_ENGINES
            if (ev_root / eng / f"delivery-frames-{eng}.tsv").is_file()
        }
        if carryover_manifest.is_file() and len(ev_dirs) == len(DERIVED_DELIVERY_ENGINES):
            _warm_local_render_evidence_cache(carryover_manifest, ev_dirs)
            issues = evaluate_downloads_clean(
                dl,
                st,
                evidence_manifest=carryover_manifest,
                evidence_dirs=ev_dirs,
            )
            self.assertEqual(
                issues,
                [],
                f"unqualified or drifted APKs in Downloads against latest carryover evidence: {issues}",
            )
            return
        issues = evaluate_downloads_clean(
            dl,
            st,
            evidence_manifest=CHANGE_DIR / "acceptance" / "runtime-evidence.tsv",
        )
        archived_frames = sorted((CHANGE_DIR / "acceptance").glob("delivery-frames-*.tsv"))
        present = [apk for apk in SIX_APKS if (dl / apk).exists()]
        if not archived_frames:
            # 归档验收只有手写 runtime-evidence 六列、没有素材级 delivery-frames 帧证据：
            # 新门禁必须把 Downloads 里的旧包判为未通过素材级验收（纸面 pass 不再放行）。
            self.assertEqual(
                sorted(issues),
                sorted(f"unqualified-apk-still-in-downloads:{apk}" for apk in present),
                "无 delivery-frames 帧证据的 APK 不得留在交付目录",
            )
        else:
            self.assertEqual(issues, [], f"unqualified APKs not staged out of Downloads: {issues}")

    def test_zero_open_gate_rejects_unqualified_downloads_apk(self):
        with tempfile.TemporaryDirectory() as tmp:
            dl = Path(tmp) / "Downloads"
            st = Path(tmp) / "staging"
            dl.mkdir()
            st.mkdir()
            (dl / "Dragon-CrySirror.apk").write_bytes(b"fake")
            issues = evaluate_downloads_clean(dl, st, apks=("Dragon-CrySirror.apk",))
            self.assertTrue(any("unqualified-apk-still-in-downloads" in i for i in issues))

    def test_zero_open_gate_allows_qualified_downloads_apk_and_blocks_mismatches(self):
        with tempfile.TemporaryDirectory() as tmp:
            dl = Path(tmp) / "Downloads"
            st = Path(tmp) / "staging"
            dl.mkdir()
            st.mkdir()
            staged_rows = ["engine\tfilename\torig_path\tstaged_path\tsize_bytes\tsha256\tdate\treason"]
            ev_rows = ["engine\tsource_sha\tartifact_sha\tinstalled_sha\taudio\tengine_gaps"]
            old_payloads = {}
            new_shas = {}
            for apk, engine in APK_ENGINE_MAP.items():
                old_bytes = f"old-{engine}".encode("utf-8")
                new_bytes = f"new-qualified-{engine}".encode("utf-8")
                old_sha = hashlib.sha256(old_bytes).hexdigest()
                new_sha = hashlib.sha256(new_bytes).hexdigest()
                old_payloads[apk] = (old_bytes, old_sha)
                new_shas[apk] = new_sha
                (dl / apk).write_bytes(new_bytes)
                staged_rows.append(
                    f"{engine}\t{apk}\t{dl / apk}\t{st / apk}\t{len(old_bytes)}\t{old_sha}\t2026-12-12\tdebt"
                )
                ev_rows.append(f"{engine}\tsrc-{engine}\t{new_sha}\t{new_sha}\tnon-silent\t0")
            (st / "staged-manifest.tsv").write_text("\n".join(staged_rows) + "\n", encoding="utf-8")
            ev_path = Path(tmp) / "runtime-evidence.tsv"
            ev_path.write_text("\n".join(ev_rows) + "\n", encoding="utf-8")
            for apk_name, engine_name in APK_ENGINE_MAP.items():
                _write_passing_frames(Path(tmp), engine_name, new_shas[apk_name])
                _write_passing_resources(Path(tmp), engine_name, new_shas[apk_name])
            frames_path = Path(tmp) / "delivery-frames-aoi.tsv"
            saved_frames = frames_path.read_text(encoding="utf-8")
            resources_path = Path(tmp) / "delivery-resources-aoi.tsv"
            saved_resources = resources_path.read_text(encoding="utf-8")

            # Positive: all six qualified APKs bound to runtime-evidence + frames + resources pass cleanly.
            self.assertEqual(evaluate_downloads_clean(dl, st, evidence_manifest=ev_path), [])

            # Negative: a qualified runtime row without delivery-frames evidence is not qualified.
            frames_path.unlink()
            self.assertEqual(
                evaluate_downloads_clean(dl, st, evidence_manifest=ev_path),
                ["unqualified-apk-still-in-downloads:Dragon-CrySirror.apk"],
            )
            frames_path.write_text(saved_frames, encoding="utf-8")

            # Negative: a qualified runtime row without delivery-resources evidence is not qualified.
            resources_path.unlink()
            self.assertEqual(
                evaluate_downloads_clean(dl, st, evidence_manifest=ev_path),
                ["unqualified-apk-still-in-downloads:Dragon-CrySirror.apk"],
            )
            resources_path.write_text(saved_resources, encoding="utf-8")

            # Default evidence_manifest=None stays strictly identical to legacy behavior.
            issues_no_ev = evaluate_downloads_clean(dl, st)
            self.assertEqual(len(issues_no_ev), len(SIX_APKS))
            self.assertTrue(all(i.startswith("unqualified-apk-still-in-downloads:") for i in issues_no_ev))

            # Negative: old unqualified SHA still in Downloads is rejected even if spoofed in evidence.
            old_bytes, old_sha = old_payloads["Dragon-CrySirror.apk"]
            (dl / "Dragon-CrySirror.apk").write_bytes(old_bytes)
            spoof_rows = [
                ev_rows[0],
                f"aoi\tsrc-aoi\t{old_sha}\t{old_sha}\tnon-silent\t0",
                *ev_rows[2:],
            ]
            ev_path.write_text("\n".join(spoof_rows) + "\n", encoding="utf-8")
            issues_old = evaluate_downloads_clean(dl, st, evidence_manifest=ev_path)
            self.assertEqual(issues_old, ["unqualified-apk-still-in-downloads:Dragon-CrySirror.apk"])

            # Restore qualified bytes for Dragon and test evidence failure modes.
            (dl / "Dragon-CrySirror.apk").write_bytes(b"new-qualified-aoi")
            # Negative: artifact_sha != actual file SHA, silent audio, nonzero gap, missing engine row.
            bad_cases = [
                f"aoi\tsrc-aoi\t{'0' * 64}\t{'0' * 64}\tnon-silent\t0",
                f"aoi\tsrc-aoi\t{new_shas['Dragon-CrySirror.apk']}\t{'1' * 64}\tnon-silent\t0",
                f"aoi\tsrc-aoi\t{new_shas['Dragon-CrySirror.apk']}\t{new_shas['Dragon-CrySirror.apk']}\tsilent\t0",
                f"aoi\tsrc-aoi\t{new_shas['Dragon-CrySirror.apk']}\t{new_shas['Dragon-CrySirror.apk']}\tnon-silent\t1",
            ]
            for bad_row in bad_cases:
                ev_path.write_text("\n".join([ev_rows[0], bad_row, *ev_rows[2:]]) + "\n", encoding="utf-8")
                issues_bad = evaluate_downloads_clean(dl, st, evidence_manifest=ev_path)
                self.assertEqual(issues_bad, ["unqualified-apk-still-in-downloads:Dragon-CrySirror.apk"])

            # Negative: engine missing from evidence manifest.
            ev_path.write_text("\n".join([ev_rows[0], *ev_rows[2:]]) + "\n", encoding="utf-8")
            self.assertEqual(
                evaluate_downloads_clean(dl, st, evidence_manifest=ev_path),
                ["unqualified-apk-still-in-downloads:Dragon-CrySirror.apk"],
            )

    def test_zero_open_gate_allows_verified_absent_only(self):
        self.assertTrue(callable(pc2android.detect_crysirror_engine))
        self.assertTrue(
            hasattr(pc2android, "evaluate_delivery_steps_zero_open"),
            "pc2android.py must expose production gate evaluate_delivery_steps_zero_open",
        )
        sample = (
            "step\tplane\taction\tdelta\tstatus\tnote\n"
            "quicksave\tmenu\t-\t0\tabsent\t原生无快存\n"
            "control-enter\tcontrol\tENTER\t0.1\tpassed\tok\n"
        )
        self.assertEqual(pc2android.evaluate_delivery_steps_zero_open(sample), [])

    def test_zero_open_gate_blocks_engine_gap(self):
        sample = (
            "step\tplane\taction\tdelta\tstatus\tnote\n"
            "save\tmenu\t-\t0\tgap\t端口不写原生存档\n"
        )
        blockers = pc2android.evaluate_delivery_steps_zero_open(sample)
        self.assertTrue(any("save:gap" in b for b in blockers))

    def test_five_plane_harness_covers_six_engines(self):
        self.assertTrue(callable(pc2android.crysirror_signature))
        harness = (REPO_ROOT / "tests" / "test_delivery_path.py").read_text(encoding="utf-8")
        readme = (REPO_ROOT / "skills" / "pc2android" / "README.md").read_text(encoding="utf-8")
        self.assertIn("def test_willplus_delivery_path", harness)
        self.assertIn("音频", readme)
        self.assertIn("五平面", readme)

    def test_five_plane_harness_rejects_silent_audio(self):
        self.assertTrue(pc2android.evaluate_audio_plane_evidence([]))
        self.assertTrue(pc2android.evaluate_audio_plane_evidence([{"non_silent": False, "open_error": ""}]))
        self.assertTrue(
            pc2android.evaluate_audio_plane_evidence([{"non_silent": True, "open_error": "Open: sound table"}])
        )

    # ---- 02-willplus-m1 ----

    def test_willplus_layers_and_props_closed(self):
        Params = "Params"
        layers = self._read_crysirror("crates/crysirror-willplus/src/layers.rs")
        vm = self._read_crysirror("crates/crysirror-willplus/src/vm.rs")
        doc = self._read_crysirror("docs/native-api/willplus.md")
        self.assertIn(Params, layers)
        self.assertEqual(check_willplus_layers(layers, vm, doc), [])

    def test_willplus_layers_rejects_partial_stub(self):
        bad_layers = 'bail!("AdvHD lua_Layers:add with text-style arguments (2 values) is not connected")'
        self.assertTrue(check_willplus_layers(bad_layers, "", ""))

    def test_willplus_ops_and_system_screen_closed(self):
        Layer = "Layer"
        vm = self._read_crysirror("crates/crysirror-willplus/src/vm.rs")
        doc = self._read_crysirror("docs/native-api/willplus.md")
        self.assertIn(Layer, vm)
        self.assertEqual(check_willplus_ops(doc), [])

    def test_willplus_ops_rejects_unconnected_branch(self):
        bad_doc = "| `0x1B` | Open system screen | Partial | AdvHD 0x1B system screen {other} is not connected |"
        self.assertTrue(check_willplus_ops(bad_doc))

    def test_willplus_zero_partial_doc_and_weather(self):
        AdvHdVm = "AdvHdVm"
        adapter = self._read_crysirror("crates/crysirror-willplus/src/adapter.rs")
        doc = self._read_crysirror("docs/native-api/willplus.md")
        self.assertIn(AdvHdVm, adapter)
        self.assertEqual(check_willplus_weather_and_doc(doc), [])

    def test_willplus_weather_rejects_inferred_partial(self):
        bad_doc = "| `0x56` | Streak weather | Partial | Weather semantics inferred from script usage |"
        self.assertTrue(check_willplus_weather_and_doc(bad_doc))

    # ---- 03-aoi-m1 ----

    def test_aoi_bgm_opcode_handled(self):
        TitleFrame = "TitleFrame"
        native = self._read_crysirror("crates/crysirror-aoi/src/native.rs")
        doc = self._read_crysirror("docs/native-api/aoi.md")
        self.assertIn(TitleFrame, native)
        self.assertEqual(check_aoi_bgm(native, doc), [])

    def test_aoi_bgm_rejects_open_stub(self):
        bad_doc = "| `0x40` | `0x40428f` | open | `_AgsSoundBgmPlay@4` by track number |"
        self.assertTrue(check_aoi_bgm("", bad_doc))

    def test_aoi_native_save_roundtrip_closed(self):
        SlotHeader = "SlotHeader"
        save = self._read_crysirror("crates/crysirror-aoi/src/save.rs")
        satd = self._read_crysirror("crates/crysirror-aoi/SATD.md")
        self.assertIn(SlotHeader, save)
        self.assertEqual(check_aoi_native_save(satd), [])

    def test_aoi_native_save_rejects_open_debt(self):
        self.assertTrue(check_aoi_native_save("| 2 | `dragon.sav` | no export/import is implemented |"))

    def test_aoi_ui_menu_opcodes_closed(self):
        InputState = "InputState"
        vm = self._read_crysirror("crates/crysirror-aoi/src/vm.rs")
        satd = self._read_crysirror("crates/crysirror-aoi/SATD.md")
        self.assertIn(InputState, vm)
        self.assertEqual(check_aoi_ui_menu(satd), [])

    def test_aoi_ui_menu_rejects_unmapped_open(self):
        self.assertTrue(check_aoi_ui_menu("| 8 | UI menu state (`0x60`..`0x77`, `0x80`, `0x81`) |"))

    def test_aoi_sprites_and_wait_closed(self):
        Territory = "Territory"
        native = self._read_crysirror("crates/crysirror-aoi/src/native.rs")
        satd = self._read_crysirror("crates/crysirror-aoi/SATD.md")
        self.assertIn(Territory, native)
        self.assertEqual(check_aoi_sprites_and_wait(satd), [])

    def test_aoi_sprites_rejects_open_debt(self):
        self.assertTrue(check_aoi_sprites_and_wait("| 3 | `0x52`/`0x53` sprite operands and transition |"))

    def test_aoi_movie_playback_closed(self):
        AoiVm = "AoiVm"
        adapter = self._read_crysirror("crates/crysirror-aoi/src/adapter.rs")
        satd = self._read_crysirror("crates/crysirror-aoi/SATD.md")
        self.assertIn(AoiVm, adapter)
        self.assertEqual(check_aoi_movie(satd), [])

    def test_aoi_movie_rejects_degraded_skip(self):
        self.assertTrue(check_aoi_movie("| 1 | Indeo 5 (`iv50`) movie frames |"))

    # ---- 04-pasture-m1 ----

    def test_pasture_audio_and_four_screens_closed(self):
        PastureVm = "PastureVm"
        adapter = self._read_crysirror("crates/crysirror-pasture/src/adapter.rs")
        sites = self._read_crysirror("crates/crysirror-pasture/src/audio_sites.rs")
        self.assertIn(PastureVm, adapter)
        self.assertEqual(check_pasture_four_screens_and_audio(adapter, sites), [])

    def test_pasture_four_screens_rejects_open_error(self):
        self.assertTrue(
            check_pasture_four_screens_and_audio(
                '"Open: the gallery screen behind title item 2 is not recovered"',
                "site(0x001731, 0x001240, Se, Register, None)",
            )
        )

    def test_pasture_examination_flow_implemented(self):
        Behaviour = "Behaviour"
        rules = self._read_crysirror("crates/crysirror-pasture/src/rules.rs")
        self.assertIn(Behaviour, rules)
        self.assertEqual(check_pasture_examination(rules), [])

    def test_pasture_examination_rejects_open_status(self):
        bad = 'Behaviour { name: "examination-flow", rva: 0x10000a, size: L, status: Open }'
        self.assertTrue(check_pasture_examination(bad))

    def test_pasture_story_dialogue_closed(self):
        Line = "Line"
        story = self._read_crysirror("crates/crysirror-pasture/src/story.rs")
        satd = self._read_crysirror("crates/crysirror-pasture/SATD.md")
        self.assertIn(Line, story)
        self.assertEqual(check_pasture_story(satd, story), [])

    def test_pasture_story_rejects_open_record(self):
        self.assertTrue(check_pasture_story("", "is not implemented for script record"))

    def test_pasture_save_dat_restore_closed(self):
        OriginalSaveDat = "OriginalSaveDat"
        save = self._read_crysirror("crates/crysirror-pasture/src/save.rs")
        satd = self._read_crysirror("crates/crysirror-pasture/SATD.md")
        self.assertIn(OriginalSaveDat, save)
        self.assertEqual(check_pasture_save_dat(satd, save), [])

    def test_pasture_save_dat_rejects_opaque_open(self):
        self.assertTrue(check_pasture_save_dat("", "no statically established meaning; SATD-pasture-save-import"))

    # ---- 05-srpgstudio-m1 ----

    def test_srpgstudio_audio_vertical_slice_closed(self):
        AudioState = "AudioState"
        audio = self._read_crysirror("crates/crysirror-srpgstudio/src/audio.rs")
        sound = self._read_crysirror("crates/crysirror-srpgstudio/src/sound.rs")
        host_api = self._read_crysirror("crates/crysirror-srpgstudio/src/host_api.rs")
        self.assertIn(AudioState, audio)
        self.assertEqual(check_srpgstudio_audio(host_api, sound), [])

    def test_srpgstudio_audio_rejects_open_sound_table(self):
        bad = 'root_row("querySoundHandle", &[1], ResultClass::Object, Dependency::Unset, "x", "y", Status::Open, SATD)'
        self.assertTrue(check_srpgstudio_audio(bad, ""))

    def test_srpgstudio_save_manager_closed(self):
        Js = "Js"
        js = self._read_crysirror("crates/crysirror-srpgstudio/src/script_js.rs")
        self.assertIn(Js, js)
        self.assertEqual(check_srpgstudio_save(js), [])

    def test_srpgstudio_save_rejects_open_stub(self):
        self.assertTrue(check_srpgstudio_save('bail!("srpgstudio: LoadSaveManager.{} is Open ({}); {reason}")'))

    def test_srpgstudio_battle_and_map_closed(self):
        MapEvent = "MapEvent"
        ml = self._read_crysirror("crates/crysirror-srpgstudio/src/map_list.rs")
        js = self._read_crysirror("crates/crysirror-srpgstudio/src/script_js.rs")
        self.assertIn(MapEvent, ml)
        self.assertEqual(check_srpgstudio_battle_map(js), [])

    def test_srpgstudio_map_rejects_open_stop(self):
        self.assertTrue(check_srpgstudio_battle_map('bail!("srpgstudio: BaseData.getMapList is Open")'))

    def test_srpgstudio_event_body_evaluated(self):
        EventCommand = "EventCommand"
        ev = self._read_crysirror("crates/crysirror-srpgstudio/src/event.rs")
        satd = self._read_crysirror("crates/crysirror-srpgstudio/SATD.md")
        self.assertIn(EventCommand, ev)
        self.assertEqual(check_srpgstudio_event_body(satd), [])

    def test_srpgstudio_event_rejects_noop_body(self):
        bad = "## SATD-srpgstudio-event-command-body\nthe class body is not\nevaluated"
        self.assertTrue(check_srpgstudio_event_body(bad))

    def test_srpgstudio_core_root_and_ui_closed(self):
        Status = "Status"
        ha = self._read_crysirror("crates/crysirror-srpgstudio/src/host_api.rs")
        self.assertIn(Status, ha)
        self.assertEqual(check_srpgstudio_core_root(ha), [])

    def test_srpgstudio_core_root_rejects_open_rows(self):
        bad = 'root_row("changeScene", &[1], ResultClass::Undefined, Dependency::Unset, "a", "b", Status::Open, SATD)'
        self.assertTrue(check_srpgstudio_core_root(bad))

    # ---- 06-artemis-m1 ----

    def test_artemis_audio_fade_and_ui_routes_closed(self):
        PropertySheet = "PropertySheet"
        vm = self._read_crysirror("crates/crysirror-artemis/src/vm.rs")
        hm = self._read_crysirror("crates/crysirror-artemis/src/host_map.rs")
        self.assertIn(PropertySheet, vm)
        self.assertEqual(check_artemis_audio_fade(hm), [])

    def test_artemis_audio_fade_rejects_open_tag(self):
        self.assertTrue(check_artemis_audio_fade('Entry { name: "sfadein", route: Route::Open("fade") }'))

    def test_artemis_playable_open_tags_closed(self):
        Route = "Route"
        hm = self._read_crysirror("crates/crysirror-artemis/src/host_map.rs")
        self.assertIn(Route, hm)
        self.assertEqual(check_artemis_playable_tags(hm), [])

    def test_artemis_playable_tags_rejects_route_open(self):
        self.assertTrue(check_artemis_playable_tags('Entry { name: "slider", route: Route::Open("ui slider") }'))

    def test_artemis_native_save_and_pluto_closed(self):
        Store = "Store"
        save = self._read_crysirror("crates/crysirror-artemis/src/save.rs")
        adapter = self._read_crysirror("crates/crysirror-artemis/src/adapter.rs")
        self.assertIn(Store, save)
        self.assertEqual(check_artemis_native_save(adapter), [])

    def test_artemis_native_save_rejects_unsupported(self):
        self.assertTrue(check_artemis_native_save('Err(Error::Unsupported("Artemis snapshot"))'))

    def test_artemis_transition_anim_video_closed(self):
        ArtemisVm = "ArtemisVm"
        adapter = self._read_crysirror("crates/crysirror-artemis/src/adapter.rs")
        satd = self._read_crysirror("crates/crysirror-artemis/SATD.md")
        self.assertIn(ArtemisVm, adapter)
        self.assertEqual(check_artemis_transition_anim_video(satd), [])

    def test_artemis_transition_rejects_open_satd(self):
        self.assertTrue(check_artemis_transition_anim_video("## SATD-artemis-screen-transition\n"))

    # ---- 07-bishop-m1 ----

    def test_bishop_audio_wired_and_implemented(self):
        ApiEntry = "ApiEntry"
        system = self._read_crysirror("crates/crysirror-bishop/src/system.rs")
        self.assertIn(ApiEntry, system)
        src_dir = crysirror_root() / "crates" / "crysirror-bishop" / "src"
        has_play = any("PlayAudio" in p.read_text(encoding="utf-8") for p in src_dir.rglob("*.rs"))
        self.assertEqual(check_bishop_audio(system, has_play), [])

    def test_bishop_audio_rejects_pending_zero_play(self):
        bad = 'item: "Audio (BGM, SE, voice)", status: SubsetStatus::Pending'
        self.assertTrue(check_bishop_audio(bad, False))

    def test_bishop_native_save_and_ingame_entry_closed(self):
        SaveImage = "SaveImage"
        save = self._read_crysirror("crates/crysirror-bishop/src/save.rs")
        system = self._read_crysirror("crates/crysirror-bishop/src/system.rs")
        self.assertIn(SaveImage, save)
        self.assertEqual(check_bishop_save(system), [])

    def test_bishop_save_rejects_pending_stub(self):
        bad = 'item: "Save OutputData and InputData", status: SubsetStatus::Pending'
        self.assertTrue(check_bishop_save(bad))

    def test_bishop_game_execution_no_blocked_stop(self):
        ScriptValue = "ScriptValue"
        vm = self._read_crysirror("crates/crysirror-bishop/src/vm.rs")
        satd = self._read_crysirror("crates/crysirror-bishop/SATD.md")
        self.assertIn(ScriptValue, vm)
        self.assertEqual(check_bishop_game_execution(satd), [])

    def test_bishop_game_execution_rejects_blocked_satd(self):
        self.assertTrue(check_bishop_game_execution("## SATD-bishop-game-execution — table\n"))

    def test_bishop_options_config_and_units_closed(self):
        MenuItem = "MenuItem"
        title = self._read_crysirror("crates/crysirror-bishop/src/title_scene.rs")
        system = self._read_crysirror("crates/crysirror-bishop/src/system.rs")
        self.assertIn(MenuItem, title)
        self.assertEqual(check_bishop_options_and_config(title, system), [])

    def test_bishop_config_rejects_disabled_menu(self):
        self.assertTrue(check_bishop_options_and_config("status: ItemStatus::Disabled", ""))

    def test_bishop_layout_animation_published(self):
        Animation = "Animation"
        layout = self._read_crysirror("crates/crysirror-bishop/src/layout.rs")
        satd = self._read_crysirror("crates/crysirror-bishop/SATD.md")
        self.assertIn(Animation, layout)
        self.assertEqual(check_bishop_layout_animation(satd), [])

    def test_bishop_layout_rejects_parse_only_satd(self):
        self.assertTrue(check_bishop_layout_animation("## SATD-bishop-layout — panels\n"))

    # ---- 08-integration-and-delivery ----

    def _assert_engine_bound(self, engine: str):
        errs = evaluate_runtime_evidence_bound(CHANGE_DIR / "acceptance" / "runtime-evidence.tsv", engine)
        self.assertEqual(errs, [], f"{engine} five-plane delivery not bound: {errs}")

    def test_delivery_willplus_five_plane_bound(self):
        self.assertTrue(callable(pc2android.game_root))
        self._assert_engine_bound("willplus")

    def test_delivery_aoi_five_plane_bound(self):
        self.assertTrue(callable(pc2android.game_root))
        self._assert_engine_bound("aoi")

    def test_delivery_pasture_five_plane_bound(self):
        self.assertTrue(callable(pc2android.game_root))
        self._assert_engine_bound("pasture")

    def test_delivery_srpgstudio_five_plane_bound(self):
        self.assertTrue(callable(pc2android.game_root))
        manifest = CHANGE_DIR / "acceptance" / "runtime-evidence.tsv"
        self.assertEqual(
            evaluate_runtime_evidence_bound(manifest, "srpgstudio"), [],
            "srpgstudio runtime-evidence 6 列仍应通过（旧纸面锚）")
        frame_errs = evaluate_frame_evidence_bound(manifest, "srpgstudio")
        self.assertTrue(
            any(e.startswith("missing-frame-evidence:srpgstudio") for e in frame_errs),
            "归档 srpgstudio 证据没有 delivery-frames 帧证据：旧手写 TSV 的纸面 "
            f"pass 不再被正式验收接受（expected missing-frame-evidence，got {frame_errs}）")
        self.assertTrue(
            any(e.startswith("missing-resource-evidence:srpgstudio") for e in frame_errs),
            "归档 srpgstudio 证据没有 delivery-resources 资源清单证据：旧手写 TSV 的纸面 "
            f"pass 不再被正式验收接受（expected missing-resource-evidence，got {frame_errs}）")

    def test_delivery_artemis_five_plane_bound(self):
        self.assertTrue(callable(pc2android.game_root))
        self._assert_engine_bound("artemis")

    def test_delivery_bishop_five_plane_bound(self):
        self.assertTrue(callable(pc2android.game_root))
        self._assert_engine_bound("bishop")

    def test_delivery_rejects_unbound_sha(self):
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / "runtime-evidence.tsv"
            p.write_text(
                "engine\tsource_sha\tartifact_sha\tinstalled_sha\taudio\tengine_gaps\n"
                "willplus\taaa\tbbb\tccc\tsilent\t1\n",
                encoding="utf-8",
            )
            errs = evaluate_runtime_evidence_bound(p, "willplus")
            self.assertEqual(len(errs), 3)

    def test_frame_evidence_bound_requires_sha_and_passed_title_play(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            sha = "a" * 64
            manifest = self._runtime_table(root, "srpgstudio", sha)
            self._frames_fixture(root, "srpgstudio", sha)
            _write_passing_resources(root, "srpgstudio", sha)
            self.assertEqual(evaluate_runtime_evidence_bound(manifest, "srpgstudio"), [])
            self.assertEqual(evaluate_frame_evidence_bound(manifest, "srpgstudio"), [])
            self.assertEqual(evaluate_resource_evidence_bound(manifest, "srpgstudio"), [])
            self.assertEqual(evaluate_engine_delivery_bound(manifest, "srpgstudio"), [])
            self.assertEqual(
                pc2android.evaluate_render_evidence_bound(manifest, "srpgstudio"), [])
            self.assertEqual(
                pc2android.evaluate_resource_evidence_bound(manifest, "srpgstudio"), [])

            self._frames_fixture(root, "srpgstudio", sha, meta_sha="b" * 64)
            errs = evaluate_frame_evidence_bound(manifest, "srpgstudio")
            self.assertTrue(any("frame-evidence-sha-mismatch:srpgstudio" in e for e in errs),
                            errs)

            self._frames_fixture(root, "srpgstudio", sha, title_asset="visible")
            errs = evaluate_frame_evidence_bound(manifest, "srpgstudio")
            self.assertTrue(any("frame-asset-failed:srpgstudio:title" in e for e in errs),
                            errs)

            self._frames_fixture(root, "srpgstudio", sha, title_verdict="failed")
            errs = evaluate_frame_evidence_bound(manifest, "srpgstudio")
            self.assertTrue(any("frame-asset-failed:srpgstudio:title" in e for e in errs),
                            errs)

            self._frames_fixture(root, "srpgstudio", sha, include_play=False)
            errs = evaluate_frame_evidence_bound(manifest, "srpgstudio")
            self.assertTrue(
                any("missing-play-frame-evidence:srpgstudio" in e for e in errs), errs)

            self._frames_fixture(root, "srpgstudio", sha)
            title = root / "srpgstudio-title.png"
            _write_rgb_png(title, width=10, height=10)
            errs = evaluate_frame_evidence_bound(manifest, "srpgstudio")
            self.assertTrue(
                any("frame-file-sha-mismatch:srpgstudio:title" in e for e in errs), errs)

            _write_solid_png(title, (0, 0, 0))
            play = root / "srpgstudio-play-after.png"
            frames = root / "delivery-frames-srpgstudio.tsv"
            rows = [
                ["srpgstudio", "title", title.name, _sha256_file(title),
                 "title-background", "0.9000", "passed"],
                ["srpgstudio", "play-scene", play.name, _sha256_file(play),
                 "visible", "0.8000", "passed"],
            ]
            frames.write_text(
                f"# engine=srpgstudio\n# artifact_sha={sha}\n"
                "engine\tstep\tframe\tsha256\tasset\tscore\tverdict\n"
                + "\n".join("\t".join(row) for row in rows) + "\n",
                encoding="utf-8")
            errs = evaluate_frame_evidence_bound(manifest, "srpgstudio")
            self.assertTrue(any("near-black-or-uniform" in e for e in errs), errs)

            frames.unlink()
            self.assertEqual(evaluate_frame_evidence_bound(manifest, "srpgstudio"),
                             ["missing-frame-evidence:srpgstudio"])

            # Resource manifest gates: missing / sha mismatch / count mismatch /
            # unregistered substitution / substitution anomaly.
            self._frames_fixture(root, "srpgstudio", sha)
            resources = root / "delivery-resources-srpgstudio.tsv"
            saved_resources = resources.read_text(encoding="utf-8")
            resources.unlink()
            errs = evaluate_frame_evidence_bound(manifest, "srpgstudio")
            self.assertTrue(
                any(e.startswith("missing-resource-evidence:srpgstudio") for e in errs), errs)
            resources.write_text(saved_resources, encoding="utf-8")

            _write_passing_resources(root, "srpgstudio", "b" * 64)
            errs = evaluate_frame_evidence_bound(manifest, "srpgstudio")
            self.assertTrue(
                any(e.startswith("resource-sha-mismatch:srpgstudio") for e in errs), errs)

            _resource_rows = [
                {"engine": "srpgstudio", "state": "category", "kind": "image",
                 "name": "-", "expected": 1, "observed": 1, "substitution": 1,
                 "verdict": "passed", "detail": "image fixture"},
                {"engine": "srpgstudio", "state": "category", "kind": "audio",
                 "name": "-", "expected": 1, "observed": 1, "substitution": 0,
                 "verdict": "passed", "detail": "audio fixture"},
                {"engine": "srpgstudio", "state": "category", "kind": "font",
                 "name": "-", "expected": 1, "observed": 1, "substitution": 0,
                 "verdict": "passed", "detail": "font fixture"},
                {"engine": "srpgstudio", "state": "category", "kind": "video",
                 "name": "-", "expected": 0, "observed": 0, "substitution": 0,
                 "verdict": "passed", "detail": "video_count=0"},
                {"engine": "srpgstudio", "state": "resource", "kind": "image",
                 "name": "image:fixture", "expected": "jpeg", "observed": "png",
                 "substitution": "none", "verdict": "passed", "detail": "unregistered"},
                {"engine": "srpgstudio", "state": "resource", "kind": "audio",
                 "name": "audio:fixture", "expected": "ok", "observed": "ok",
                 "substitution": "none", "verdict": "passed", "detail": "fixture"},
                {"engine": "srpgstudio", "state": "resource", "kind": "font",
                 "name": "font:fixture", "expected": "ok", "observed": "ok",
                 "substitution": "none", "verdict": "passed", "detail": "fixture"},
            ]
            render_evidence.write_resources_manifest(
                resources, _resource_rows, engine="srpgstudio", artifact_sha=sha,
                inventory_source="derived")
            errs = evaluate_frame_evidence_bound(manifest, "srpgstudio")
            self.assertTrue(
                any(e.startswith("resource-substitution-unregistered:image:image:fixture")
                    for e in errs), errs)

            _resource_rows[0]["substitution"] = 0
            _resource_rows[4]["substitution"] = "format:jpeg->png"
            _resource_rows[4]["verdict"] = "failed"
            _resource_rows[4]["detail"] = "anomaly=decode-failed"
            render_evidence.write_resources_manifest(
                resources, _resource_rows, engine="srpgstudio", artifact_sha=sha,
                inventory_source="derived")
            errs = evaluate_frame_evidence_bound(manifest, "srpgstudio")
            self.assertTrue(
                any(e.startswith("resource-substitution-anomaly:image:image:fixture")
                    for e in errs), errs)

            _write_passing_resources(root, "srpgstudio", sha)
            self.assertEqual(evaluate_frame_evidence_bound(manifest, "srpgstudio"), [])

            aoi_manifest = self._runtime_table(root, "aoi", sha)
            self._frames_fixture(root, "aoi", sha)
            _write_passing_resources(root, "aoi", sha)
            self.assertEqual(evaluate_frame_evidence_bound(aoi_manifest, "aoi"), [])

    def test_release_docs_and_m2_backlog_frozen(self):
        self.assertTrue(callable(pc2android.run))
        changelog = (REPO_ROOT / "skills" / "pc2android" / "CHANGELOG.md").read_text(encoding="utf-8")
        self.assertEqual(
            check_release_docs_and_m2(changelog, (CHANGE_DIR / "acceptance" / "m2-backlog.md").is_file()),
            [],
        )

    def test_release_docs_rejects_premature_claim(self):
        self.assertTrue(check_release_docs_and_m2("## 2.8.1\n- old release\n", False))

    # ---- 01-m2-carryover-and-render-derivation#01.3 ----

    def test_carryover_five_engines_frame_and_resource_bound(self):
        """结转五台（aoi/pasture/artemis/bishop/willplus）全部接入帧/资源绑定门禁，
        且绝不允许 inventory_source=unavailable 或非素材级 title 帧放行。"""
        # 1. 独立合成夹具（在无本地大文件的干净 CI 环境亦全链路执行）
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            ev_rows = ["engine\tsource_sha\tartifact_sha\tinstalled_sha\taudio\tengine_gaps\tverdict\tnotes"]
            shas = {}
            for idx, eng in enumerate(CARRYOVER_ENGINES, 1):
                sha = f"{idx:064x}"
                shas[eng] = sha
                ev_rows.append(f"{eng}\t{'a' * 64}\t{sha}\t{sha}\tnon-silent\t0\tpass\tsynthetic")
                self._frames_fixture(root, eng, sha)
                _write_passing_resources(root, eng, sha, inventory_source="derived")
            manifest = root / "runtime-evidence.tsv"
            manifest.write_text("\n".join(ev_rows) + "\n", encoding="utf-8")

            for eng in CARRYOVER_ENGINES:
                self.assertEqual(evaluate_runtime_evidence_bound(manifest, eng), [])
                self.assertEqual(evaluate_frame_evidence_bound(manifest, eng), [])
                self.assertEqual(evaluate_resource_evidence_bound(manifest, eng), [])
                self.assertEqual(evaluate_engine_delivery_bound(manifest, eng), [])
                self.assertEqual(pc2android.evaluate_render_evidence_bound(manifest, eng), [])
                self.assertEqual(pc2android.evaluate_resource_evidence_bound(manifest, eng), [])

                # 负向：结转引擎绝不允许 inventory_source=unavailable 放行
                _write_passing_resources(root, eng, shas[eng], inventory_source="unavailable")
                res_errs = evaluate_resource_evidence_bound(manifest, eng)
                self.assertTrue(
                    any("inventory_source=unavailable(expected-derived)" in e for e in res_errs),
                    f"{eng} unavailable resource inventory must be blocked: {res_errs}",
                )
                frame_errs = evaluate_frame_evidence_bound(manifest, eng)
                self.assertTrue(
                    any("inventory_source=unavailable(expected-derived)" in e for e in frame_errs),
                    f"{eng} unavailable resource inventory must block frame gate: {frame_errs}",
                )
                _write_passing_resources(root, eng, shas[eng], inventory_source="derived")

                # 负向：结转引擎 title 步绝不允许退化为 visible（必须 title-background）
                self._frames_fixture(root, eng, shas[eng], title_asset="visible")
                title_errs = evaluate_frame_evidence_bound(manifest, eng)
                self.assertTrue(
                    any(f"frame-asset-failed:{eng}:title" in e for e in title_errs),
                    f"{eng} non-material title asset must be blocked: {title_errs}",
                )
                self._frames_fixture(root, eng, shas[eng])

        # 2. 真实汇总验收证据（acceptance/carryover-delivery/runtime-evidence.tsv + 帧/资源 TSV）
        acc_dir = CARRYOVER_ACCEPTANCE_DIR
        acc_manifest = acc_dir / "runtime-evidence.tsv"
        self.assertTrue(
            acc_manifest.is_file(),
            f"missing carryover runtime-evidence manifest: {acc_manifest}",
        )
        ev_root = render_evidence_root()
        local_ev_dirs = {
            eng: ev_root / eng
            for eng in DERIVED_DELIVERY_ENGINES
            if (ev_root / eng / f"delivery-frames-{eng}.tsv").is_file()
        }
        _warm_local_render_evidence_cache(acc_manifest, local_ev_dirs)
        for eng in CARRYOVER_ENGINES:
            self.assertEqual(
                evaluate_runtime_evidence_bound(acc_manifest, eng),
                [],
                f"{eng} runtime-evidence row failed",
            )
            self.assertEqual(
                evaluate_resource_evidence_bound(acc_manifest, eng),
                [],
                f"{eng} archived delivery-resources failed",
            )
            self.assertEqual(
                pc2android.evaluate_resource_evidence_bound(acc_manifest, eng),
                [],
                f"{eng} pc2android resource gate failed",
            )
            frames_tsv = acc_dir / f"delivery-frames-{eng}.tsv"
            self.assertTrue(frames_tsv.is_file(), f"missing archived frames manifest: {frames_tsv}")
            row = _find_runtime_evidence_row(acc_manifest, eng)
            self.assertIsNotNone(row)
            expected_sha = row[2].strip().lower()
            frames_text = frames_tsv.read_text(encoding="utf-8")
            self.assertIn(f"# engine={eng}", frames_text)
            self.assertIn(f"# artifact_sha={expected_sha}", frames_text)
            self.assertEqual(
                _derived_title_asset_blockers(acc_manifest, eng),
                [],
                f"{eng} archived frames title asset must be title-background",
            )
            parsed_rows = [
                line.split("\t")
                for line in frames_text.splitlines()
                if line.strip() and not line.startswith("#") and not line.startswith("engine\t")
            ]
            self.assertTrue(parsed_rows, f"{eng} frames manifest has no data rows")
            self.assertTrue(
                all(len(cols) == 7 and cols[6].strip() == "passed" for cols in parsed_rows),
                f"{eng} frames manifest contains non-passed rows",
            )
            title_rows = [cols for cols in parsed_rows if cols[1].strip() == "title"]
            play_rows = [
                cols for cols in parsed_rows
                if cols[1].strip().startswith("play") or "visual" in cols[1].strip()
            ]
            self.assertTrue(title_rows and play_rows, f"{eng} missing title/play rows in {frames_tsv}")
            self.assertEqual(title_rows[0][4].strip(), "title-background")
            self.assertNotIn(play_rows[-1][3].strip().lower(), {cols[3].strip().lower() for cols in title_rows})

            # 若本机存在完整真机截图归档，再逐帧重解 PNG + SHA 核验（底层经由 pc2android.evaluate_render_evidence_bound）
            local_ev_dir = local_ev_dirs.get(eng)
            if local_ev_dir is not None:
                self.assertEqual(
                    evaluate_frame_evidence_bound(acc_manifest, eng, evidence_dir=local_ev_dir),
                    [],
                    f"{eng} local screenshot frame gate failed",
                )
                self.assertEqual(
                    evaluate_engine_delivery_bound(acc_manifest, eng, evidence_dir=local_ev_dir),
                    [],
                    f"{eng} full delivery gate failed",
                )

    def test_downloads_apk_sha_matches_latest_evidence(self):
        """核对 6 枚交付 CrySirror APK（五台结转 + SRPG）与最新绑定证据 SHA-256 严丝合缝。"""
        # 1. 合成 6 台完整夹具：无论 CI 还是本机均验证完整门禁闭环
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            dl_syn = root / "Downloads"
            st_syn = root / "staging"
            ev_syn = root / "evidence"
            dl_syn.mkdir()
            st_syn.mkdir()
            ev_syn.mkdir()
            staged_rows = ["engine\tfilename\torig_path\tstaged_path\tsize_bytes\tsha256\tdate\treason"]
            ev_rows = ["engine\tsource_sha\tartifact_sha\tinstalled_sha\taudio\tengine_gaps\tverdict\tnotes"]
            for apk, engine in APK_ENGINE_MAP.items():
                payload = f"qualified-2026-12-17-{engine}".encode("utf-8")
                (dl_syn / apk).write_bytes(payload)
                sha = hashlib.sha256(payload).hexdigest()
                staged_rows.append(
                    f"{engine}\t{apk}\t{dl_syn / apk}\t{st_syn / apk}\t100\t"
                    f"{_stale_sha(apk)}\t2026-12-17\tstale-m2"
                )
                ev_rows.append(f"{engine}\t{'c' * 64}\t{sha}\t{sha}\tnon-silent\t0\tpass\tfixture")
                _write_passing_frames(ev_syn, engine, sha)
                _write_passing_resources(ev_syn, engine, sha, inventory_source="derived")
            (st_syn / "staged-manifest.tsv").write_text("\n".join(staged_rows) + "\n", encoding="utf-8")
            syn_manifest = ev_syn / "runtime-evidence.tsv"
            syn_manifest.write_text("\n".join(ev_rows) + "\n", encoding="utf-8")
            self.assertEqual(
                evaluate_downloads_clean(dl_syn, st_syn, evidence_manifest=syn_manifest),
                [],
            )
            for apk, engine in APK_ENGINE_MAP.items():
                self.assertEqual(
                    pc2android.evaluate_render_evidence_bound(syn_manifest, engine, ev_syn),
                    [],
                    f"{engine} synthetic render-evidence gate failed",
                )
                self.assertEqual(
                    pc2android.evaluate_resource_evidence_bound(syn_manifest, engine, ev_syn),
                    [],
                    f"{engine} synthetic resource-evidence gate failed",
                )

        # 2. 仓内最新汇总证据必须覆盖全部 6 台且均非旧 M2 漂移 SHA
        acc_manifest = CARRYOVER_ACCEPTANCE_DIR / "runtime-evidence.tsv"
        self.assertTrue(acc_manifest.is_file(), f"missing latest evidence: {acc_manifest}")
        expected_shas: dict[str, str] = {}
        for apk, engine in APK_ENGINE_MAP.items():
            self.assertEqual(evaluate_runtime_evidence_bound(acc_manifest, engine), [])
            self.assertEqual(evaluate_resource_evidence_bound(acc_manifest, engine), [])
            row = _find_runtime_evidence_row(acc_manifest, engine)
            self.assertIsNotNone(row)
            art_sha = row[2].strip().lower()
            inst_sha = row[3].strip().lower()
            self.assertEqual(art_sha, inst_sha, f"{engine} artifact_sha != installed_sha")
            self.assertNotEqual(
                art_sha,
                _stale_sha(apk),
                f"{engine} latest evidence still carries stale Dec 15 M2 SHA",
            )
            expected_shas[apk] = art_sha

        # 3. 本机存在真实 Downloads APK 时，必须逐字节重算 SHA-256 严格校验
        dl = downloads_dir()
        st = staging_dir()
        explicit = bool(os.environ.get("PC2A_DOWNLOADS_DIR"))
        present = [apk for apk in SIX_APKS if (dl / apk).is_file()]
        if not explicit and not present:
            return
        self.assertEqual(
            sorted(present),
            sorted(SIX_APKS),
            f"missing qualified CrySirror APKs in {dl}: {sorted(set(SIX_APKS) - set(present))}",
        )
        ev_root = render_evidence_root()
        ev_dirs: dict[str, Path] = {}
        for apk, engine in APK_ENGINE_MAP.items():
            actual_sha = _sha256_file(dl / apk)
            self.assertEqual(
                actual_sha,
                expected_shas[apk],
                f"{apk} SHA mismatch in {dl}: actual={actual_sha} expected={expected_shas[apk]}",
            )
            self.assertNotEqual(actual_sha, _stale_sha(apk))
            local_dir = ev_root / engine
            if (local_dir / f"delivery-frames-{engine}.tsv").is_file():
                ev_dirs[engine] = local_dir
        self.assertEqual(
            len(ev_dirs),
            len(DERIVED_DELIVERY_ENGINES),
            f"incomplete local render-evidence-2026-12-17 dirs under {ev_root}: {sorted(ev_dirs)}",
        )
        _warm_local_render_evidence_cache(acc_manifest, ev_dirs)
        issues = evaluate_downloads_clean(
            dl,
            st,
            evidence_manifest=acc_manifest,
            evidence_dirs=ev_dirs,
        )
        self.assertEqual(issues, [], f"Downloads qualification gate failed: {issues}")

    def test_downloads_gate_rejects_stale_m2_sha(self):
        """负锚：旧 M2 漂移 SHA、缺失帧/资源 TSV、inventory_source=unavailable 或非素材标题帧一律阻断。"""
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            dl = root / "Downloads"
            st = root / "staging"
            ev = root / "evidence"
            dl.mkdir()
            st.mkdir()
            ev.mkdir()

            staged_rows = ["engine\tfilename\torig_path\tstaged_path\tsize_bytes\tsha256\tdate\treason"]
            ev_rows = ["engine\tsource_sha\tartifact_sha\tinstalled_sha\taudio\tengine_gaps\tverdict\tnotes"]
            valid_bytes = {}
            valid_shas = {}
            for apk, engine in APK_ENGINE_MAP.items():
                data = f"fresh-2026-12-17-{engine}".encode("utf-8")
                sha = hashlib.sha256(data).hexdigest()
                valid_bytes[apk] = data
                valid_shas[apk] = sha
                (dl / apk).write_bytes(data)
                staged_rows.append(
                    f"{engine}\t{apk}\t{dl / apk}\t{st / apk}\t123\t"
                    f"{_stale_sha(apk)}\t2026-12-17\tstale-m2"
                )
                ev_rows.append(f"{engine}\t{'d' * 64}\t{sha}\t{sha}\tnon-silent\t0\tpass\tfixture")
                _write_passing_frames(ev, engine, sha)
                _write_passing_resources(ev, engine, sha, inventory_source="derived")

            (st / "staged-manifest.tsv").write_text("\n".join(staged_rows) + "\n", encoding="utf-8")
            manifest = ev / "runtime-evidence.tsv"
            manifest.write_text("\n".join(ev_rows) + "\n", encoding="utf-8")
            self.assertEqual(evaluate_downloads_clean(dl, st, evidence_manifest=manifest), [])

            # 1. Downloads 中的 APK 为旧 M2 漂移件（即便伪造 evidence 指向同一 SHA，命中 staged-manifest 仍阻断）
            stale_apk_bytes = b"stale-dec15-m2-dragon"
            stale_sha = hashlib.sha256(stale_apk_bytes).hexdigest()
            (dl / "Dragon-CrySirror.apk").write_bytes(stale_apk_bytes)
            (st / "staged-manifest.tsv").write_text(
                "\n".join(staged_rows).replace(STALE_M2_DOWNLOADS_SHAS["Dragon-CrySirror.apk"], stale_sha) + "\n",
                encoding="utf-8",
            )
            spoof_rows = [
                ev_rows[0],
                f"aoi\t{'d' * 64}\t{stale_sha}\t{stale_sha}\tnon-silent\t0\tpass\tspoof",
                *ev_rows[2:],
            ]
            manifest.write_text("\n".join(spoof_rows) + "\n", encoding="utf-8")
            _write_passing_frames(ev, "aoi", stale_sha)
            _write_passing_resources(ev, "aoi", stale_sha, inventory_source="derived")
            issues_stale = evaluate_downloads_clean(dl, st, evidence_manifest=manifest)
            self.assertEqual(issues_stale, ["unqualified-apk-still-in-downloads:Dragon-CrySirror.apk"])

            # 恢复干净基线
            (dl / "Dragon-CrySirror.apk").write_bytes(valid_bytes["Dragon-CrySirror.apk"])
            (st / "staged-manifest.tsv").write_text("\n".join(staged_rows) + "\n", encoding="utf-8")
            manifest.write_text("\n".join(ev_rows) + "\n", encoding="utf-8")
            _write_passing_frames(ev, "aoi", valid_shas["Dragon-CrySirror.apk"])
            _write_passing_resources(ev, "aoi", valid_shas["Dragon-CrySirror.apk"], inventory_source="derived")

            # 2. SRPG Downloads APK 漂移（文件真实字节 SHA != 最新 runtime-evidence artifact_sha）
            (dl / "新説魔法少女-CrySirror.apk").write_bytes(b"drifted-srpg-b4670952")
            issues_drift = evaluate_downloads_clean(dl, st, evidence_manifest=manifest)
            self.assertEqual(issues_drift, ["unqualified-apk-still-in-downloads:新説魔法少女-CrySirror.apk"])
            (dl / "新説魔法少女-CrySirror.apk").write_bytes(valid_bytes["新説魔法少女-CrySirror.apk"])

            # 3. 结转五台逐台校验：缺失 frames TSV / 缺失 resources TSV / unavailable 资源清单 / 非素材标题帧均阻断
            for apk, engine in APK_ENGINE_MAP.items():
                if engine not in CARRYOVER_ENGINES:
                    continue
                frames_path = ev / f"delivery-frames-{engine}.tsv"
                resources_path = ev / f"delivery-resources-{engine}.tsv"
                saved_frames = frames_path.read_text(encoding="utf-8")
                saved_resources = resources_path.read_text(encoding="utf-8")

                frames_path.unlink()
                self.assertEqual(
                    evaluate_downloads_clean(dl, st, evidence_manifest=manifest),
                    [f"unqualified-apk-still-in-downloads:{apk}"],
                )
                frames_path.write_text(saved_frames, encoding="utf-8")

                resources_path.unlink()
                self.assertEqual(
                    evaluate_downloads_clean(dl, st, evidence_manifest=manifest),
                    [f"unqualified-apk-still-in-downloads:{apk}"],
                )
                resources_path.write_text(saved_resources, encoding="utf-8")

                _write_passing_resources(ev, engine, valid_shas[apk], inventory_source="unavailable")
                self.assertTrue(evaluate_resource_evidence_bound(manifest, engine))
                self.assertTrue(evaluate_frame_evidence_bound(manifest, engine))
                self.assertEqual(
                    evaluate_downloads_clean(dl, st, evidence_manifest=manifest),
                    [f"unqualified-apk-still-in-downloads:{apk}"],
                )
                resources_path.write_text(saved_resources, encoding="utf-8")

                self._frames_fixture(ev, engine, valid_shas[apk], title_asset="visible")
                self.assertTrue(evaluate_frame_evidence_bound(manifest, engine))
                self.assertEqual(
                    evaluate_downloads_clean(dl, st, evidence_manifest=manifest),
                    [f"unqualified-apk-still-in-downloads:{apk}"],
                )
                frames_path.write_text(saved_frames, encoding="utf-8")

    # ---- 02-qlie-krkr-census-and-gate#02.3 ----

    def test_delivery_qlie_and_krkr_registered_and_gate_bound(self):
        """QLIE 与 KiriKiri 纳管统一素材级门禁：DELIVERY/APK_ENGINE_MAP 注册、
        合成夹具正锚与仓内真机验收证据绑定（artifact_sha == installed_sha）。"""
        harness = (REPO_ROOT / "tests" / "test_delivery_path.py").read_text(encoding="utf-8")
        delivery_start = harness.index("DELIVERY = {")
        delivery_block = harness[delivery_start:harness.index("\n}\n", delivery_start)]
        for engine in ("qlie", "krkr"):
            self.assertIn(f"'{engine}': {{", delivery_block,
                          f"{engine} 未注册进 test_delivery_path.DELIVERY")
            self.assertIn(f"'steps': {engine}_steps()", delivery_block,
                          f"{engine} 的 DELIVERY 未挂 {engine}_steps() 步骤表")
            self.assertIn(f"def {engine}_steps():", harness,
                          f"test_delivery_path.py 缺 {engine}_steps()")
            self.assertIn(engine, DERIVED_DELIVERY_ENGINES,
                          f"{engine} 未纳入派生素材/资源门禁引擎集")
        self.assertIn("qlie", APK_ENGINE_MAP.values())
        self.assertIn("krkr", APK_ENGINE_MAP.values())

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            shas = {"qlie": "1" * 64, "krkr": "2" * 64}
            ev_rows = ["engine\tsource_sha\tartifact_sha\tinstalled_sha\taudio\tengine_gaps\tverdict\tnotes"]
            for engine, sha in shas.items():
                ev_rows.append(
                    f"{engine}\t{'a' * 64}\t{sha}\t{sha}\tnon-silent\t0\tpass\tsynthetic")
                self._frames_fixture(root, engine, sha)
                _write_passing_resources(root, engine, sha, inventory_source="derived")
            manifest = root / "runtime-evidence.tsv"
            manifest.write_text("\n".join(ev_rows) + "\n", encoding="utf-8")
            for engine, sha in shas.items():
                self.assertEqual(evaluate_runtime_evidence_bound(manifest, engine), [])
                self.assertEqual(evaluate_frame_evidence_bound(manifest, engine), [])
                self.assertEqual(evaluate_resource_evidence_bound(manifest, engine), [])
                self.assertEqual(
                    pc2android.evaluate_render_evidence_bound(manifest, engine), [],
                    f"{engine} synthetic render-evidence gate failed",
                )
                self.assertEqual(
                    pc2android.evaluate_resource_evidence_bound(manifest, engine), [],
                    f"{engine} synthetic resource-evidence gate failed",
                )

        acc_dir = CARRYOVER_ACCEPTANCE_DIR
        acc_manifest = acc_dir / "runtime-evidence.tsv"
        self.assertTrue(
            acc_manifest.is_file(),
            f"missing carryover runtime-evidence manifest: {acc_manifest}",
        )
        ev_root = render_evidence_root()
        local_ev_dirs = {
            eng: ev_root / eng
            for eng in ("qlie", "krkr")
            if (ev_root / eng / f"delivery-frames-{eng}.tsv").is_file()
        }
        _warm_local_render_evidence_cache(acc_manifest, local_ev_dirs)
        dl = downloads_dir()
        for engine in ("qlie", "krkr"):
            row = _find_runtime_evidence_row(acc_manifest, engine)
            self.assertIsNotNone(
                row, f"{engine} missing from archived runtime-evidence.tsv")
            self.assertGreaterEqual(len(row), 7, f"{engine} malformed runtime-evidence row")
            art_sha = row[2].strip().lower()
            inst_sha = row[3].strip().lower()
            self.assertRegex(art_sha, r"^[0-9a-f]{64}$")
            self.assertEqual(art_sha, inst_sha, f"{engine} artifact_sha != installed_sha")
            self.assertEqual(row[4].strip(), "non-silent", f"{engine} audio not verified")
            self.assertEqual(row[5].strip(), "0", f"{engine} engine_gaps not zero")
            self.assertEqual(row[6].strip(), "pass", f"{engine} verdict not pass")
            self.assertEqual(evaluate_runtime_evidence_bound(acc_manifest, engine), [])
            self.assertEqual(evaluate_resource_evidence_bound(acc_manifest, engine), [])
            self.assertEqual(
                pc2android.evaluate_resource_evidence_bound(acc_manifest, engine), [],
                f"{engine} archived resource gate failed",
            )
            frames_tsv = acc_dir / f"delivery-frames-{engine}.tsv"
            resources_tsv = acc_dir / f"delivery-resources-{engine}.tsv"
            self.assertTrue(
                frames_tsv.is_file(), f"missing archived frames manifest: {frames_tsv}")
            self.assertTrue(
                resources_tsv.is_file(),
                f"missing archived resources manifest: {resources_tsv}",
            )
            frames_text = frames_tsv.read_text(encoding="utf-8")
            self.assertIn(f"# engine={engine}", frames_text)
            self.assertIn(f"# artifact_sha={art_sha}", frames_text)
            resources_text = resources_tsv.read_text(encoding="utf-8")
            self.assertIn("# inventory_source=derived", resources_text)
            self.assertEqual(
                _derived_title_asset_blockers(acc_manifest, engine), [],
                f"{engine} archived title frame asset must be title-background",
            )
            self.assertEqual(
                _derived_resource_inventory_blockers(acc_manifest, engine), [],
                f"{engine} archived resources must be derived inventory",
            )
            parsed_rows = [
                line.split("\t")
                for line in frames_text.splitlines()
                if line.strip() and not line.startswith("#") and not line.startswith("engine\t")
            ]
            self.assertTrue(parsed_rows, f"{engine} frames manifest has no data rows")
            self.assertTrue(
                all(len(cols) == 7 and cols[6].strip() == "passed" for cols in parsed_rows),
                f"{engine} frames manifest contains non-passed rows",
            )
            title_rows = [cols for cols in parsed_rows if cols[1].strip() == "title"]
            play_rows = [cols for cols in parsed_rows if cols[1].strip().startswith("play")]
            self.assertTrue(
                title_rows and play_rows, f"{engine} missing title/play rows in {frames_tsv}")
            self.assertEqual(title_rows[0][4].strip(), "title-background")
            local_ev_dir = local_ev_dirs.get(engine)
            if local_ev_dir is not None:
                self.assertEqual(
                    evaluate_frame_evidence_bound(
                        acc_manifest, engine, evidence_dir=local_ev_dir),
                    [],
                    f"{engine} local screenshot frame gate failed",
                )
                self.assertEqual(
                    evaluate_engine_delivery_bound(
                        acc_manifest, engine, evidence_dir=local_ev_dir),
                    [],
                    f"{engine} local full delivery gate failed",
                )
            apk_name = next(apk for apk, eng in APK_ENGINE_MAP.items() if eng == engine)
            apk_path = dl / apk_name
            if apk_path.is_file():
                self.assertEqual(
                    _sha256_file(apk_path), art_sha,
                    f"{apk_name} SHA mismatch in {dl} vs archived runtime-evidence",
                )

    def test_delivery_qlie_krkr_rejects_missing_frame_manifest(self):
        """负锚：qlie/krkr 缺帧/资源清单、unavailable 资源清单、visible 标题帧、
        artifact_sha != installed_sha 均被对应门禁拒收。"""
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            shas = {"qlie": "3" * 64, "krkr": "4" * 64}
            ev_rows = ["engine\tsource_sha\tartifact_sha\tinstalled_sha\taudio\tengine_gaps\tverdict\tnotes"]
            for engine, sha in shas.items():
                ev_rows.append(
                    f"{engine}\t{'b' * 64}\t{sha}\t{sha}\tnon-silent\t0\tpass\tfixture")
                self._frames_fixture(root, engine, sha)
                _write_passing_resources(root, engine, sha, inventory_source="derived")
            manifest = root / "runtime-evidence.tsv"
            manifest.write_text("\n".join(ev_rows) + "\n", encoding="utf-8")
            for engine, sha in shas.items():
                self.assertEqual(evaluate_runtime_evidence_bound(manifest, engine), [])
                self.assertEqual(pc2android.evaluate_render_evidence_bound(manifest, engine), [])
                self.assertEqual(pc2android.evaluate_resource_evidence_bound(manifest, engine), [])
                frames_path = root / f"delivery-frames-{engine}.tsv"
                resources_path = root / f"delivery-resources-{engine}.tsv"
                saved_frames = frames_path.read_text(encoding="utf-8")
                saved_resources = resources_path.read_text(encoding="utf-8")

                # 1. missing delivery-frames manifest blocks production render gate
                frames_path.unlink()
                frame_errs = pc2android.evaluate_render_evidence_bound(manifest, engine)
                self.assertTrue(
                    any(e.startswith(f"missing-frame-evidence:{engine}") for e in frame_errs),
                    f"{engine} missing frames manifest not blocked: {frame_errs}",
                )
                self.assertTrue(evaluate_frame_evidence_bound(manifest, engine))
                self.assertEqual(
                    pc2android.evaluate_render_evidence_bound(manifest, engine),
                    frame_errs,
                )
                frames_path.write_text(saved_frames, encoding="utf-8")

                # 2. missing delivery-resources manifest blocks both production gates
                resources_path.unlink()
                render_errs = pc2android.evaluate_render_evidence_bound(manifest, engine)
                self.assertTrue(
                    any(e.startswith(f"missing-resource-evidence:{engine}") for e in render_errs),
                    f"{engine} missing resources manifest not blocked: {render_errs}",
                )
                res_errs = pc2android.evaluate_resource_evidence_bound(manifest, engine)
                self.assertTrue(
                    any(e.startswith(f"missing-resource-evidence:{engine}") for e in res_errs),
                    f"{engine} missing resources manifest not blocked: {res_errs}",
                )
                resources_path.write_text(saved_resources, encoding="utf-8")

                # 3. inventory_source=unavailable is refused for qlie/krkr
                _write_passing_resources(root, engine, sha, inventory_source="unavailable")
                res_errs = evaluate_resource_evidence_bound(manifest, engine)
                self.assertTrue(
                    any("inventory_source=unavailable(expected-derived)" in e for e in res_errs),
                    f"{engine} unavailable resource inventory must be blocked: {res_errs}",
                )
                self.assertTrue(evaluate_frame_evidence_bound(manifest, engine))
                expected_doc = {
                    "engine": engine,
                    "status": "available",
                    "inventory_source": "derived",
                    "inventory": {
                        "image": {"count": 1}, "audio": {"count": 1},
                        "video": {"count": 0}, "font": {"count": 1},
                    },
                    "resources": [
                        {"kind": "image", "name": "image:fixture"},
                        {"kind": "audio", "name": "audio:fixture"},
                        {"kind": "font", "name": "font:fixture"},
                    ],
                }
                prod_res_errs = pc2android.evaluate_resource_evidence_bound(
                    manifest, engine, root, game_dir=root,
                    expected_resources=expected_doc,
                )
                self.assertTrue(
                    any("inventory_source=unavailable(expected-derived)" in e
                        for e in prod_res_errs),
                    f"{engine} production resource gate allowed unavailable: {prod_res_errs}",
                )
                _write_passing_resources(root, engine, sha, inventory_source="derived")

                # 4. title frame degraded to visible is refused by derived title gate
                self._frames_fixture(root, engine, sha, title_asset="visible")
                title_errs = evaluate_frame_evidence_bound(manifest, engine)
                self.assertTrue(
                    any(f"frame-asset-failed:{engine}:title" in e for e in title_errs),
                    f"{engine} visible title asset must be blocked: {title_errs}",
                )
                self.assertTrue(
                    any(f"frame-asset-failed:{engine}:title" in e
                        for e in evaluate_engine_delivery_bound(manifest, engine)),
                )
                frames_path.write_text(saved_frames, encoding="utf-8")

                # 5. artifact_sha != installed_sha is refused by runtime evidence gate
                rows = ev_rows[:]
                for idx, line in enumerate(rows):
                    if line.startswith(engine + "\t"):
                        cols = line.split("\t")
                        cols[3] = "9" * 64
                        rows[idx] = "\t".join(cols)
                bad_manifest = root / "runtime-evidence-mismatch.tsv"
                bad_manifest.write_text("\n".join(rows) + "\n", encoding="utf-8")
                runtime_errs = evaluate_runtime_evidence_bound(bad_manifest, engine)
                self.assertTrue(
                    any(e.startswith(f"sha-mismatch:{engine}") for e in runtime_errs),
                    f"{engine} artifact/installed sha mismatch not blocked: {runtime_errs}",
                )
                self.assertTrue(evaluate_engine_delivery_bound(bad_manifest, engine))

    # ---- 04-rgss-unified-gate#04.3 ----

    def test_delivery_rgss_unified_tsv_gate_bound(self):
        """RGSS1/2/3 统一 TSV 门禁：派生素材/资源推导 + 帧/资源清单生产门禁绑定。"""
        harness = (REPO_ROOT / "tests" / "test_delivery_path.py").read_text(
            encoding="utf-8")
        self.assertIn("RGSS_DELIVERY_SPEC = {", harness)
        self.assertIn("def rgss_steps(", harness)
        self.assertIn("def rgss_delivery_evidence(", harness)
        self.assertIn("write_unified_tsv_evidence", harness)
        for engine in RGSS_ENGINES:
            self.assertIn(f"'{engine}': {{", harness)

        fixtures = {
            "rgss1": (("Graphics", "Titles"), "TitleA.png",
                      "System.rxdata", "@title_name", "TitleA"),
            "rgss2": (("Graphics", "System"), "Title.png",
                      "System.rvdata", "@game_title", "Game2"),
            "rgss3": (("Graphics", "Titles1"), "Title1.png",
                      "System.rvdata2", "@title1_name", "Title1"),
        }
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            ev_dir = root / "evidence"
            ev_dir.mkdir()
            artifact = root / "rgss.apk"
            artifact.write_bytes(b"rgss-unified-artifact")
            sha = _sha256_file(artifact)
            ev_rows = [
                "engine\tsource_sha\tartifact_sha\tinstalled_sha\taudio\t"
                "engine_gaps\tverdict\tnotes"
            ]
            game_dirs = {}
            for index, engine in enumerate(RGSS_ENGINES, 1):
                rel_dir, title_name, system_name, field, value = fixtures[engine]
                game = root / f"game-{engine}"
                game_dirs[engine] = game
                title_dir = game.joinpath(*rel_dir)
                title_dir.mkdir(parents=True)
                (game / "Data").mkdir(parents=True)
                (game / "Audio" / "BGM").mkdir(parents=True)
                (game / "Game.ini").write_text("[Game]\r\n", encoding="utf-8")
                (game / "Data" / system_name).write_bytes(
                    _rgss_marshal_system(field, value))
                _write_rgb_png(title_dir / title_name, width=16, height=12)
                (game / "Audio" / "BGM" / "theme.ogg").write_bytes(
                    b"OggS" + b"\x00" * 16)
                derived = render_evidence.derive_expected_resources(engine, game)
                self.assertEqual(derived["status"], "available")
                self.assertEqual(derived["inventory_source"], "derived")
                self.assertEqual(
                    derived["key_resources"].get("title-background"),
                    "/".join((*rel_dir, title_name)),
                )
                assets = render_evidence.expected_assets(engine, game)
                self.assertEqual(assets["status"], "available")
                title_frame = ev_dir / f"{engine}-title.png"
                title_frame.write_bytes(
                    assets["assets"]["title-background"]["bytes"])
                play_frame = ev_dir / f"{engine}-play-after.png"
                _write_rgb_png(play_frame, width=17, height=12)
                frame_rows = [
                    {"engine": engine, "step": "title",
                     "frame": title_frame.name,
                     "sha256": _sha256_file(title_frame),
                     "asset": "title-background", "score": 1.0,
                     "verdict": "passed"},
                    {"engine": engine, "step": "play-scene",
                     "frame": play_frame.name,
                     "sha256": _sha256_file(play_frame),
                     "asset": "visible", "score": 0.9, "verdict": "passed"},
                ]
                render_evidence.write_frames_manifest(
                    ev_dir / f"delivery-frames-{engine}.tsv", frame_rows,
                    engine=engine, artifact_sha=sha)
                observations = {
                    "frames": frame_rows,
                    "audio": {
                        "records": [{"non_silent": True, "open_error": ""}],
                        "errors": [],
                    },
                    "translation": [{
                        "step": "translate-title", "state": "passed",
                        "counts": {"matched": 1, "missed": 0,
                                   "missing_glyphs": 0},
                    }],
                    "video": [],
                    "substitutions": [],
                }
                res_rows, inv_source = render_evidence.build_resource_manifest_rows(
                    engine, derived, observations)
                self.assertEqual(inv_source, "derived")
                render_evidence.write_resources_manifest(
                    ev_dir / f"delivery-resources-{engine}.tsv", res_rows,
                    engine=engine, artifact_sha=sha,
                    inventory_source=inv_source)
                ev_rows.append(
                    f"{engine}\t{'a' * 64}\t{sha}\t{sha}\tnon-silent\t0\tpass\t"
                    f"synthetic-{index}")
            manifest = ev_dir / "runtime-evidence.tsv"
            manifest.write_text("\n".join(ev_rows) + "\n", encoding="utf-8")
            for engine in RGSS_ENGINES:
                frames_tsv = ev_dir / f"delivery-frames-{engine}.tsv"
                resources_tsv = ev_dir / f"delivery-resources-{engine}.tsv"
                self.assertEqual(
                    render_evidence.verify_frames_manifest(
                        frames_tsv, engine, artifact_sha=sha), [])
                self.assertEqual(
                    render_evidence.verify_resource_manifest(
                        resources_tsv, engine, artifact_sha=sha,
                        game_dir=game_dirs[engine]), [])
                self.assertEqual(
                    pc2android.evaluate_render_evidence_bound(
                        manifest, engine, ev_dir), [])
                self.assertEqual(
                    pc2android.evaluate_resource_evidence_bound(
                        manifest, engine, ev_dir,
                        game_dir=game_dirs[engine]), [])
                self.assertEqual(
                    evaluate_frame_evidence_bound(manifest, engine, ev_dir), [])
                self.assertEqual(
                    evaluate_resource_evidence_bound(manifest, engine, ev_dir), [])

            engine = "rgss3"
            frames_tsv = ev_dir / f"delivery-frames-{engine}.tsv"
            resources_tsv = ev_dir / f"delivery-resources-{engine}.tsv"
            saved_frames = frames_tsv.read_text(encoding="utf-8")
            saved_resources = resources_tsv.read_text(encoding="utf-8")

            frames_tsv.unlink()
            self.assertIn(
                f"missing-frame-evidence:{engine}",
                render_evidence.verify_frames_manifest(
                    frames_tsv, engine, artifact_sha=sha),
            )
            self.assertTrue(
                pc2android.evaluate_render_evidence_bound(manifest, engine, ev_dir))
            frames_tsv.write_text(saved_frames, encoding="utf-8")

            resources_tsv.unlink()
            self.assertIn(
                f"missing-resource-evidence:{engine}",
                render_evidence.verify_resource_manifest(
                    resources_tsv, engine, artifact_sha=sha),
            )
            self.assertTrue(
                pc2android.evaluate_resource_evidence_bound(
                    manifest, engine, ev_dir))
            resources_tsv.write_text(saved_resources, encoding="utf-8")

            resources_tsv.write_text(
                saved_resources.replace(
                    "# inventory_source=derived",
                    "# inventory_source=unavailable"),
                encoding="utf-8")
            self.assertTrue(any(
                "inventory_source=unavailable(expected-derived)" in err
                for err in render_evidence.verify_resource_manifest(
                    resources_tsv, engine, artifact_sha=sha)))
            self.assertTrue(
                pc2android.evaluate_resource_evidence_bound(
                    manifest, engine, ev_dir))
            self.assertTrue(
                pc2android.evaluate_render_evidence_bound(manifest, engine, ev_dir))
            resources_tsv.write_text(saved_resources, encoding="utf-8")

            frames_tsv.write_text(
                saved_frames.replace(f"# artifact_sha={sha}",
                                     f"# artifact_sha={'f' * 64}"),
                encoding="utf-8")
            self.assertTrue(any(
                "frame-evidence-sha-mismatch" in err
                for err in render_evidence.verify_frames_manifest(
                    frames_tsv, engine, artifact_sha=sha)))
            self.assertTrue(
                pc2android.evaluate_render_evidence_bound(manifest, engine, ev_dir))
            frames_tsv.write_text(saved_frames, encoding="utf-8")

            resources_tsv.write_text(
                saved_resources.replace(f"# artifact_sha={sha}",
                                        f"# artifact_sha={'e' * 64}"),
                encoding="utf-8")
            self.assertTrue(any(
                "resource-sha-mismatch" in err
                for err in render_evidence.verify_resource_manifest(
                    resources_tsv, engine, artifact_sha=sha)))
            self.assertTrue(
                pc2android.evaluate_resource_evidence_bound(
                    manifest, engine, ev_dir))
            resources_tsv.write_text(saved_resources, encoding="utf-8")
            self.assertEqual(
                pc2android.evaluate_render_evidence_bound(manifest, engine, ev_dir),
                [])

            rgss_tool = _load_rgss_evidence_tool()
            tool_path = REPO_ROOT / "tools" / "rgss3_runtime_evidence.py"
            reg_title = (game_dirs["rgss3"] / "Graphics" / "Titles1"
                         / "Title1.png")
            reg_play = root / "reg-play.png"
            reg_black = root / "reg-black.png"
            _write_rgb_png(reg_play, width=17, height=12)
            _write_solid_png(reg_black, rgb=(0, 0, 0), width=16, height=16)

            with self.assertRaises(rgss_tool.UnifiedEvidenceError,
                                   msg="frames=None 未显式开启合成开关应拒绝"):
                rgss_tool.write_unified_tsv_evidence(
                    source=game_dirs["rgss3"], artifact=artifact,
                    out_dir=root / "reg-no-frames", engine="rgss3",
                    installed_sha=sha)
            with self.assertRaises(rgss_tool.UnifiedEvidenceError,
                                   msg="缺 installed_sha 应拒绝冒充 artifact_sha"):
                rgss_tool.write_unified_tsv_evidence(
                    source=game_dirs["rgss3"], artifact=artifact,
                    out_dir=root / "reg-no-sha", engine="rgss3",
                    frames=[("title", reg_title), ("play-scene", reg_play)],
                    audio="non-silent", engine_gaps=0)

            black_dir = root / "reg-black-evidence"
            rgss_tool.write_unified_tsv_evidence(
                source=game_dirs["rgss3"], artifact=artifact,
                out_dir=black_dir, engine="rgss3", installed_sha=sha,
                frames=[("title", reg_black), ("play-scene", reg_play)],
                audio="non-silent", engine_gaps=0)
            black_rows = [
                line.split("\t") for line in (
                    black_dir / "runtime-evidence.tsv").read_text(
                        encoding="utf-8").splitlines()
                if line.strip() and not line.startswith("engine\t")
            ]
            self.assertEqual(black_rows[0][6], "fail",
                             "失败全黑帧不得产出 verdict=pass")
            self.assertTrue(pc2android.evaluate_render_evidence_bound(
                black_dir / "runtime-evidence.tsv", "rgss3", black_dir))
            with self.assertRaises(rgss_tool.UnifiedEvidenceError,
                                   msg="帧失败时强传 verdict=pass 应拒绝"):
                rgss_tool.write_unified_tsv_evidence(
                    source=game_dirs["rgss3"], artifact=artifact,
                    out_dir=root / "reg-force-pass", engine="rgss3",
                    installed_sha=sha,
                    frames=[("title", reg_black), ("play-scene", reg_play)],
                    audio="non-silent", engine_gaps=0, verdict="pass")

            cli_dir = root / "reg-cli-tsv"
            blocked = subprocess.run(
                [sys.executable, str(tool_path),
                 "--source", str(game_dirs["rgss3"]), "--artifact", str(artifact),
                 "--json", str(root / "reg-cli-source-only.json"),
                 "--source-only", "--tsv-dir", str(cli_dir)],
                capture_output=True, text=True, timeout=120)
            self.assertNotEqual(blocked.returncode, 0,
                                "--source-only --tsv-dir CLI 必须阻断")
            cli_runtime = cli_dir / "runtime-evidence.tsv"
            if cli_runtime.is_file():
                self.assertTrue(pc2android.evaluate_render_evidence_bound(
                    cli_runtime, "rgss3", cli_dir))
            else:
                self.assertFalse(cli_dir.is_dir() and any(cli_dir.iterdir()))
            no_frames = subprocess.run(
                [sys.executable, str(tool_path),
                 "--source", str(game_dirs["rgss3"]), "--artifact", str(artifact),
                 "--json", str(root / "reg-cli-no-frames.json"),
                 "--tsv-dir", str(root / "reg-cli-no-frames")],
                capture_output=True, text=True, timeout=120)
            self.assertNotEqual(no_frames.returncode, 0,
                                "缺实拍帧/音频的 --tsv-dir CLI 必须阻断")

            loose = root / "reg-loose"
            (loose / "Data").mkdir(parents=True)
            (loose / "Data" / "System.rvdata2").write_bytes(
                _rgss_marshal_system("@title1_name", "Title1"))
            (loose / "Game.ini").write_text("[Game]\r\n", encoding="utf-8")
            loose_json = root / "reg-loose.json"
            loose_run = subprocess.run(
                [sys.executable, str(tool_path), "--source", str(loose),
                 "--artifact", str(artifact), "--json", str(loose_json),
                 "--source-only"],
                capture_output=True, text=True, timeout=120)
            self.assertEqual(loose_run.returncode, 0, loose_run.stderr)
            loose_manifest = json.loads(
                loose_json.read_text(encoding="utf-8"))
            self.assertIn("Game.ini", loose_manifest["source"]["files"])
            self.assertIn("Data/System.rvdata2",
                          loose_manifest["source"]["files"])

            loose_bad = root / "reg-loose-no-ini"
            (loose_bad / "Data").mkdir(parents=True)
            (loose_bad / "Data" / "System.rvdata2").write_bytes(
                _rgss_marshal_system("@title1_name", "Title1"))
            loose_bad_run = subprocess.run(
                [sys.executable, str(tool_path), "--source", str(loose_bad),
                 "--artifact", str(artifact),
                 "--json", str(root / "reg-loose-bad.json"), "--source-only"],
                capture_output=True, text=True, timeout=120)
            self.assertNotEqual(loose_bad_run.returncode, 0,
                                "散装 Data/ 缺 Game.ini 应被源校验阻断")

            upper = root / "reg-upper"
            upper.mkdir()
            upper_archive = render_evidence._rgss3_archive.build([
                ("Graphics/Titles1/Title1.png", reg_title.read_bytes()),
            ])
            (upper / "GAME.RGSS3A").write_bytes(upper_archive)
            (upper / "Game.ini").write_text("[Game]\r\n", encoding="utf-8")
            upper_json = root / "reg-upper.json"
            upper_run = subprocess.run(
                [sys.executable, str(tool_path), "--source", str(upper),
                 "--artifact", str(artifact), "--json", str(upper_json),
                 "--source-only"],
                capture_output=True, text=True, timeout=120)
            self.assertEqual(upper_run.returncode, 0, upper_run.stderr)
            upper_manifest = json.loads(upper_json.read_text(encoding="utf-8"))
            self.assertIn("GAME.RGSS3A", upper_manifest["source"]["files"])

            def symbol(name):
                payload = name.encode("utf-8")
                return b":" + _rgss_fixnum(len(payload)) + payload

            text = b"Title1"
            regex_stream = (
                b"\x04\x08o" + symbol("RPG::System") + _rgss_fixnum(2)
                + symbol("@title1_name")
                + b'I"' + _rgss_fixnum(len(text)) + text
                + _rgss_fixnum(1) + symbol("E") + b"T"
                + symbol("@re")
                + b"I/" + _rgss_fixnum(3) + b"abc" + b"\x00"
                + _rgss_fixnum(1) + symbol("E") + b"T"
            )
            self.assertEqual(
                render_evidence._rgss_title_names(regex_stream),
                {"@title1_name": "Title1"},
                "I/ Regexp 不应使系统标题名解析退化")
            u_stream = (
                b"\x04\x08[" + _rgss_fixnum(2)
                + b"U" + symbol("MyKlass")
                + b"[" + _rgss_fixnum(1)
                + b'"' + _rgss_fixnum(1) + b"a"
                + b"@" + _rgss_fixnum(2)
            )
            reader = render_evidence._RgssMarshalReader(u_stream)
            reader.pos = 2
            parsed = reader.read_value()
            self.assertEqual(parsed[1], ["a"],
                             "U wrapper 须先占对象槽使 @ 引用索引不漂移")
            candidate_files = {
                "graphics/titles1/title.png": {},
                "graphics/titles1/title.old.png": {},
                "graphics/titles1/notes.txt": {},
            }
            keys = render_evidence._rgss_title_candidate_keys(
                "rgss3", candidate_files, {"@title1_name": "Title"})
            self.assertEqual(keys[0], "graphics/titles1/title.png",
                             "Title.png 必须优先于 Title.old.png")
            self.assertNotIn("graphics/titles1/notes.txt", keys,
                             "非图像扩展名不得进入标题候选")

    # ---- 05-godot-l10n-and-gate#05.3 ----

    def test_delivery_godot_unified_tsv_gate_bound(self):
        harness = (REPO_ROOT / "tests" / "test_delivery_path.py").read_text(
            encoding="utf-8")
        self.assertIn("GODOT_DELIVERY_SPEC = {", harness)
        self.assertIn("def godot_steps(", harness)
        self.assertIn("def godot_delivery_evidence(", harness)
        self.assertIn("def godot_delivery_gate(", harness)
        spec_start = harness.index("GODOT_DELIVERY_SPEC = {")
        spec_block = harness[spec_start:harness.index("\n}\n", spec_start)]
        self.assertIn("'godot': {", spec_block)
        self.assertIn("'steps': godot_steps()", spec_block)
        self.assertIn("write_unified_evidence", harness)
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            game = root / "godot-fixture"
            (game / "art").mkdir(parents=True)
            (game / "audio").mkdir()
            (game / "fonts").mkdir()
            (game / "project.godot").write_text(
                "config_version=5\n\n"
                "[application]\n"
                "config/name=\"GodotFixture\"\n"
                "run/main_scene=\"res://main.tscn\"\n"
                "config/features=PackedStringArray(\"4.7\", \"GL Compatibility\")\n"
                "config/icon=\"res://art/title.png\"\n"
                "boot_splash/image=\"res://art/title.png\"\n",
                encoding="utf-8")
            (game / "main.tscn").write_text(
                '[gd_scene format=3]\n\n[node name="Main" type="Control"]\n',
                encoding="utf-8")
            (game / "Main.cs").write_text(
                "public partial class Main : Node { }\n", encoding="utf-8")
            (game / "Fixture.csproj").write_text(
                '<Project Sdk="Godot.NET.Sdk/4.7.2">\n</Project>\n',
                encoding="utf-8")
            _write_rgb_png(game / "art" / "title.png", width=16, height=12)
            (game / "audio" / "theme.ogg").write_bytes(b"OggS" + b"\x00" * 16)
            (game / "fonts" / "ui.ttf").write_bytes(
                b"\x00\x01\x00\x00" + b"\x00" * 32)
            artifact = root / "Godot-Probe.apk"
            artifact.write_bytes(b"godot-unified-artifact")
            sha = _sha256_file(artifact)
            ev_dir = root / "evidence"
            ev_dir.mkdir()
            derived = render_evidence.derive_expected_resources("godot", game)
            self.assertEqual(derived["status"], "available")
            self.assertEqual(derived["inventory_source"], "derived")
            self.assertGreater(derived["inventory"]["image"]["count"], 0)
            self.assertGreater(derived["inventory"]["audio"]["count"], 0)
            self.assertGreater(derived["inventory"]["font"]["count"], 0)
            self.assertEqual(
                derived["key_resources"].get("title-background"),
                "art/title.png")
            assets = render_evidence.expected_assets("godot", game)
            self.assertEqual(assets["status"], "available")
            title_spec = assets["assets"]["title-background"]
            title_frame = ev_dir / "godot-title.png"
            title_frame.write_bytes(title_spec["bytes"])
            play_frame = ev_dir / "godot-play-after.png"
            _write_rgb_png(play_frame, width=17, height=12)
            frame_rows = [
                {"engine": "godot", "step": "title",
                 "frame": title_frame.name,
                 "sha256": _sha256_file(title_frame),
                 "asset": "title-background", "score": 1.0,
                 "verdict": "passed"},
                {"engine": "godot", "step": "play-scene",
                 "frame": play_frame.name,
                 "sha256": _sha256_file(play_frame),
                 "asset": "visible", "score": 0.9, "verdict": "passed"},
            ]
            frames_tsv = render_evidence.write_frames_manifest(
                ev_dir / "delivery-frames-godot.tsv", frame_rows,
                engine="godot", artifact_sha=sha)
            observations = {
                "frames": frame_rows,
                "audio": {
                    "records": [{"non_silent": True, "open_error": ""}],
                    "errors": [],
                },
                "translation": [{
                    "step": "translate-title", "state": "passed",
                    "counts": {"matched": 1, "missed": 0,
                               "missing_glyphs": 0},
                }],
                "video": [],
                "substitutions": [],
            }
            resource_rows, inv_source = render_evidence.build_resource_manifest_rows(
                "godot", derived, observations)
            self.assertEqual(inv_source, "derived")
            resources_tsv = render_evidence.write_resources_manifest(
                ev_dir / "delivery-resources-godot.tsv", resource_rows,
                engine="godot", artifact_sha=sha, inventory_source=inv_source)
            manifest = ev_dir / "runtime-evidence.tsv"
            manifest.write_text(
                "engine\tsource_sha\tartifact_sha\tinstalled_sha\taudio\t"
                "engine_gaps\tverdict\tnotes\n"
                f"godot\t{'a' * 64}\t{sha}\t{sha}\tnon-silent\t0\tpass\t"
                "synthetic-godot\n", encoding="utf-8")
            self.assertEqual(evaluate_runtime_evidence_bound(manifest, "godot"), [])
            self.assertEqual(evaluate_frame_evidence_bound(manifest, "godot", ev_dir), [])
            self.assertEqual(evaluate_resource_evidence_bound(manifest, "godot", ev_dir), [])
            self.assertEqual(
                pc2android.evaluate_render_evidence_bound(manifest, "godot", ev_dir), [])
            self.assertEqual(
                pc2android.evaluate_resource_evidence_bound(
                    manifest, "godot", ev_dir, game_dir=game), [])
            self.assertEqual(
                _derived_title_asset_blockers(manifest, "godot", ev_dir), [])
            self.assertEqual(
                _derived_resource_inventory_blockers(manifest, "godot", ev_dir), [])
            saved_frames = frames_tsv.read_text(encoding="utf-8")
            saved_resources = resources_tsv.read_text(encoding="utf-8")

            frames_tsv.unlink()
            self.assertIn(
                "missing-frame-evidence:godot",
                pc2android.evaluate_render_evidence_bound(manifest, "godot", ev_dir))
            frames_tsv.write_text(saved_frames, encoding="utf-8")

            resources_tsv.write_text(
                saved_resources.replace(
                    "# inventory_source=derived",
                    "# inventory_source=unavailable"),
                encoding="utf-8")
            self.assertIn(
                "resource-inventory-mismatch:godot:"
                "inventory_source=unavailable(expected-derived)",
                render_evidence.verify_resource_manifest(
                    resources_tsv, "godot", artifact_sha=sha))
            self.assertTrue(pc2android.evaluate_resource_evidence_bound(
                manifest, "godot", ev_dir))
            self.assertTrue(evaluate_frame_evidence_bound(manifest, "godot", ev_dir))
            resources_tsv.write_text(saved_resources, encoding="utf-8")

            frames_tsv.write_text(
                saved_frames.replace(
                    f"# artifact_sha={sha}", f"# artifact_sha={'f' * 64}"),
                encoding="utf-8")
            self.assertTrue(any(
                "frame-evidence-sha-mismatch" in error
                for error in render_evidence.verify_frames_manifest(
                    frames_tsv, "godot", artifact_sha=sha)))
            self.assertTrue(
                pc2android.evaluate_render_evidence_bound(manifest, "godot", ev_dir))
            frames_tsv.write_text(saved_frames, encoding="utf-8")

            resources_tsv.write_text(
                saved_resources.replace(
                    f"# artifact_sha={sha}", f"# artifact_sha={'e' * 64}"),
                encoding="utf-8")
            self.assertTrue(any(
                "resource-sha-mismatch" in error
                for error in render_evidence.verify_resource_manifest(
                    resources_tsv, "godot", artifact_sha=sha)))
            self.assertTrue(
                pc2android.evaluate_resource_evidence_bound(manifest, "godot", ev_dir))
            resources_tsv.write_text(saved_resources, encoding="utf-8")
            self.assertEqual(
                pc2android.evaluate_render_evidence_bound(manifest, "godot", ev_dir), [])

    # ---- 06-webview-preflight-and-e2e-closure#06.2 ----

    def test_delivery_webview_unified_tsv_gate_bound(self):
        harness = (REPO_ROOT / "tests" / "test_delivery_path.py").read_text(
            encoding="utf-8")
        self.assertIn("WEBVIEW_DELIVERY_SPEC = {", harness)
        self.assertIn("def webview_steps(", harness)
        self.assertIn("def webview_delivery_evidence(", harness)
        self.assertIn("def webview_delivery_gate(", harness)
        spec_start = harness.index("WEBVIEW_DELIVERY_SPEC = {")
        spec_block = harness[spec_start:harness.index("\n}\n", spec_start)]
        for engine in ("rmmv", "rmmz", "electron"):
            self.assertIn(f"'{engine}': {{", spec_block)
            self.assertIn(f"'steps': webview_steps('{engine}')", spec_block)

        def encrypt_rpgm(raw: bytes, key_hex: str) -> bytes:
            key = bytes.fromhex(key_hex)
            head = bytes(raw[i] ^ key[i] for i in range(16))
            return b"RPGMV\x00\x00\x00\x00\x03\x01\x00\x00\x00\x00\x00" + head + raw[16:]

        def write_asar(path: Path, files: dict) -> None:
            path.parent.mkdir(parents=True, exist_ok=True)
            tree: dict = {}
            payload = bytearray()
            for name in sorted(files):
                data = files[name]
                if isinstance(data, str):
                    data = data.encode("utf-8")
                elif isinstance(data, dict):
                    data = json.dumps(data).encode("utf-8")
                parts = name.split("/")
                node = tree
                for part in parts[:-1]:
                    node = node.setdefault(part, {"files": {}})["files"]
                node[parts[-1]] = {"size": len(data), "offset": str(len(payload))}
                payload.extend(data)
            header_json = json.dumps({"files": tree}, separators=(",", ":")).encode("utf-8")
            pad = (4 - (len(header_json) % 4)) % 4
            header_pickle = (
                struct.pack("<II", 4 + len(header_json) + pad, len(header_json))
                + header_json + b"\x00" * pad
            )
            size_pickle = struct.pack("<II", 4, len(header_pickle))
            path.write_bytes(size_pickle + header_pickle + bytes(payload))

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            key_hex = "fedcba9876543210fedcba9876543210"
            sample_png = root / "sample.png"
            _write_rgb_png(sample_png, width=16, height=12)
            raw_png = sample_png.read_bytes()

            rmmv = root / "rmmv-fixture"
            for sub in ("www/data", "www/js", "www/img/titles1", "www/audio/bgm", "www/fonts"):
                (rmmv / sub).mkdir(parents=True)
            (rmmv / "www/index.html").write_text("<html></html>", encoding="utf-8")
            (rmmv / "www/js/rpg_core.js").write_text("// mv\n", encoding="utf-8")
            (rmmv / "www/data/System.json").write_text(json.dumps({
                "gameTitle": "MVGate", "title1Name": "TitleMV",
                "hasEncryptedImages": True, "encryptionKey": key_hex,
            }), encoding="utf-8")
            (rmmv / "www/img/titles1/TitleMV.rpgmvp").write_bytes(encrypt_rpgm(raw_png, key_hex))
            (rmmv / "www/audio/bgm/theme.rpgmvo").write_bytes(b"RPGMV" + b"\x00" * 24)
            (rmmv / "www/fonts/ui.ttf").write_bytes(b"\x00\x01\x00\x00" + b"\x00" * 32)

            rmmz = root / "rmmz-fixture"
            for sub in ("data", "js", "img/titles1", "audio/bgm", "fonts"):
                (rmmz / sub).mkdir(parents=True)
            (rmmz / "index.html").write_text("<html></html>", encoding="utf-8")
            (rmmz / "js/rmmz_core.js").write_text("// mz\n", encoding="utf-8")
            (rmmz / "data/System.json").write_text(json.dumps({
                "gameTitle": "MZGate", "title1Name": "TitleMZ",
                "hasEncryptedImages": True, "encryptionKey": key_hex,
            }), encoding="utf-8")
            (rmmz / "img/titles1/TitleMZ.png_").write_bytes(encrypt_rpgm(raw_png, key_hex))
            (rmmz / "audio/bgm/theme.ogg_").write_bytes(b"RPGMV" + b"\x00" * 24)
            (rmmz / "fonts/ui.woff2").write_bytes(b"wOF2" + b"\x00" * 32)

            electron = root / "electron-fixture"
            write_asar(electron / "resources/app.asar", {
                "package.json": {"name": "elec-gate", "main": "main.js"},
                "main.js": "win.loadFile('index.html');\n",
                "index.html": '<html><body><img src="art/title.png"></body></html>',
                "art/title.png": raw_png,
                "audio/bgm.mp3": b"ID3" + b"\x00" * 24,
                "fonts/ui.otf": b"OTTO" + b"\x00" * 32,
            })

            fixtures = (
                ("rmmv", rmmv, "img/titles1/TitleMV.rpgmvp"),
                ("rmmz", rmmz, "img/titles1/TitleMZ.png_"),
                ("electron", electron, "resources/app.asar!art/title.png"),
            )
            for engine, game, expected_title in fixtures:
                with self.subTest(engine=engine):
                    artifact = root / f"{engine}-Probe.apk"
                    artifact.write_bytes(f"{engine}-unified-artifact".encode("utf-8"))
                    sha = _sha256_file(artifact)
                    ev_dir = root / f"evidence-{engine}"
                    ev_dir.mkdir()
                    derived = render_evidence.derive_expected_resources(engine, game)
                    self.assertEqual(derived["status"], "available")
                    self.assertEqual(derived["inventory_source"], "derived")
                    self.assertGreater(derived["inventory"]["image"]["count"], 0)
                    self.assertGreater(derived["inventory"]["audio"]["count"], 0)
                    self.assertGreater(derived["inventory"]["font"]["count"], 0)
                    self.assertEqual(
                        derived["key_resources"].get("title-background"),
                        expected_title)
                    assets = render_evidence.expected_assets(engine, game)
                    self.assertEqual(assets["status"], "available")
                    title_spec = assets["assets"]["title-background"]
                    title_frame = ev_dir / f"{engine}-title.png"
                    title_frame.write_bytes(title_spec["bytes"])
                    play_frame = ev_dir / f"{engine}-play-after.png"
                    _write_rgb_png(play_frame, width=17, height=12)
                    frame_rows = [
                        {"engine": engine, "step": "title",
                         "frame": title_frame.name,
                         "sha256": _sha256_file(title_frame),
                         "asset": "title-background", "score": 1.0,
                         "verdict": "passed"},
                        {"engine": engine, "step": "play-scene",
                         "frame": play_frame.name,
                         "sha256": _sha256_file(play_frame),
                         "asset": "visible", "score": 0.9, "verdict": "passed"},
                    ]
                    frames_tsv = render_evidence.write_frames_manifest(
                        ev_dir / f"delivery-frames-{engine}.tsv", frame_rows,
                        engine=engine, artifact_sha=sha)
                    observations = {
                        "frames": frame_rows,
                        "audio": {
                            "records": [{"non_silent": True, "open_error": ""}],
                            "errors": [],
                        },
                        "translation": [{
                            "step": "translate-title", "state": "passed",
                            "counts": {"matched": 1, "missed": 0, "missing_glyphs": 0},
                        }],
                        "video": [],
                        "substitutions": [],
                    }
                    resource_rows, inv_source = render_evidence.build_resource_manifest_rows(
                        engine, derived, observations)
                    self.assertEqual(inv_source, "derived")
                    resources_tsv = render_evidence.write_resources_manifest(
                        ev_dir / f"delivery-resources-{engine}.tsv", resource_rows,
                        engine=engine, artifact_sha=sha, inventory_source=inv_source)
                    manifest = ev_dir / "runtime-evidence.tsv"
                    manifest.write_text(
                        "engine\tsource_sha\tartifact_sha\tinstalled_sha\taudio\t"
                        "engine_gaps\tverdict\tnotes\n"
                        f"{engine}\t{'a' * 64}\t{sha}\t{sha}\tnon-silent\t0\tpass\t"
                        f"synthetic-{engine}\n", encoding="utf-8")
                    self.assertEqual(evaluate_runtime_evidence_bound(manifest, engine), [])
                    self.assertEqual(evaluate_frame_evidence_bound(manifest, engine, ev_dir), [])
                    self.assertEqual(evaluate_resource_evidence_bound(manifest, engine, ev_dir), [])
                    self.assertEqual(
                        pc2android.evaluate_render_evidence_bound(manifest, engine, ev_dir), [])
                    self.assertEqual(
                        pc2android.evaluate_resource_evidence_bound(
                            manifest, engine, ev_dir, game_dir=game), [])
                    self.assertEqual(_derived_title_asset_blockers(manifest, engine, ev_dir), [])
                    self.assertEqual(_derived_resource_inventory_blockers(manifest, engine, ev_dir), [])

                    saved_frames = frames_tsv.read_text(encoding="utf-8")
                    saved_resources = resources_tsv.read_text(encoding="utf-8")

                    frames_tsv.unlink()
                    self.assertIn(
                        f"missing-frame-evidence:{engine}",
                        pc2android.evaluate_render_evidence_bound(manifest, engine, ev_dir))
                    frames_tsv.write_text(saved_frames, encoding="utf-8")

                    frames_tsv.write_text(
                        saved_frames.replace("\ttitle-background\t", "\tvisible\t"),
                        encoding="utf-8")
                    self.assertTrue(any(
                        "expected-title-background" in err
                        for err in render_evidence.verify_frames_manifest(
                            frames_tsv, engine, artifact_sha=sha)))
                    self.assertTrue(_derived_title_asset_blockers(manifest, engine, ev_dir))
                    frames_tsv.write_text(saved_frames, encoding="utf-8")

                    resources_tsv.write_text(
                        saved_resources.replace(
                            "# inventory_source=derived",
                            "# inventory_source=unavailable"),
                        encoding="utf-8")
                    self.assertIn(
                        f"resource-inventory-mismatch:{engine}:"
                        "inventory_source=unavailable(expected-derived)",
                        render_evidence.verify_resource_manifest(
                            resources_tsv, engine, artifact_sha=sha))
                    self.assertTrue(
                        pc2android.evaluate_resource_evidence_bound(manifest, engine, ev_dir))
                    self.assertTrue(evaluate_frame_evidence_bound(manifest, engine, ev_dir))
                    resources_tsv.write_text(saved_resources, encoding="utf-8")

                    frames_tsv.write_text(
                        saved_frames.replace(
                            f"# artifact_sha={sha}", f"# artifact_sha={'f' * 64}"),
                        encoding="utf-8")
                    self.assertTrue(any(
                        "frame-evidence-sha-mismatch" in err
                        for err in render_evidence.verify_frames_manifest(
                            frames_tsv, engine, artifact_sha=sha)))
                    self.assertTrue(
                        pc2android.evaluate_render_evidence_bound(manifest, engine, ev_dir))
                    frames_tsv.write_text(saved_frames, encoding="utf-8")

                    resources_tsv.write_text(
                        saved_resources.replace(
                            f"# artifact_sha={sha}", f"# artifact_sha={'e' * 64}"),
                        encoding="utf-8")
                    self.assertTrue(any(
                        "resource-sha-mismatch" in err
                        for err in render_evidence.verify_resource_manifest(
                            resources_tsv, engine, artifact_sha=sha)))
                    self.assertTrue(
                        pc2android.evaluate_resource_evidence_bound(manifest, engine, ev_dir))
                    resources_tsv.write_text(saved_resources, encoding="utf-8")

                    self.assertEqual(
                        pc2android.evaluate_render_evidence_bound(manifest, engine, ev_dir), [])


if __name__ == "__main__":
    unittest.main()
