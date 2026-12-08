"""02-android-app 锚测试（预置模式/触摸键位/存档路径/字体占位）。

静态锚读 fork 源码；设备锚以 PC2A_DEVICE_TEST 三态门控（未设→具名 skip；
设而无 adb/设备/预置包→Fatal fail，不假绿）。预置包（PC2A_RGSS3_PKG 指定）
由 03 域装配产出，设备锚在装配后执行。
"""
import os
import re
import shutil
import subprocess
import tempfile
import time
import unittest
from pathlib import Path

ANDROID_FORK = Path(os.environ.get(
    "RGSS3_FORK_ROOT", Path.home() / "Documents/codes/mkxp-z-android-reworked"))
PRESET_PKG = os.environ.get("PC2A_RGSS3_PKG", "com.p2a.rgss3.preset")


def read_text(path):
    return path.read_text(encoding="utf-8", errors="replace")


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


if __name__ == "__main__":
    unittest.main()
