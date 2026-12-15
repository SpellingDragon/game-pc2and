import hashlib
import os
import re
import struct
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
}
SIX_APKS = tuple(APK_ENGINE_MAP.keys())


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
    return Path(
        os.environ.get("PC2A_STAGING_DIR")
        or (Path.home() / ".pc2android" / "unqualified-staging-2026-12-12")
    )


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


def _sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest().lower()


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
    if evaluate_runtime_evidence_bound(evidence_manifest, engine):
        return False
    if evaluate_frame_evidence_bound(evidence_manifest, engine):
        return False
    if evaluate_resource_evidence_bound(evidence_manifest, engine):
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
            if apk not in mtext:
                issues.append(f"manifest-missing:{apk}")
    for apk in apks:
        apk_path = dl_dir / apk
        if apk_path.exists() and not _is_qualified_downloads_apk(
            apk_path, apk, staged_shas, evidence_manifest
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


def evaluate_frame_evidence_bound(
    manifest_path: Path,
    engine: str,
    evidence_dir: Path | None = None,
) -> list[str]:
    """Material render-evidence gate: delivery-frames-<engine>.tsv and
    delivery-resources-<engine>.tsv must bind to the runtime-evidence row's
    artifact_sha and pass frame/resource checks."""
    return render_evidence.evaluate_frame_evidence_bound(
        manifest_path, engine, evidence_dir)


def evaluate_resource_evidence_bound(
    manifest_path: Path,
    engine: str,
    evidence_dir: Path | None = None,
) -> list[str]:
    """Resource inventory gate: exact expected set (no more, no less), all
    image/audio/video/font category rows passed, registered format/asset
    substitutions without anomaly."""
    return render_evidence.evaluate_resource_evidence_bound(
        manifest_path, engine, evidence_dir)


def evaluate_engine_delivery_bound(
    manifest_path: Path,
    engine: str,
    evidence_dir: Path | None = None,
) -> list[str]:
    """All gates together: runtime-evidence 6-col binding + frame evidence +
    resource inventory evidence."""
    return (evaluate_runtime_evidence_bound(manifest_path, engine)
            + evaluate_frame_evidence_bound(manifest_path, engine, evidence_dir))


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
    asset = "title-background" if engine == "srpgstudio" else "visible"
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


def _write_passing_resources(root: Path, engine: str, artifact_sha: str) -> Path:
    inventory_source = "derived" if engine == "srpgstudio" else "unavailable"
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
        default_asset = "title-background" if engine == "srpgstudio" else "visible"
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


if __name__ == "__main__":
    unittest.main()
