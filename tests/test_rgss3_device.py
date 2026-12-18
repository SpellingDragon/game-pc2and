"""02-android-app 锚测试（预置模式/触摸键位/存档路径/字体占位）。

静态锚读 fork 源码；设备锚以 PC2A_DEVICE_TEST 三态门控（未设→具名 skip；
设而无 adb/设备/预置包→Fatal fail，不假绿）。预置包（PC2A_RGSS3_PKG 指定）
由 03 域装配产出，设备锚在装配后执行。
"""
import hashlib
import os
import re
import shutil
import struct
import subprocess
import sys
import tempfile
import time
import unittest
import zlib
from pathlib import Path

ANDROID_FORK = Path(os.environ.get(
    "RGSS3_FORK_ROOT", Path.home() / "Documents/codes/mkxp-z-android-reworked"))
PRESET_PKG = os.environ.get("PC2A_RGSS3_PKG", "com.p2a.rgss3.preset")

ROOT = Path(__file__).resolve().parents[1]
for _entry in (ROOT / "skills" / "pc2android" / "scripts", ROOT / "tools"):
    if str(_entry) not in sys.path:
        sys.path.insert(0, str(_entry))

import pc2android  # noqa: E402
import render_evidence  # noqa: E402
import rgss3_archive  # noqa: E402
import rgss3_runtime_evidence  # noqa: E402


def read_text(path):
    return path.read_text(encoding="utf-8", errors="replace")


def _rgss_png(width=32, height=24):
    rows = []
    for y in range(height):
        row = bytearray()
        for x in range(width):
            row.extend((
                (x * 255) // max(1, width - 1),
                (y * 255) // max(1, height - 1),
                40 + (((x // 2) + (y // 2)) % 2) * 180,
            ))
        rows.append(row)

    def chunk(tag, payload):
        body = tag + payload
        return (struct.pack(">I", len(payload)) + body
                + struct.pack(">I", zlib.crc32(body) & 0xFFFFFFFF))

    raw = b"".join(b"\x00" + bytes(row) for row in rows)
    return (b"\x89PNG\r\n\x1a\n"
            + chunk(b"IHDR", struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0))
            + chunk(b"IDAT", zlib.compress(raw, 1))
            + chunk(b"IEND", b""))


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


def _rgss_symbol(name):
    payload = name.encode("utf-8")
    return b":" + _rgss_fixnum(len(payload)) + payload


def _rgss_string(text, ivar=False):
    payload = text.encode("utf-8")
    body = b'"' + _rgss_fixnum(len(payload)) + payload
    if not ivar:
        return body
    return b"I" + body + _rgss_fixnum(1) + _rgss_symbol("E") + b"T"


def _rgss_object(cls, ivars):
    body = b"".join(_rgss_symbol(name) + value for name, value in ivars)
    return b"o" + _rgss_symbol(cls) + _rgss_fixnum(len(ivars)) + body


def _rgss_marshal(node):
    return b"\x04\x08" + node


def _rgss_tree_digest(root):
    digest = hashlib.sha256()
    root = Path(root)
    for path in sorted(
            (item for item in root.rglob("*") if item.is_file()),
            key=lambda item: item.relative_to(root).as_posix()):
        rel = path.relative_to(root).as_posix()
        digest.update(rel.encode("utf-8") + b"\0" + path.read_bytes() + b"\0")
    return digest.hexdigest()


class TestRgss3Device(unittest.TestCase):
    def _require(self, path, label):
        if not path.exists():
            self.skipTest(f"具名 skip：{label} 不在本机（{path}；可用 RGSS3_FORK_ROOT 指向）")
        return path

    def _adb(self, need_pkg=None):
        if not os.environ.get("PC2A_DEVICE_TEST"):
            self.skipTest("PC2A_DEVICE_TEST 未设置：设备锚具名跳过")
        adb = shutil.which("adb")
        if adb is None:
            self.fail("PC2A_DEVICE_TEST=1 但找不到 adb：有门缺设备是 Fatal，不是 Skip")
        out = subprocess.run([adb, "devices"], capture_output=True, text=True).stdout
        if "\tdevice" not in out:
            self.fail("PC2A_DEVICE_TEST=1 但 adb devices 无在线设备：有门缺设备是 Fatal")
        if need_pkg is not None:
            pm = subprocess.run([adb, "shell", "pm", "path", need_pkg],
                                capture_output=True, text=True).stdout
            if "package:" not in pm:
                self.fail(f"设备锚前置缺失：{need_pkg} 未安装（03 域装配产物）")
        return adb

    # ---------------------------------------------------------------- 02.1

    def test_preset_title_reached(self):
        """正锚：预置包启动后跳过库界面，前台为 MainActivity（直入标题）。"""
        adb = self._adb(need_pkg=PRESET_PKG)
        subprocess.run([adb, "shell", "am", "force-stop", PRESET_PKG],
                       capture_output=True)
        subprocess.run([adb, "shell", "monkey", "-p", PRESET_PKG,
                        "-c", "android.intent.category.LAUNCHER", "1"],
                       capture_output=True)
        time.sleep(10)
        focus = subprocess.run([adb, "shell", "dumpsys", "window"],
                               capture_output=True, text=True).stdout
        current = ""
        for line in focus.splitlines():
            if "mCurrentFocus=" in line:
                current = line
                break
        self.assertIn("MainActivity", current,
                      f"预置启动后应直入 MainActivity；实际 mCurrentFocus={current!r}")
        self.assertNotIn("LauncherActivity", current,
                         "预置模式不得停留在库界面")

    def test_file_list_visible(self):
        """负锚：缺省资产时库入口保留——fork 源码不得内置预置资产。"""
        root = self._require(ANDROID_FORK, "Android fork 仓")
        self.assertFalse((root / "app/src/main/assets/game.preset.json").exists(),
                         "负例失守：fork 源码内置了预置资产（应由 03 域装配期注入）")
        text = read_text(root / "app/src/main/java/com/hatkid/mkxpz/launcher/LauncherActivity.java")
        self.assertIn("PresetInstaller.config(this)", text)
        self.assertIn("buildUi();", text, "无预置分支必须仍建库 UI")
        installer = read_text(root / "app/src/main/java/com/hatkid/mkxpz/launcher/PresetInstaller.java")
        self.assertIn("return null;", installer, "缺省预置配置须返回 null（走库路径）")

    # ---------------------------------------------------------------- 02.2

    @staticmethod
    def ok_button_unmapped(layout_text):
        """True = 确认键映射到字母 C——RGSS2+ 无此绑定（音频陷阱式的静默失配）。"""
        return re.search(r'b\(KeyEvent\.KEYCODE_C,\s*"C"', layout_text) is not None

    def test_touch_mapping_ok(self):
        """正锚：默认布局确认=Space、A=Shift（RGSS2+ 通用绑定）。"""
        root = self._require(ANDROID_FORK, "Android fork 仓")
        text = read_text(root / "app/src/main/java/com/hatkid/mkxpz/touch/TouchLayout.java")
        block = text[text.index("genericDefault()"):]
        self.assertIn('KEYCODE_SPACE, "C"', block)
        self.assertIn('KEYCODE_SHIFT_LEFT, "A"', block)
        self.assertFalse(self.ok_button_unmapped(block), "正锚失守：确认键仍是字母 C")

    def test_unmapped_ok_button(self):
        """负锚：旧布局（确认键=字母 C）必须被判失配。"""
        legacy = 'l.controls.add(b(KeyEvent.KEYCODE_C, "C", 0.93f, 0.62f));'
        self.assertTrue(self.ok_button_unmapped(legacy),
                        "负例失守：C 字母键失配未被检出")
        fixed = 'l.controls.add(b(KeyEvent.KEYCODE_SPACE, "C", 0.93f, 0.62f));'
        self.assertFalse(self.ok_button_unmapped(fixed))

    # ---------------------------------------------------------------- 02.3

    def test_save_file_under_user_dir(self):
        """正锚（设备）：预置游戏目录在 Android/data/<pkg>/files（存档随之对外可见）。"""
        adb = self._adb(need_pkg=PRESET_PKG)
        remote = f"/sdcard/Android/data/{PRESET_PKG}/files/game/Game.ini"
        out = subprocess.run([adb, "shell", "ls", remote],
                             capture_output=True, text=True)
        self.assertEqual(0, out.returncode,
                         "预置展开目标应在 Android/data/<pkg>/files/game（externalDir）")
        installer = read_text(self._require(
            ANDROID_FORK, "Android fork 仓") /
            "app/src/main/java/com/hatkid/mkxpz/launcher/PresetInstaller.java")
        self.assertIn("getExternalFilesDir", installer)

    def test_save_in_apk_assets(self):
        """负锚：存档/游戏目录契约不得落 APK assets（只读、随包）。"""
        root = self._require(ANDROID_FORK, "Android fork 仓")
        installer = read_text(root / "app/src/main/java/com/hatkid/mkxpz/launcher/PresetInstaller.java")
        self.assertNotIn("new File(ctx.getAssets()", installer,
                         "负例失守：目标目录不得指向 AssetManager")
        self.assertIn("getFilesDir", installer)

    # ---------------------------------------------------------------- 02.4

    def test_font_fallback_ok(self):
        """正锚：fontSub（from>to）机制在 config 与字体渲染两侧接通。"""
        root = self._require(ANDROID_FORK, "Android fork 仓")
        config = read_text(root / "app/jni/mkxp-z/src/config.cpp")
        self.assertIn('"fontSub"', config)
        font = read_text(root / "app/jni/mkxp-z/src/display/font.cpp")
        self.assertIn("fontSubs", font)
        self.assertIn("find_first_of('>')", font)

    def test_missing_font_enoent(self):
        """负锚：字体文件打不开必须显式可观测（不能静默回退）。"""
        root = self._require(ANDROID_FORK, "Android fork 仓")
        font = read_text(root / "app/jni/mkxp-z/src/display/font.cpp")
        m = re.search(r"if \(!font\)(.*?)return;", font, re.S)
        self.assertIsNotNone(m, "负例失守：TTF 打开失败分支消失")
        self.assertIn("Debug()", m.group(1),
                      "负例失守：字体打开失败无日志（ENOENT 不可观测）")

    # ---------------------------------------------------------------- 02.5

    WIN32API_PATCH = "app/src/main/assets/patches/win32api.rb"
    CP932_INI = (b"[Game]\r\nLibrary=System\\RGSS301.dll\r\nTitle="
                 + "サンプル－テストゲーム－v1.2".encode("cp932")
                 + b"\r\n[AudioVol]\r\nBGM=85\r\nBGS=100\r\n")
    INI_INT = "Win32API.new('kernel32', 'GetPrivateProfileInt', %w(p p i p), 'i')"

    def _ruby_ini(self, code):
        """在临时目录放 CP932_INI，用宿主 ruby 加载 fork 的 win32api.rb 执行 code。

        返回 (stdout, 写回后的 Game.ini 字节)。"""
        root = self._require(ANDROID_FORK, "Android fork 仓")
        patch = root / self.WIN32API_PATCH
        if not patch.exists():
            self.skipTest(f"具名 skip：fork 无 {self.WIN32API_PATCH}")
        ruby = shutil.which("ruby")
        if ruby is None:
            self.skipTest("具名 skip：本机无 ruby，Win32API 兼容层宿主锚无法执行")
        with tempfile.TemporaryDirectory() as tmp:
            ini = Path(tmp, "Game.ini")
            ini.write_bytes(self.CP932_INI)
            out = subprocess.run([ruby, "-r", str(patch), "-e", code],
                                 cwd=tmp, capture_output=True, text=True)
            self.assertEqual(0, out.returncode, f"ruby 退出码非 0：{out.stderr}")
            return out.stdout, ini.read_bytes()

    def test_win32api_ini_read_cp932(self):
        """正锚：含 cp932 字节（非法 UTF-8）的 Game.ini 必须能读回已存音量。

        音量脚本（HZM_VXA::AudioVol）在启动时经 GetPrivateProfileInt 读
        [AudioVol]，被 UTF-8 正则抛错吞掉即回落默认 100——写成功、重启丢失。"""
        stdout, _ = self._ruby_ini(
            f"k = {self.INI_INT}; print k.call('AudioVol', 'BGM', 100, './Game.ini')")
        self.assertEqual("85", stdout, "正锚失守：cp932 INI 读回默认值（音量持久化丢失）")

    def test_win32api_ini_read_string(self):
        """正锚：GetPrivateProfileString 写入调用方缓冲并返回长度。"""
        stdout, _ = self._ruby_ini(
            "s = Win32API.new('kernel32', 'GetPrivateProfileString', %w(p p p p i p), 'i')\n"
            "buf = \"\\0\" * 16\n"
            "n = s.call('AudioVol', 'BGM', '100', buf, 16, './Game.ini')\n"
            "print n, ':', buf.byteslice(0, n)")
        self.assertEqual("2:85", stdout)

    def test_win32api_ini_roundtrip_keeps_cp932(self):
        """正锚：写回新音量后立即可读，且文件其余字节（cp932 标题行）原样。"""
        stdout, after = self._ruby_ini(
            "w = Win32API.new('kernel32', 'WritePrivateProfileString', %w(p p p p), 'i')\n"
            f"r = {self.INI_INT}\n"
            "abort 'write failed' unless w.call('AudioVol', 'BGM', 70, './Game.ini') == 1\n"
            "print r.call('AudioVol', 'BGM', 100, './Game.ini')")
        self.assertEqual("70", stdout, "写后读回不是新值")
        self.assertEqual(self.CP932_INI.replace(b"BGM=85", b"BGM=70"), after,
                         "写 INI 改动了无关字节（cp932 标题行须原样）")

    def test_win32api_ini_default_when_missing(self):
        """负锚：键/文件不存在时返回调用方默认值（GetPrivateProfileInt 语义）。"""
        stdout, _ = self._ruby_ini(
            f"k = {self.INI_INT}; "
            "print k.call('Nope', 'X', 77, './Game.ini'), ',', "
            "k.call('AudioVol', 'BGM', 88, './Missing.ini')")
        self.assertEqual("77,88", stdout)

    # ---------------------------------------------------------------- 04.3

    def _rgss_unified_fixture(self, root, engine):
        root = Path(root)
        root.mkdir(parents=True, exist_ok=True)
        if engine == "rgss1":
            system = _rgss_marshal(_rgss_object("RPG::System", [
                ("@title_name", _rgss_string("HeroTitle")),
            ]))
            (root / "Game.rgssad").write_bytes(rgss3_archive.build_v1([
                ("Data/System.rxdata", system),
                ("Graphics/Titles/HeroTitle.png", _rgss_png(24, 16)),
                ("Graphics/Titles/Other.png", _rgss_png(9, 9)),
                ("Audio/BGM/theme.ogg", b"OggS" + b"\x00" * 24),
            ]))
        elif engine == "rgss2":
            system = _rgss_marshal(_rgss_object("RPG::System", [
                ("@game_title", _rgss_string("VxGame")),
            ]))
            (root / "Game.rgss2a").write_bytes(rgss3_archive.build_v1([
                ("Data/System.rvdata", system),
                ("Graphics/System/Title.png", _rgss_png(20, 12)),
                ("Audio/BGM/theme.ogg", b"OggS" + b"\x00" * 24),
            ]))
        elif engine == "rgss3":
            (root / "Data").mkdir(parents=True, exist_ok=True)
            (root / "Fonts").mkdir(parents=True, exist_ok=True)
            system = _rgss_marshal(_rgss_object("RPG::System", [
                ("@title1_name", _rgss_string("TitleOne", True)),
                ("@title2_name", _rgss_string("TitleTwo", True)),
            ]))
            (root / "Data" / "System.rvdata2").write_bytes(system)
            (root / "Fonts" / "GameFont.ttf").write_bytes(
                b"\x00\x01\x00\x00" + b"\x00" * 24)
            (root / "Game.rgss3a").write_bytes(rgss3_archive.build([
                ("Graphics/Titles1/TitleOne.png", _rgss_png(32, 20)),
                ("Graphics/Titles2/TitleTwo.png", _rgss_png(12, 12)),
                ("Audio/BGM/theme.ogg", b"OggS" + b"\x00" * 24),
            ]))
        else:
            raise AssertionError(f"unknown engine: {engine}")
        (root / "Game.ini").write_bytes(
            b"[Game]\r\nLibrary=System\\RGSS301.dll\r\n"
            b"Scripts=Data\\Scripts.rvdata2\r\n")
        return root

    def test_rgss_unified_tsv_render_evidence_gate(self):
        """正锚：RGSS1/2/3 合成样例走通期望推导 → 统一 TSV → 生产门禁与幂等重绑定。"""
        cases = [
            ("rgss1", {"image": 2, "audio": 1, "video": 0, "font": 0},
             "Game.rgssad:Graphics/Titles/HeroTitle.png"),
            ("rgss2", {"image": 1, "audio": 1, "video": 0, "font": 0},
             "Game.rgss2a:Graphics/System/Title.png"),
            ("rgss3", {"image": 2, "audio": 1, "video": 0, "font": 1},
             "Game.rgss3a:Graphics/Titles1/TitleOne.png"),
        ]
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            ev_dir = base / "evidence"
            ev_dir.mkdir()
            artifacts = {}
            game_dirs = {}
            old_shas = {}
            for engine, expected_counts, expected_title in cases:
                game = self._rgss_unified_fixture(base / f"game-{engine}", engine)
                game_dirs[engine] = game
                before = _rgss_tree_digest(game)
                assets = render_evidence.expected_assets(engine, game)
                derived = render_evidence.derive_expected_resources(engine, game)
                derived_again = render_evidence.derive_expected_resources(engine, game)
                self.assertEqual(_rgss_tree_digest(game), before,
                                 f"{engine}: game_dir modified by derivation")
                self.assertEqual(derived, derived_again,
                                 f"{engine}: non-deterministic derivation")
                self.assertEqual(assets["status"], "available")
                self.assertEqual(derived["status"], "available")
                self.assertEqual(derived["inventory_source"], "derived")
                title_spec = assets["assets"]["title-background"]
                self.assertEqual(title_spec["step"], "title")
                self.assertEqual(title_spec["resource"], expected_title)
                self.assertEqual(title_spec["kind"], "png")
                self.assertEqual(
                    derived["key_resources"].get("title-background"),
                    expected_title)
                actual_counts = {
                    kind: derived["inventory"][kind]["count"]
                    for kind in ("image", "audio", "video", "font")
                }
                self.assertEqual(actual_counts, expected_counts, engine)

                artifact = base / f"{engine}.apk"
                artifact.write_bytes(f"rgss-artifact-{engine}-v1".encode("utf-8"))
                artifacts[engine] = artifact
                artifact_sha = hashlib.sha256(artifact.read_bytes()).hexdigest()
                old_shas[engine] = artifact_sha
                written = rgss3_runtime_evidence.write_unified_tsv_evidence(
                    source=game, artifact=artifact, out_dir=ev_dir, engine=engine,
                    installed_sha=artifact_sha, allow_synthetic_frames=True)
                self.assertEqual(written["artifact_sha"], artifact_sha)
                self.assertEqual(written["installed_sha"], artifact_sha)
                frames_tsv = ev_dir / f"delivery-frames-{engine}.tsv"
                resources_tsv = ev_dir / f"delivery-resources-{engine}.tsv"
                runtime_tsv = ev_dir / "runtime-evidence.tsv"
                frames_text = frames_tsv.read_text(encoding="utf-8")
                self.assertIn(f"# engine={engine}", frames_text)
                self.assertIn(f"# artifact_sha={artifact_sha}", frames_text)
                resources_text = resources_tsv.read_text(encoding="utf-8")
                self.assertIn(f"# engine={engine}", resources_text)
                self.assertIn(f"# artifact_sha={artifact_sha}", resources_text)
                self.assertIn("# inventory_source=derived", resources_text)
                self.assertEqual(
                    render_evidence.verify_frames_manifest(
                        frames_tsv, engine, artifact_sha=artifact_sha), [])
                self.assertEqual(
                    render_evidence.verify_resource_manifest(
                        resources_tsv, engine, artifact_sha=artifact_sha,
                        game_dir=game), [])
                self.assertEqual(
                    pc2android.evaluate_render_evidence_bound(
                        runtime_tsv, engine, ev_dir), [])
                self.assertEqual(
                    pc2android.evaluate_resource_evidence_bound(
                        runtime_tsv, engine, ev_dir, game_dir=game), [])
                self.assertEqual(
                    rgss3_runtime_evidence.verify_unified_tsv_evidence(
                        ev_dir, engine, artifact_sha=artifact_sha, game_dir=game),
                    [])
                self.assertEqual(_rgss_tree_digest(game), before,
                                 f"{engine}: game_dir modified by writer")

            snapshot = {
                path.name: path.read_bytes()
                for path in sorted(ev_dir.iterdir()) if path.is_file()
            }
            for engine, _counts, _title in cases:
                rgss3_runtime_evidence.write_unified_tsv_evidence(
                    source=game_dirs[engine], artifact=artifacts[engine],
                    out_dir=ev_dir, engine=engine,
                    installed_sha=old_shas[engine], allow_synthetic_frames=True)
            self.assertEqual(
                snapshot,
                {path.name: path.read_bytes()
                 for path in sorted(ev_dir.iterdir()) if path.is_file()},
                "same inputs must be byte-identical (idempotent rewrite)")

            runtime_lines = [
                line for line in (ev_dir / "runtime-evidence.tsv").read_text(
                    encoding="utf-8").splitlines()
                if line.strip() and not line.startswith("engine\t")
            ]
            self.assertEqual(len(runtime_lines), len(cases))
            for line in runtime_lines:
                cols = line.split("\t")
                self.assertEqual(len(cols), 8)
                self.assertEqual(cols[2], cols[3])
                self.assertEqual(cols[4], "non-silent")
                self.assertEqual(cols[5], "0")
                self.assertEqual(cols[6], "pass")
                self.assertIn("synthetic_fixture", cols[7])

            for engine, _counts, _title in cases:
                game = game_dirs[engine]
                artifact = artifacts[engine]
                artifact.write_bytes(f"rgss-artifact-{engine}-v2".encode("utf-8"))
                new_sha = hashlib.sha256(artifact.read_bytes()).hexdigest()
                self.assertNotEqual(new_sha, old_shas[engine])
                rgss3_runtime_evidence.write_unified_tsv_evidence(
                    source=game, artifact=artifact, out_dir=ev_dir, engine=engine,
                    installed_sha=new_sha, allow_synthetic_frames=True)
                frames_tsv = ev_dir / f"delivery-frames-{engine}.tsv"
                resources_tsv = ev_dir / f"delivery-resources-{engine}.tsv"
                runtime_tsv = ev_dir / "runtime-evidence.tsv"
                self.assertIn(f"# artifact_sha={new_sha}",
                              frames_tsv.read_text(encoding="utf-8"))
                self.assertIn(f"# artifact_sha={new_sha}",
                              resources_tsv.read_text(encoding="utf-8"))
                self.assertEqual(
                    render_evidence.verify_frames_manifest(
                        frames_tsv, engine, artifact_sha=new_sha), [])
                self.assertEqual(
                    render_evidence.verify_resource_manifest(
                        resources_tsv, engine, artifact_sha=new_sha,
                        game_dir=game), [])
                self.assertEqual(
                    pc2android.evaluate_render_evidence_bound(
                        runtime_tsv, engine, ev_dir), [])
                self.assertEqual(
                    pc2android.evaluate_resource_evidence_bound(
                        runtime_tsv, engine, ev_dir, game_dir=game), [])
                self.assertEqual(
                    rgss3_runtime_evidence.verify_unified_tsv_evidence(
                        ev_dir, engine, artifact_sha=new_sha, game_dir=game), [])
                old_errors = render_evidence.verify_frames_manifest(
                    frames_tsv, engine, artifact_sha=old_shas[engine])
                self.assertTrue(
                    any("frame-evidence-sha-mismatch" in err for err in old_errors),
                    f"{engine}: old sha accepted: {old_errors}")
                old_res_errors = render_evidence.verify_resource_manifest(
                    resources_tsv, engine, artifact_sha=old_shas[engine],
                    game_dir=game)
                self.assertTrue(
                    any("resource-sha-mismatch" in err for err in old_res_errors),
                    f"{engine}: old resource sha accepted: {old_res_errors}")
                self.assertTrue(
                    rgss3_runtime_evidence.verify_unified_tsv_evidence(
                        ev_dir, engine, artifact_sha=old_shas[engine],
                        game_dir=game))

    def test_rgss_gate_rejects_unbound_sha_tsv(self):
        """负锚：未绑定/缺失/篡改 SHA 与 unavailable 资源清单及缺归档源目录被阻断；
        无帧/缺 installed_sha/失败帧与 CLI --source-only --tsv-dir 均不得假绿。"""
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            game = self._rgss_unified_fixture(base / "game", "rgss3")
            artifact = base / "rgss3.apk"
            artifact.write_bytes(b"rgss3-artifact-v1")
            sha = hashlib.sha256(artifact.read_bytes()).hexdigest()
            tool = ROOT / "tools" / "rgss3_runtime_evidence.py"
            title_spec = render_evidence.expected_assets("rgss3", game)[
                "assets"]["title-background"]
            play_png = _rgss_png(17, 12)

            with self.assertRaises(
                    rgss3_runtime_evidence.UnifiedEvidenceError,
                    msg="B1: frames=None 不得静默合成全绿帧"):
                rgss3_runtime_evidence.write_unified_tsv_evidence(
                    source=game, artifact=artifact, out_dir=base / "no-frames",
                    engine="rgss3", installed_sha=sha)

            with self.assertRaises(
                    rgss3_runtime_evidence.UnifiedEvidenceError,
                    msg="B1: 缺 installed_sha 不得拿 artifact_sha 冒充"):
                rgss3_runtime_evidence.write_unified_tsv_evidence(
                    source=game, artifact=artifact, out_dir=base / "no-sha",
                    engine="rgss3",
                    frames=[("title", title_spec["bytes"]),
                            ("play-scene", play_png)],
                    audio="non-silent", engine_gaps=0)

            black_png = render_evidence._encode_png_rgb(
                16, 16, bytes(16 * 16 * 3))
            black_dir = base / "black-frame"
            rgss3_runtime_evidence.write_unified_tsv_evidence(
                source=game, artifact=artifact, out_dir=black_dir, engine="rgss3",
                installed_sha=sha,
                frames=[("title", black_png), ("play-scene", play_png)],
                audio="non-silent", engine_gaps=0)
            black_rows = [
                line.split("\t") for line in (
                    black_dir / "runtime-evidence.tsv").read_text(
                        encoding="utf-8").splitlines()
                if line.strip() and not line.startswith("engine\t")
            ]
            self.assertEqual(len(black_rows), 1)
            self.assertEqual(black_rows[0][6], "fail",
                             "B1: 全黑失败帧不得写出 verdict=pass")
            self.assertTrue(pc2android.evaluate_render_evidence_bound(
                black_dir / "runtime-evidence.tsv", "rgss3", black_dir),
                "B1: 失败帧证据不得穿透生产渲染门禁")
            with self.assertRaises(
                    rgss3_runtime_evidence.UnifiedEvidenceError,
                    msg="B1: 帧失败时强传 verdict=pass 须拒绝"):
                rgss3_runtime_evidence.write_unified_tsv_evidence(
                    source=game, artifact=artifact, out_dir=base / "force-pass",
                    engine="rgss3", installed_sha=sha,
                    frames=[("title", black_png), ("play-scene", play_png)],
                    audio="non-silent", engine_gaps=0, verdict="pass")

            cli_dir = base / "cli-tsv"
            proc = subprocess.run(
                [sys.executable, str(tool),
                 "--source", str(game), "--artifact", str(artifact),
                 "--json", str(base / "cli-source-only.json"),
                 "--source-only", "--tsv-dir", str(cli_dir)],
                capture_output=True, text=True, timeout=120)
            self.assertNotEqual(
                proc.returncode, 0,
                "B2: --source-only --tsv-dir 须阻断而非产出假绿统一证据")
            runtime_cli = cli_dir / "runtime-evidence.tsv"
            if runtime_cli.is_file():
                self.assertTrue(pc2android.evaluate_render_evidence_bound(
                    runtime_cli, "rgss3", cli_dir),
                    "B2: CLI 不得产出穿透生产渲染门禁的全绿 TSV")
            else:
                self.assertFalse(
                    cli_dir.is_dir() and any(cli_dir.iterdir()),
                    "B2: 被阻断的 CLI 不应写出 TSV 产物")
            proc2 = subprocess.run(
                [sys.executable, str(tool),
                 "--source", str(game), "--artifact", str(artifact),
                 "--json", str(base / "cli-no-frames.json"),
                 "--tsv-dir", str(base / "cli-no-frames")],
                capture_output=True, text=True, timeout=120)
            self.assertNotEqual(
                proc2.returncode, 0,
                "B2: 缺实拍帧与音频的 --tsv-dir 调用须阻断")
            cli_no_frames_runtime = base / "cli-no-frames" / "runtime-evidence.tsv"
            if cli_no_frames_runtime.is_file():
                self.assertTrue(pc2android.evaluate_render_evidence_bound(
                    cli_no_frames_runtime, "rgss3", base / "cli-no-frames"),
                    "B2: 缺帧 CLI 不得产出全绿 TSV")
            ev_dir = base / "evidence"
            rgss3_runtime_evidence.write_unified_tsv_evidence(
                source=game, artifact=artifact, out_dir=ev_dir, engine="rgss3",
                installed_sha=sha, allow_synthetic_frames=True)
            runtime_tsv = ev_dir / "runtime-evidence.tsv"
            frames_tsv = ev_dir / "delivery-frames-rgss3.tsv"
            resources_tsv = ev_dir / "delivery-resources-rgss3.tsv"
            self.assertEqual(
                pc2android.evaluate_render_evidence_bound(
                    runtime_tsv, "rgss3", ev_dir), [])
            self.assertEqual(
                pc2android.evaluate_resource_evidence_bound(
                    runtime_tsv, "rgss3", ev_dir, game_dir=game), [])
            saved_frames = frames_tsv.read_text(encoding="utf-8")
            saved_resources = resources_tsv.read_text(encoding="utf-8")
            saved_runtime = runtime_tsv.read_text(encoding="utf-8")

            frames_tsv.write_text(
                saved_frames.replace(
                    f"# artifact_sha={sha}", f"# artifact_sha={'1' * 64}"),
                encoding="utf-8")
            errs = render_evidence.verify_frames_manifest(
                frames_tsv, "rgss3", artifact_sha=sha)
            self.assertTrue(
                any("frame-evidence-sha-mismatch" in e for e in errs), errs)
            self.assertTrue(pc2android.evaluate_render_evidence_bound(
                runtime_tsv, "rgss3", ev_dir))
            self.assertTrue(
                rgss3_runtime_evidence.verify_unified_tsv_evidence(
                    ev_dir, "rgss3", artifact_sha=sha, game_dir=game))
            frames_tsv.write_text(saved_frames, encoding="utf-8")

            frames_tsv.write_text(
                "\n".join(
                    line for line in saved_frames.splitlines()
                    if not line.startswith("# artifact_sha=")) + "\n",
                encoding="utf-8")
            errs = render_evidence.verify_frames_manifest(
                frames_tsv, "rgss3", artifact_sha=sha)
            self.assertTrue(
                any("frame-evidence-missing-sha" in e for e in errs), errs)
            self.assertTrue(pc2android.evaluate_render_evidence_bound(
                runtime_tsv, "rgss3", ev_dir))
            frames_tsv.write_text(saved_frames, encoding="utf-8")

            resources_tsv.write_text(
                saved_resources.replace(
                    f"# artifact_sha={sha}", f"# artifact_sha={'2' * 64}"),
                encoding="utf-8")
            errs = render_evidence.verify_resource_manifest(
                resources_tsv, "rgss3", artifact_sha=sha, game_dir=game)
            self.assertTrue(
                any("resource-sha-mismatch" in e for e in errs), errs)
            self.assertTrue(pc2android.evaluate_resource_evidence_bound(
                runtime_tsv, "rgss3", ev_dir, game_dir=game))
            resources_tsv.write_text(saved_resources, encoding="utf-8")
            resources_tsv.write_text(
                "\n".join(
                    line for line in saved_resources.splitlines()
                    if not line.startswith("# artifact_sha=")) + "\n",
                encoding="utf-8")
            errs = render_evidence.verify_resource_manifest(
                resources_tsv, "rgss3", artifact_sha=sha, game_dir=game)
            self.assertTrue(
                any("resource-evidence-missing-sha" in e for e in errs), errs)
            resources_tsv.write_text(saved_resources, encoding="utf-8")

            tampered_runtime = saved_runtime.replace(
                f"\t{sha}\t{sha}\t", f"\t{sha}\t{'9' * 64}\t")
            self.assertNotEqual(tampered_runtime, saved_runtime)
            runtime_tsv.write_text(tampered_runtime, encoding="utf-8")
            errs = rgss3_runtime_evidence.verify_unified_tsv_evidence(
                ev_dir, "rgss3", artifact_sha=sha, game_dir=game)
            self.assertTrue(
                any(e.startswith("sha-mismatch:rgss3") for e in errs), errs)
            runtime_tsv.write_text(saved_runtime, encoding="utf-8")

            frames_tsv.unlink()
            errs = render_evidence.verify_frames_manifest(
                frames_tsv, "rgss3", artifact_sha=sha)
            self.assertTrue(
                any(e.startswith("missing-frame-evidence:rgss3") for e in errs),
                errs)
            self.assertTrue(pc2android.evaluate_render_evidence_bound(
                runtime_tsv, "rgss3", ev_dir))
            self.assertTrue(
                rgss3_runtime_evidence.verify_unified_tsv_evidence(
                    ev_dir, "rgss3", artifact_sha=sha, game_dir=game))
            frames_tsv.write_text(saved_frames, encoding="utf-8")

            resources_tsv.unlink()
            errs = render_evidence.verify_resource_manifest(
                resources_tsv, "rgss3", artifact_sha=sha)
            self.assertTrue(
                any(e.startswith("missing-resource-evidence:rgss3")
                    for e in errs), errs)
            self.assertTrue(pc2android.evaluate_resource_evidence_bound(
                runtime_tsv, "rgss3", ev_dir))
            self.assertTrue(
                rgss3_runtime_evidence.verify_unified_tsv_evidence(
                    ev_dir, "rgss3", artifact_sha=sha, game_dir=game))
            resources_tsv.write_text(saved_resources, encoding="utf-8")

            resources_tsv.write_text(
                saved_resources.replace(
                    "# inventory_source=derived",
                    "# inventory_source=unavailable"),
                encoding="utf-8")
            errs = render_evidence.verify_resource_manifest(
                resources_tsv, "rgss3", artifact_sha=sha)
            self.assertTrue(
                any("inventory_source=unavailable(expected-derived)" in e
                    for e in errs), errs)
            self.assertTrue(pc2android.evaluate_resource_evidence_bound(
                runtime_tsv, "rgss3", ev_dir))
            self.assertTrue(pc2android.evaluate_render_evidence_bound(
                runtime_tsv, "rgss3", ev_dir))
            self.assertTrue(
                rgss3_runtime_evidence.verify_unified_tsv_evidence(
                    ev_dir, "rgss3", artifact_sha=sha, game_dir=game))
            resources_tsv.write_text(saved_resources, encoding="utf-8")

            empty = base / "empty-game"
            empty.mkdir()
            stray = base / "stray-game"
            stray.mkdir()
            (stray / "readme.txt").write_text("no game", encoding="utf-8")
            empty_loose = base / "empty-loose"
            (empty_loose / "Data").mkdir(parents=True)
            (empty_loose / "Graphics").mkdir()
            corrupt = base / "corrupt-game"
            corrupt.mkdir()
            (corrupt / "Game.rgss3a").write_bytes(b"not an archive" * 4)
            for engine in ("rgss1", "rgss2", "rgss3"):
                for target in (empty, stray, base / "missing-game"):
                    with self.assertRaises(
                            render_evidence.RenderEvidenceError,
                            msg=f"{engine}:{target}"):
                        render_evidence.derive_expected_resources(engine, target)
                    with self.assertRaises(
                            render_evidence.RenderEvidenceError,
                            msg=f"{engine}:{target}"):
                        render_evidence.expected_assets(engine, target)
                with self.assertRaises(
                        render_evidence.RenderEvidenceError, msg=engine):
                    render_evidence.derive_expected_resources(engine, empty_loose)
            with self.assertRaises(render_evidence.RenderEvidenceError):
                render_evidence.derive_expected_resources("rgss3", corrupt)


if __name__ == "__main__":
    unittest.main()
