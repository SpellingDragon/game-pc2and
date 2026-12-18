#!/usr/bin/env python3
"""rgss3 真机验收 runtime-evidence 采集器（05 域准备件，W4 全量验收用）。

三层 SHA-256 绑定（与 openspec-multilevel-planning ⚙runtime-evidence 契约同构）：
  source    —— 源游戏根下的 Game.rgss3a / Game.ini；
  artifact  —— 交付 APK；
  installed —— 设备上 `pm path <pkg>` 解析出的 base.apk（adb pull 到临时文件后本地计算）。

退出码：
  0  三层齐全且 artifact == installed（--source-only 下为 source + artifact 齐全）；
  1  artifact 与 installed 哈希漂移（设备上是旧包，须重装重验），或 --tsv-dir 统一 TSV 判定非 pass；
  2  任一层缺失或采集失败（无 adb / 无在线设备 / 未安装 / 文件不可读），
     或 --tsv-dir 缺少实拍帧/实测音频/与 --source-only 同用。

仅标准库。--source-only 供无设备环境先绑定 source/artifact 两层；
manifest JSON 供验收记录（openspec/.../acceptance/validation-*.md）引用。
--tsv-dir 需要 full 模式、显式实拍帧（--title-frame/--play-frame 或 --frames-dir）
与实测 --audio；CLI 不启用合成帧。
"""
import argparse
import hashlib
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

SOURCE_FILES = ("Game.rgss3a", "Game.ini")
DEFAULT_PKG = os.environ.get("PC2A_RGSS3_PKG", "com.p2a.rgss3.preset")

RGSS_ENGINES = ("rgss1", "rgss2", "rgss3")
RGSS_ARCHIVES = {
    "rgss1": "Game.rgssad",
    "rgss2": "Game.rgss2a",
    "rgss3": "Game.rgss3a",
}
RUNTIME_COLUMNS = (
    "engine", "source_sha", "artifact_sha", "installed_sha",
    "audio", "engine_gaps", "verdict", "notes",
)


class UnifiedEvidenceError(RuntimeError):
    pass


def _render_evidence_module():
    try:
        import render_evidence
        return render_evidence
    except ImportError:
        import importlib.util
        path = Path(__file__).resolve().parent.parent / (
            "skills/pc2android/scripts/render_evidence.py")
        spec = importlib.util.spec_from_file_location("rgss_render_evidence", path)
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        return module


def _dedupe(items):
    seen = set()
    result = []
    for item in items:
        if item not in seen:
            seen.add(item)
            result.append(item)
    return result


def _rgss_find_named(root, name):
    target = name.lower()
    for item in sorted(root.iterdir(), key=lambda entry: entry.name.lower()):
        if item.is_file() and item.name.lower() == target:
            return item
    return None


def _rgss_find_dir(root, name):
    target = name.lower()
    for item in sorted(root.iterdir(), key=lambda entry: entry.name.lower()):
        if item.is_dir() and item.name.lower() == target:
            return item
    return None


def _rgss_source_files(source_root, engine="rgss3"):
    if engine not in RGSS_ENGINES:
        raise UnifiedEvidenceError(f"unsupported rgss engine: {engine}")
    root = Path(source_root)
    if not root.is_dir():
        raise UnifiedEvidenceError(f"source layer missing: {root} is not a directory")
    ini = _rgss_find_named(root, "Game.ini")
    archive = _rgss_find_named(root, RGSS_ARCHIVES[engine])
    data_dir = _rgss_find_dir(root, "Data")
    data_files = []
    if data_dir is not None:
        for path in sorted(data_dir.rglob("*"),
                           key=lambda entry: entry.relative_to(root).as_posix().lower()):
            if path.is_file():
                data_files.append(path)
    archive_ok = archive is not None and archive.stat().st_size > 0
    loose_ok = ini is not None and bool(data_files)
    if not archive_ok and not loose_ok:
        raise UnifiedEvidenceError(
            f"source layer missing: no {RGSS_ARCHIVES[engine]} archive and no "
            f"Data/+Game.ini layout under {root}")
    files = []
    if ini is not None:
        files.append(ini)
    if archive is not None:
        files.append(archive)
    files.extend(data_files)
    return files


def rgss_source_sha(source_root, engine="rgss3"):
    root = Path(source_root)
    files = _rgss_source_files(root, engine)
    digest = hashlib.sha256()
    seen = set()
    for path in files:
        rel = path.relative_to(root).as_posix()
        if rel in seen:
            continue
        seen.add(rel)
        digest.update(b"file\0" + rel.encode("utf-8") + b"\0")
        with open(path, "rb") as handle:
            for block in iter(lambda: handle.read(1 << 20), b""):
                digest.update(block)
        digest.update(b"\0")
    return digest.hexdigest()


def _title_frame_bytes(re, asset_spec):
    raw = bytes((asset_spec or {}).get("bytes") or b"")
    if raw[:8] == re.PNG_MAGIC:
        return raw
    decoded = re.decode_image(raw)
    width, height, bpp, pixels = decoded["image"]
    rgb = bytearray(width * height * 3)
    for index in range(width * height):
        offset = index * bpp
        if bpp >= 3:
            rgb[index * 3:index * 3 + 3] = pixels[offset:offset + 3]
        else:
            value = pixels[offset]
            rgb[index * 3:index * 3 + 3] = bytes((value, value, value))
    return re._encode_png_rgb(width, height, bytes(rgb))


def _play_frame_bytes(re, title_size):
    width = max(8, min(48, int(title_size[0]) if title_size else 32))
    height = max(8, min(48, int(title_size[1]) if title_size else 24))
    rgb = bytearray()
    for y in range(height):
        for x in range(width):
            rgb.extend((
                (x * 37 + 20) % 256,
                (y * 53 + 60) % 256,
                ((x + y) * 29 + 90) % 256,
            ))
    return re._encode_png_rgb(width, height, bytes(rgb))


def _normalize_frame_entries(re, out, engine, assets, frames):
    asset_spec = (assets.get("assets") or {}).get("title-background") or {}
    entries = []
    if frames is None:
        title_path = out / f"{engine}-title.png"
        title_path.write_bytes(_title_frame_bytes(re, asset_spec))
        play_path = out / f"{engine}-play-after.png"
        play_path.write_bytes(_play_frame_bytes(re, asset_spec.get("size")))
        entries = [
            {"step": "title", "path": title_path, "asset": "title-background"},
            {"step": "play-scene", "path": play_path, "asset": "visible"},
        ]
        return entries
    if isinstance(frames, dict):
        items = list(frames.items())
    else:
        items = []
        for item in frames:
            if isinstance(item, dict):
                items.append((item.get("step") or "play-scene", item))
            elif isinstance(item, (tuple, list)) and len(item) >= 2:
                items.append((item[0], item[1]))
            else:
                raise UnifiedEvidenceError(
                    "frames entries must be (step, path) or dict with step/path")
    for step, spec in items:
        if isinstance(spec, dict):
            raw = spec.get("bytes")
            path = spec.get("path") or spec.get("frame")
            if raw is not None:
                target = out / (spec.get("name") or f"{engine}-{step}.png")
                target.write_bytes(bytes(raw))
                path = target
            asset = spec.get("asset")
        else:
            path = spec
            asset = None
        if isinstance(path, (bytes, bytearray)):
            target = out / f"{engine}-{step}.png"
            target.write_bytes(bytes(path))
            path = target
        if path is None:
            raise UnifiedEvidenceError(f"frame {step} has no path")
        source = Path(path)
        if not source.is_file():
            raise UnifiedEvidenceError(f"frame file missing: {source}")
        local = out / source.name
        if source.resolve() != local.resolve():
            local.write_bytes(source.read_bytes())
        default_asset = "title-background" if str(step) == "title" else "visible"
        entries.append({
            "step": str(step),
            "path": local,
            "asset": asset or default_asset,
        })
    return entries


def _build_frame_rows(re, out, engine, assets, frames):
    entries = _normalize_frame_entries(re, out, engine, assets, frames)
    rows = []
    for entry in entries:
        step = entry["step"]
        path = entry["path"]
        verdict, score, _detail = re.evaluate_frame(engine, step, path, assets)
        rows.append({
            "engine": engine,
            "step": step,
            "frame": path.name,
            "sha256": sha256_file(path),
            "asset": entry["asset"],
            "score": score,
            "verdict": verdict,
        })
    if not any(row["step"] == "title" for row in rows):
        raise UnifiedEvidenceError("frames must carry a title step")
    if not any(row["step"].startswith("play") or "visual" in row["step"]
               for row in rows):
        raise UnifiedEvidenceError("frames must carry a play/scene or visual step")
    return rows


def _default_observations(frame_rows, audio, synthetic):
    observations = {
        "frames": frame_rows,
        "video": [],
        "substitutions": [],
    }
    if audio in ("non-silent", "silent"):
        non_silent = audio == "non-silent"
        observations["audio"] = {
            "records": [{"non_silent": non_silent, "open_error": ""}],
            "errors": [] if non_silent else ["audio-plane:all-silent-or-open-error"],
        }
    else:
        observations["audio"] = None
    if synthetic:
        observations["translation"] = [{
            "step": "translate-title",
            "state": "passed",
            "counts": {"matched": 1, "missed": 0, "missing_glyphs": 0},
        }]
    else:
        observations["translation"] = []
    return observations


def _format_runtime_row(row):
    return "\t".join(str(row.get(column, "")) for column in RUNTIME_COLUMNS)


def _write_runtime_evidence(path, row):
    target = Path(path)
    lines = []
    replaced = False
    if target.is_file():
        try:
            existing = target.read_text(encoding="utf-8")
        except OSError as exc:
            raise UnifiedEvidenceError(f"cannot read {target}: {exc}") from exc
        for line in existing.splitlines():
            if not line.strip() or line.startswith("#"):
                continue
            cols = line.split("\t")
            if (len(cols) > 1 and cols[0].strip() == "engine"
                    and cols[1].strip() == "source_sha"):
                continue
            if cols and cols[0].strip() == row["engine"]:
                lines.append(_format_runtime_row(row))
                replaced = True
            else:
                lines.append(line)
    if not replaced:
        lines.append(_format_runtime_row(row))
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(
        "\t".join(RUNTIME_COLUMNS) + "\n" + "\n".join(lines) + "\n",
        encoding="utf-8")
    return target


def write_unified_tsv_evidence(source, artifact, out_dir, engine="rgss3", *,
                               installed_sha=None, frames=None, observations=None,
                               audio=None, engine_gaps=None, verdict=None,
                               notes=None, allow_synthetic_frames=False):
    re = _render_evidence_module()
    if engine not in RGSS_ENGINES:
        raise UnifiedEvidenceError(f"unsupported rgss engine: {engine}")
    source_root = Path(source)
    artifact_path = Path(artifact)
    if not artifact_path.is_file():
        raise UnifiedEvidenceError(f"artifact layer missing: {artifact_path}")
    if installed_sha is None or not str(installed_sha).strip():
        raise UnifiedEvidenceError(
            "installed_sha is required: pass the measured installed base.apk sha256")
    installed = str(installed_sha).lower().strip()
    if not re.SHA256_RE.match(installed):
        raise UnifiedEvidenceError(
            f"installed_sha must be a 64-hex SHA-256: {installed!r}")
    synthetic = bool(allow_synthetic_frames)
    if frames is None and not synthetic:
        raise UnifiedEvidenceError(
            "frames must be explicitly provided (real frame captures); "
            "allow_synthetic_frames=True is for no-device synthetic fixtures only")
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    assets = re.expected_assets(engine, source_root)
    resources = re.derive_expected_resources(engine, source_root)
    source_sha = rgss_source_sha(source_root, engine)
    artifact_sha = sha256_file(artifact_path)
    if synthetic:
        if audio is None:
            audio = "non-silent"
        if engine_gaps is None:
            engine_gaps = 0
    audio_value = str(audio).strip() if audio is not None else "unverified"
    if audio_value not in ("non-silent", "silent", "unverified"):
        raise UnifiedEvidenceError(f"invalid audio observation: {audio_value!r}")
    if engine_gaps is None:
        engine_gaps_value = "unverified"
    else:
        try:
            gaps_int = int(engine_gaps)
        except (TypeError, ValueError) as exc:
            raise UnifiedEvidenceError(f"invalid engine_gaps: {engine_gaps!r}") from exc
        if gaps_int < 0:
            raise UnifiedEvidenceError(f"invalid engine_gaps: {gaps_int}")
        engine_gaps_value = gaps_int
    frame_rows = _build_frame_rows(re, out, engine, assets, frames)
    frames_manifest = re.write_frames_manifest(
        out / f"delivery-frames-{engine}.tsv", frame_rows,
        engine=engine, artifact_sha=artifact_sha)
    observations_doc = _default_observations(frame_rows, audio_value, synthetic)
    if observations:
        if not isinstance(observations, dict):
            raise UnifiedEvidenceError("observations must be a mapping")
        for key, value in observations.items():
            if key in ("frames", "audio"):
                continue
            observations_doc[key] = value
    resource_rows, inventory_source = re.build_resource_manifest_rows(
        engine, resources, observations_doc)
    if inventory_source != "derived":
        raise UnifiedEvidenceError(
            f"expected inventory_source='derived' for {engine}, "
            f"got {inventory_source!r}")
    resources_manifest = re.write_resources_manifest(
        out / f"delivery-resources-{engine}.tsv", resource_rows,
        engine=engine, artifact_sha=artifact_sha,
        inventory_source=inventory_source)
    frame_errors = re.verify_frames_manifest(
        frames_manifest, engine, artifact_sha=artifact_sha)
    resource_errors = re.verify_resource_manifest(
        resources_manifest, engine, artifact_sha=artifact_sha,
        game_dir=source_root)
    blockers = list(frame_errors) + list(resource_errors)
    if installed != artifact_sha:
        blockers.append(f"sha-mismatch:{engine}:{artifact_sha}!={installed}")
    if engine_gaps_value != 0:
        blockers.append(f"nonzero-engine-gap:{engine}:{engine_gaps_value}")
    if audio_value != "non-silent":
        blockers.append(f"audio-not-verified:{engine}:{audio_value}")
    if verdict is None:
        verdict_value = "pass" if not blockers else "fail"
    elif verdict not in ("pass", "fail"):
        raise UnifiedEvidenceError(f"invalid verdict: {verdict!r}")
    elif verdict == "pass" and blockers:
        raise UnifiedEvidenceError(
            "refusing verdict=pass with failing checks: " + "; ".join(blockers))
    else:
        verdict_value = verdict
    if notes is None:
        inventory = resources.get("inventory") or {}
        counts = ",".join(
            f"{kind}={int((inventory.get(kind) or {}).get('count', 0))}"
            for kind in ("image", "audio", "video", "font"))
        notes = f"unified-tsv derived({counts})"
    notes_text = str(notes).replace("\t", " ").replace("\n", " ").strip()
    if synthetic and "synthetic_fixture" not in notes_text:
        notes_text = (f"{notes_text};synthetic_fixture"
                      if notes_text else "synthetic_fixture")
    runtime_path = _write_runtime_evidence(
        out / "runtime-evidence.tsv",
        {
            "engine": engine,
            "source_sha": source_sha,
            "artifact_sha": artifact_sha,
            "installed_sha": installed,
            "audio": audio_value,
            "engine_gaps": engine_gaps_value,
            "verdict": verdict_value,
            "notes": notes_text,
        })
    return {
        "engine": engine,
        "source_sha": source_sha,
        "artifact_sha": artifact_sha,
        "installed_sha": installed,
        "verdict": verdict_value,
        "blockers": blockers,
        "frames_manifest": str(frames_manifest),
        "resources_manifest": str(resources_manifest),
        "runtime_manifest": str(runtime_path),
    }


def _runtime_row(manifest_path, engine):
    manifest = Path(manifest_path)
    if not manifest.is_file():
        return None
    for line in manifest.read_text(encoding="utf-8").splitlines():
        if not line.strip() or line.startswith("#"):
            continue
        cols = line.split("\t")
        if (len(cols) > 1 and cols[0].strip() == "engine"
                and cols[1].strip() == "source_sha"):
            continue
        if cols and cols[0].strip() == engine:
            return cols
    return None


def verify_unified_tsv_evidence(tsv_dir, engine, artifact_sha=None,
                                game_dir=None):
    re = _render_evidence_module()
    if engine not in RGSS_ENGINES:
        return [f"unsupported-engine:{engine}"]
    base = Path(tsv_dir)
    manifest = base / "runtime-evidence.tsv"
    blockers = []
    row = _runtime_row(manifest, engine)
    if not manifest.is_file():
        blockers.append(f"missing-runtime-evidence:{engine}")
    elif row is None:
        blockers.append(f"engine-not-bound:{engine}")
    elif len(row) < len(RUNTIME_COLUMNS):
        blockers.append(f"malformed-runtime-evidence:{engine}")
    else:
        art_sha = row[2].strip().lower()
        inst_sha = row[3].strip().lower()
        if not re.SHA256_RE.match(art_sha):
            blockers.append(f"malformed-runtime-evidence:{engine}:artifact_sha")
        if art_sha != inst_sha:
            blockers.append(f"sha-mismatch:{engine}:{art_sha}!={inst_sha}")
        if artifact_sha is not None and art_sha != str(artifact_sha).lower():
            blockers.append(
                f"runtime-artifact-sha-mismatch:{engine}:"
                f"{art_sha}!={str(artifact_sha).lower()}")
        if row[4].strip() != "non-silent":
            blockers.append(f"audio-not-verified:{engine}:{row[4].strip()}")
        if row[5].strip() != "0":
            blockers.append(f"nonzero-engine-gap:{engine}:{row[5].strip()}")
        if row[6].strip() != "pass":
            blockers.append(f"verdict-not-pass:{engine}:{row[6].strip()}")
    blockers.extend(re.evaluate_frame_evidence_bound(
        manifest, engine, base, game_dir=game_dir))
    blockers.extend(re.evaluate_resource_evidence_bound(
        manifest, engine, base, game_dir=game_dir))
    return _dedupe(blockers)


def sha256_file(path):
    digest = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def fail(msg):
    print(f"FAIL {msg}", file=sys.stderr)
    sys.exit(2)


def adb_base(serial):
    adb = shutil.which("adb")
    if adb is None:
        fail("找不到 adb（installed 层需要 adb；无设备环境请用 --source-only）")
    cmd = [adb]
    if serial:
        cmd += ["-s", serial]
    return cmd


def online_serials(cmd):
    out = subprocess.run(cmd + ["devices"], capture_output=True, text=True)
    if out.returncode != 0:
        fail(f"adb devices 失败：{out.stderr.strip()}")
    serials = []
    for line in out.stdout.splitlines():
        parts = line.split("\t")
        if len(parts) == 2 and parts[1].strip() == "device":
            serials.append(parts[0].strip())
    return serials


def installed_sha256(cmd, pkg):
    pm = subprocess.run(cmd + ["shell", "pm", "path", pkg],
                        capture_output=True, text=True)
    if pm.returncode != 0:
        fail(f"pm path {pkg} 失败：{pm.stderr.strip()}")
    remotes = [line.strip()[len("package:"):]
               for line in pm.stdout.splitlines()
               if line.strip().startswith("package:")]
    if not remotes:
        fail(f"installed 层缺失：{pkg} 未安装（pm path 无 package: 行）")
    remote = remotes[0]
    with tempfile.TemporaryDirectory(prefix="rgss3-evidence-") as tmp:
        local = Path(tmp) / "base.apk"
        pull = subprocess.run(cmd + ["pull", remote, str(local)],
                              capture_output=True, text=True)
        if pull.returncode != 0 or not local.is_file():
            fail(f"adb pull {remote} 失败：{pull.stderr.strip()}")
        return remote, sha256_file(local), local.stat().st_size


def _collect_cli_frames(args):
    title = Path(args.title_frame) if args.title_frame else None
    play = Path(args.play_frame) if args.play_frame else None
    if args.frames_dir:
        directory = Path(args.frames_dir)
        if not directory.is_dir():
            fail(f"frames-dir 不是目录：{directory}")
        if title is None:
            for name in ("title.png", f"{args.engine}-title.png"):
                candidate = directory / name
                if candidate.is_file():
                    title = candidate
                    break
        if play is None:
            for name in ("play-after.png", f"{args.engine}-play-after.png",
                         "play.png"):
                candidate = directory / name
                if candidate.is_file():
                    play = candidate
                    break
    if title is None or play is None:
        fail("--tsv-dir 需要实拍帧：提供 --title-frame/--play-frame 或含 "
             "title.png 与 play-after.png 的 --frames-dir")
    for label, path in (("title", title), ("play", play)):
        if not path.is_file():
            fail(f"实拍帧缺失（{label}）：{path}")
    return [
        {"step": "title", "path": title, "asset": "title-background"},
        {"step": "play-scene", "path": play, "asset": "visible"},
    ]


def main(argv=None):
    parser = argparse.ArgumentParser(
        description="rgss3 runtime-evidence：source/artifact/installed 三层 SHA-256 绑定")
    parser.add_argument("--source", required=True,
                        help="源游戏根（含 Game.rgss3a/Game.ini 或 Data/+Game.ini）")
    parser.add_argument("--artifact", required=True, help="交付 APK 路径")
    parser.add_argument("--serial", default=None,
                        help="设备号（缺省取 adb 第一个在线设备；--source-only 下忽略）")
    parser.add_argument("--pkg", default=DEFAULT_PKG, help=f"包名（缺省 {DEFAULT_PKG}）")
    parser.add_argument("--json", required=True, help="manifest JSON 输出路径")
    parser.add_argument("--source-only", action="store_true",
                        help="无设备模式：只算 source/artifact 两层")
    parser.add_argument("--engine", choices=RGSS_ENGINES, default="rgss3",
                        help="RGSS 代数（缺省 rgss3）")
    parser.add_argument("--tsv-dir", default=None,
                        help="统一 TSV 证据输出目录（delivery-frames/-resources/runtime-evidence）")
    parser.add_argument("--title-frame", default=None,
                        help="实拍标题帧 PNG（--tsv-dir 需显式提供）")
    parser.add_argument("--play-frame", default=None,
                        help="实拍游玩帧 PNG（--tsv-dir 需显式提供）")
    parser.add_argument("--frames-dir", default=None,
                        help="实拍帧目录（含 title.png 与 play-after.png）")
    parser.add_argument("--audio", choices=("non-silent", "silent"), default=None,
                        help="实测音频平面结论（--tsv-dir 需显式提供）")
    parser.add_argument("--engine-gaps", type=int, default=None,
                        help="实测引擎缺口数（缺省按未验证处理）")
    parser.add_argument("--observations", default=None,
                        help="实测观测 JSON 文件（translation/video/substitutions 等）")
    args = parser.parse_args(argv)

    if args.tsv_dir and args.source_only:
        fail("--tsv-dir 不能与 --source-only 同用：无设备未安装 APK 不得产出统一 TSV 门禁证据")

    source_root = Path(args.source)
    if not source_root.is_dir():
        fail(f"source 层缺失：源游戏根不是目录（{source_root}）")
    try:
        source_paths = _rgss_source_files(source_root, args.engine)
    except UnifiedEvidenceError as exc:
        fail(f"source 层缺失：{exc}")
    sources = {}
    for path in source_paths:
        rel = path.relative_to(source_root).as_posix()
        sources[rel] = {"path": str(path.resolve()),
                        "sha256": sha256_file(path),
                        "size": path.stat().st_size}

    artifact = Path(args.artifact)
    if not artifact.is_file():
        fail(f"artifact 层缺失：交付 APK 不存在（{artifact}）")
    artifact_sha = sha256_file(artifact)
    artifact_info = {"path": str(artifact.resolve()),
                     "sha256": artifact_sha,
                     "size": artifact.stat().st_size}

    cli_frames = None
    cli_observations = None
    if args.tsv_dir:
        cli_frames = _collect_cli_frames(args)
        if args.audio is None:
            fail("--tsv-dir 需要实测 --audio（non-silent/silent）")
        if args.observations:
            try:
                cli_observations = json.loads(
                    Path(args.observations).read_text(encoding="utf-8"))
            except (OSError, ValueError) as exc:
                fail(f"observations 读取失败：{exc}")
            if not isinstance(cli_observations, dict):
                fail("observations 必须是 JSON 对象")

    installed_info = None
    matched = None
    if not args.source_only:
        cmd = adb_base(args.serial)
        serials = online_serials(cmd)
        if not serials:
            fail("installed 层缺失：adb devices 无在线设备")
        if args.serial and args.serial not in serials:
            fail(f"installed 层缺失：设备 {args.serial} 不在线（在线：{serials}）")
        serial = args.serial or serials[0]
        remote, installed_sha, installed_size = installed_sha256(cmd, args.pkg)
        installed_info = {"serial": serial,
                          "package": args.pkg,
                          "path": remote,
                          "sha256": installed_sha,
                          "size": installed_size}
        matched = artifact_sha == installed_sha

    manifest = {
        "generated_at": time.strftime("%Y-%m-%dT%H:%M:%S%z"),
        "mode": "source-only" if args.source_only else "full",
        "source": {"root": str(source_root.resolve()), "files": sources},
        "artifact": artifact_info,
        "installed": installed_info,
        "matched": matched,
    }

    out = Path(args.json)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n",
                   encoding="utf-8")

    tsv_written = None
    if args.tsv_dir:
        try:
            tsv_written = write_unified_tsv_evidence(
                source=source_root, artifact=artifact, out_dir=args.tsv_dir,
                engine=args.engine,
                installed_sha=installed_info["sha256"],
                frames=cli_frames, observations=cli_observations,
                audio=args.audio, engine_gaps=args.engine_gaps)
        except (RuntimeError, OSError) as exc:
            fail(f"统一 TSV 证据生成失败：{exc}")
        print(f"tsv_frames\t{tsv_written['frames_manifest']}")
        print(f"tsv_resources\t{tsv_written['resources_manifest']}")
        print(f"tsv_runtime\t{tsv_written['runtime_manifest']}")
        print(f"tsv_verdict\t{tsv_written['verdict']}")

    for name, info in sources.items():
        print(f"source\t{name}\t{info['sha256']}")
    print(f"artifact\t{artifact_info['path']}\t{artifact_sha}")
    if installed_info is not None:
        print(f"installed\t{installed_info['serial']}:{installed_info['path']}"
              f"\t{installed_info['sha256']}")
    print(f"matched\t{str(matched).lower()}")
    print(f"manifest\t{out}")

    exit_code = 0
    if matched is False:
        print(f"FAIL installed artifact differs from built artifact: "
              f"artifact={artifact_sha} installed={installed_info['sha256']}",
              file=sys.stderr)
        exit_code = 1
    if tsv_written is not None and tsv_written["verdict"] != "pass":
        blockers = "; ".join(tsv_written.get("blockers") or ()) or "verdict=fail"
        print(f"FAIL unified TSV evidence not pass: {blockers}", file=sys.stderr)
        if exit_code == 0:
            exit_code = 1
    return exit_code


if __name__ == "__main__":
    sys.exit(main())
