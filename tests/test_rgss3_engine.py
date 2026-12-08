"""01-engine-fork 锚测试（双载体：Android fork + 桌面 fork）。

路径经环境变量覆盖，未配置且默认位置缺失时具名 skip（缺 baseline 不假绿）。
正锚：rgss3_fork_baseline_build / rgss3_compat_loaded / rgss3_smoke_main_loop；
负锚：ndk_version_mismatch / volume_stub_returns_zero / clt_missing_ibtool。
"""
import json
import os
import unittest
from pathlib import Path

ANDROID_FORK = Path(os.environ.get(
    "RGSS3_FORK_ROOT", Path.home() / "Documents/codes/mkxp-z-android-reworked"))
DESKTOP_FORK = Path(os.environ.get(
    "RGSS3_DESKTOP_FORK_ROOT", Path.home() / "Documents/codes/mkxp-z"))

NDK_PIN = "25.2.9519653"


def read_text(path):
    return path.read_text(encoding="utf-8", errors="replace")


class TestRgss3Engine(unittest.TestCase):
    def _require(self, path, label):
        if not path.exists():
            self.skipTest(f"具名 skip：{label} 不在本机（{path}；可用 RGSS3_FORK_ROOT / "
                          f"RGSS3_DESKTOP_FORK_ROOT 指向）")
        return path

    # ---------------------------------------------------------------- C1

    @staticmethod
    def ndk_ok(version, pin=NDK_PIN):
        return version == pin

    def test_rgss3_fork_baseline_build(self):
        """正锚：fork 基线 pin（NDK 25.2.9519653/minSdk 19）与 arm64 构建产物在场。"""
        root = self._require(ANDROID_FORK, "Android fork 仓")
        deps = json.loads(read_text(root / "deps.json"))
        self.assertTrue(self.ndk_ok(deps["android"]["ndk"]["version"]),
                        "fork pin 漂移：deps.json ndk 须为 " + NDK_PIN)
        self.assertEqual(19, deps["android"]["minSdk"])
        apk = self._require(root / "dist" / "mkxp-z-0.3.0-arm64-v8a-release.apk",
                            "fork 构建产物（宿主直构或 tools/build-android.sh）")
        self.assertGreater(apk.stat().st_size, 10 * 1024 * 1024, "arm64 APK 异常小")

    def test_ndk_version_mismatch(self):
        """负锚：NDK 30 必须被判定不符（spec C1 Scenario）。"""
        self.assertFalse(self.ndk_ok("30.0.15729638"),
                         "负例失守：NDK 30 竟与基线 pin 相容")
        self.assertTrue(self.ndk_ok(NDK_PIN))

    # ---------------------------------------------------------------- C2

    @staticmethod
    def volume_is_silent_trap(text):
        """旧 stub 形态：缺 GetPrivateProfileInt，或 Write 恒返回 1（spec C2）。"""
        stub_write = 'when "WritePrivateProfileString", "WritePrivateProfileStringA" then 1'
        return ("GetPrivateProfileInt" not in text) or (stub_write in text)

    def test_rgss3_compat_loaded(self):
        """正锚：win32api.rb 载入路径完整（GetPrivateProfileInt + 落盘写 + 预加载集成）。"""
        root = self._require(ANDROID_FORK, "Android fork 仓")
        patch = self._require(root / "app/src/main/assets/patches/win32api.rb",
                              "assets/patches/win32api.rb")
        text = read_text(patch)
        self.assertIn("GetPrivateProfileInt", text)
        self.assertIn("WritePrivateProfileString", text)
        self.assertIn("ini_write", text)
        self.assertFalse(self.volume_is_silent_trap(text), "正锚失守：静音陷阱形态仍在")
        main_activity = read_text(root / "app/src/main/java/com/hatkid/mkxpz/MainActivity.java")
        self.assertIn('"patches/win32api.rb"', main_activity,
                      "预加载集成点缺失：MainActivity 未提取 win32api.rb")
        config_cpp = read_text(root / "app/jni/mkxp-z/src/config.cpp")
        self.assertIn('CONF_FILE "mkxp.json"', config_cpp)
        self.assertIn("--conf=", config_cpp,
                      "launcher conf 合并缺失：游戏目录 mkxp.json（字体等）将不生效")

    def test_volume_stub_returns_zero(self):
        """负锚：旧 stub（Write 恒 1 / 无 GetPrivateProfileInt）必须被判静音陷阱。"""
        legacy = 'when "WritePrivateProfileString", "WritePrivateProfileStringA" then 1'
        self.assertTrue(self.volume_is_silent_trap(legacy),
                        "负例失守：旧 stub 未被检出")
        no_int = "\n".join(line for line in legacy.splitlines())
        self.assertTrue(self.volume_is_silent_trap("class Win32API\nend\n"),
                        "负例失守：缺 GetPrivateProfileInt 未被检出")

    # ---------------------------------------------------------------- C3

    def test_rgss3_smoke_main_loop(self):
        """正锚：桌面 fork 预加载（load_data/save_data 物理回退）与 RGSS3 冒烟日志标志。"""
        root = self._require(DESKTOP_FORK, "桌面 fork 仓")
        compat = self._require(root / "scripts/preload/rgss3_compat.rb",
                               "scripts/preload/rgss3_compat.rb")
        text = read_text(compat)
        self.assertIn("load_data", text)
        self.assertIn("save_data", text)
        main_cpp = read_text(root / "src/main.cpp")
        self.assertIn("RGSS version %d", main_cpp,
                      "冒烟日志标志缺失：无法判定「脚本加载到主循环」")

    def test_clt_missing_ibtool(self):
        """负锚：CLT-only 主机路径（cp 代替 ibtool）在位，旧强制 ibtool 路径不回头。"""
        root = self._require(DESKTOP_FORK, "桌面 fork 仓")
        meson = self._require(root / "macos/views/meson.build", "macos/views/meson.build")
        text = read_text(meson)
        self.assertIn("CommandLineTools", text)
        self.assertIn("find_program('cp')", text,
                      "CLT 兼容补丁缺失：nib 生成可能回头依赖完整 Xcode")
        self.assertNotIn("find_program('ibtool', required: true)", text)


if __name__ == "__main__":
    unittest.main()
