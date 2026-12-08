"""S5 直译锚（r1）：用户原话直译——安装预置包→启动→标题→新游戏→地图对话→存档→读档→继续。

红线：rgss3 预置包尚未产出/安装，本测试在垂直切片前必须红。
转绿条件（S6 W1+）：设备（emulator-5554）上预置包可安装并走完整路径；
同时 05 域 runtime-evidence manifest 建立后，负锚 desktop_only_evidence 转为"桌面证据被拒"的通过态。

05 准备骨架（V1-V8）：
- 设备锚以 PC2A_DEVICE_TEST 三态门控（未设→具名 skip；设而无 adb/设备/预置包→
  Fatal fail，不假绿），参考 tests/test_rgss3_device.py 的 _adb 模式；
  设备号可用 PC2A_DEVICE_SERIAL 指定（缺省取 adb 首个在线设备，验收机 emulator-5554）。
- V5「オープニングを見ますか？」的视觉判定属 05 手验（manual-required）：
  test_touch_polish 只自动断言触摸确认键后进程存活、画面持续渲染。
- V7/V8（licenses 随包与 fork pin、验收记录绑定构建 sha）纯本地读交付 APK，
  默认 /tmp/rgss3-out/Preset-Rgss3.apk，可用 PC2A_RGSS3_APK 指向。
- 05 域已归档（a28f0ac）：acceptance/ 随变更整体移入
  openspec/changes/archive/2026-12-08-rgss3-onboarding/，本测试按该入库副本读取。
"""
import hashlib
import json
import os
import re
import shutil
import subprocess
import time
import unittest
import zipfile
from pathlib import Path

PKG = os.environ.get("PC2A_RGSS3_PKG", "com.p2a.rgss3.preset")
APP_GAME_DIR = f"/sdcard/Android/data/{PKG}/files/game"
ARTIFACT_APK = Path(os.environ.get("PC2A_RGSS3_APK", "/tmp/rgss3-out/Preset-Rgss3.apk"))
ACCEPT_DIR = (Path(__file__).resolve().parent.parent /
              "openspec/changes/archive/2026-12-08-rgss3-onboarding/acceptance")
FORK_PIN = "88d16d3f"


def _current_focus(window_dump):
    for line in window_dump.splitlines():
        if "mCurrentFocus=" in line:
            return line
    return ""


def volume_trap(ini_text):
    """True = IniFile 音量陷阱（静音为 0）：缺 [AudioVol] 段、缺 BGM 键或 BGM<=0。"""
    section = re.search(r"^\[AudioVol\]\s*$", ini_text, re.M)
    if section is None:
        return True
    block = ini_text[section.end():]
    nxt = re.search(r"^\[", block, re.M)
    if nxt:
        block = block[:nxt.start()]
    bgm = re.search(r"^BGM\s*=\s*(\S+)\s*$", block, re.M)
    if bgm is None:
        return True
    try:
        return int(bgm.group(1)) <= 0
    except ValueError:
        return True


def confirm_key_missing(layout_text):
    """True = 默认触摸布局缺确认键（RGSS2+ 通用确认 = KEYCODE_SPACE→"C"）。"""
    return re.search(r'KEYCODE_SPACE,\s*"C"', layout_text) is None


def licenses_missing(entry_names, source_text):
    """True = 交付包合规缺失：缺 GPL-3.0/SOURCE 条目或 SOURCE.txt 无 fork pin。"""
    needed = {"assets/licenses/GPL-3.0.txt", "assets/licenses/SOURCE.txt"}
    if not needed.issubset(set(entry_names)):
        return True
    return FORK_PIN not in source_text


def evidence_acceptable(manifest):
    """True = runtime-evidence 可作为真机验收凭据（05 design D2）。

    full 模式、installed 层在场且 artifact == installed；source-only（桌面）
    或哈希漂移的 manifest 一律不接受。
    """
    if not isinstance(manifest, dict) or manifest.get("mode") != "full":
        return False
    installed = manifest.get("installed")
    if not isinstance(installed, dict) or not installed.get("sha256"):
        return False
    if manifest.get("matched") is not True:
        return False
    artifact = manifest.get("artifact") or {}
    return artifact.get("sha256") == installed.get("sha256")


class TestDeviceAcceptance(unittest.TestCase):
    def _adb(self, need_pkg=None):
        """三态门控：未设 PC2A_DEVICE_TEST→具名 skip；设而缺 adb/设备/包→Fatal fail。"""
        if not os.environ.get("PC2A_DEVICE_TEST"):
            self.skipTest("PC2A_DEVICE_TEST 未设置：设备锚具名跳过")
        adb = shutil.which("adb")
        if adb is None:
            self.fail("PC2A_DEVICE_TEST=1 但找不到 adb：有门缺设备是 Fatal，不是 Skip")
        cmd = [adb]
        serial = os.environ.get("PC2A_DEVICE_SERIAL")
        if serial:
            cmd += ["-s", serial]
        out = subprocess.run(cmd + ["devices"], capture_output=True, text=True).stdout
        if "\tdevice" not in out:
            self.fail("PC2A_DEVICE_TEST=1 但 adb devices 无在线设备：有门缺设备是 Fatal")
        if need_pkg is not None:
            pm = subprocess.run(cmd + ["shell", "pm", "path", need_pkg],
                                capture_output=True, text=True).stdout
            if "package:" not in pm:
                self.fail(f"设备锚前置缺失：{need_pkg} 未安装（03 域装配产物）")
        return cmd

    def _launch(self, cmd, timeout_s=20):
        """force-stop + LAUNCHER 启动，轮询 mCurrentFocus 直至就绪或超时。"""
        subprocess.run(cmd + ["shell", "am", "force-stop", PKG], capture_output=True)
        subprocess.run(cmd + ["shell", "monkey", "-p", PKG,
                              "-c", "android.intent.category.LAUNCHER", "1"],
                       capture_output=True)
        current = ""
        for _ in range(timeout_s // 2):
            time.sleep(2)
            dump = subprocess.run(cmd + ["shell", "dumpsys", "window"],
                                  capture_output=True, text=True).stdout
            current = _current_focus(dump)
            if "MainActivity" in current:
                break
        return current

    def test_device_full_path(self):
        """正锚（05.1）：预置包已装到验收机（控制面/菜单面/翻译互动路径的前置）。

        路径范围按 owner 2026-12-08 裁定：游玩跨过一个场景即止，被剧情锁定的
        菜单项（地图菜单、存/读档）记「不可达」，不为解锁推进游玩。
        设备门控同 V1-V6 的 _adb 三态：无设备的机器（CI 等）未设 PC2A_DEVICE_TEST
        即具名 skip；设而缺 adb/在线设备则 Fatal fail，锚点不因缺设备而假绿。
        """
        cmd = self._adb()
        path = subprocess.run(
            cmd + ["shell", "pm", "path", PKG],
            capture_output=True,
            text=True,
        )
        self.assertIn(
            "package:",
            path.stdout,
            "直译锚红：rgss3 预置包尚未安装，控制面/菜单面/翻译的互动路径验收尚未发生",
        )

    def test_desktop_only_evidence(self):
        """负锚（05.1）：桌面证据不得顶替真机 runtime-evidence。

        真机 manifest 建立前按直译锚语义保持红；建立后须为 full 模式、
        installed 层在场且与 artifact 哈希一致，source-only（桌面）形态被拒。
        manifest 默认取仓内 acceptance/ 的入库副本（PC2A_RGSS3_EVIDENCE 可覆盖）。
        """
        manifest_path = Path(os.environ.get(
            "PC2A_RGSS3_EVIDENCE", str(ACCEPT_DIR / "runtime-evidence-2026-12-08-w5.json")))
        if not manifest_path.is_file():
            self.fail(
                f"desktop_only_evidence 负例：真机 runtime-evidence manifest 尚未建立"
                f"（{manifest_path}；用 tools/rgss3_runtime_evidence.py 生成并拷入 acceptance/，"
                f"05 域转绿前保持红）"
            )
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        self.assertTrue(
            evidence_acceptable(manifest),
            f"真机 manifest 不合验收：{manifest_path}（须 full 模式且 artifact==installed）")
        desktop_only = {
            "mode": "source-only",
            "artifact": manifest.get("artifact"),
            "installed": None,
            "matched": None,
        }
        self.assertFalse(
            evidence_acceptable(desktop_only),
            "负例失守：source-only（桌面）evidence 未被拒收")
        drifted = json.loads(json.dumps(manifest))
        drifted["installed"]["sha256"] = "0" * 64
        drifted["matched"] = False
        self.assertFalse(
            evidence_acceptable(drifted),
            "负例失守：artifact/installed 哈希漂移的 evidence 未被拒收")

    # ---------------------------------------------------------------- V1

    def test_v1_installed_package(self):
        """V1：预置包已安装（pm path 有 package: 且 base.apk 在设备上可见）。"""
        cmd = self._adb(need_pkg=PKG)
        pm = subprocess.run(cmd + ["shell", "pm", "path", PKG],
                            capture_output=True, text=True).stdout
        bases = [line.strip()[len("package:"):]
                 for line in pm.splitlines() if line.strip().startswith("package:")]
        self.assertTrue(bases, f"V1 失守：pm path 无 package: 行（{pm!r}）")
        ls = subprocess.run(cmd + ["shell", "ls", bases[0]],
                            capture_output=True, text=True)
        self.assertEqual(0, ls.returncode,
                         f"V1 失守：pm path 给出的安装包在设备上不可见（{bases[0]}）")

    # ---------------------------------------------------------------- V2

    def test_v2_preset_launch_skips_library(self):
        """V2：预置启动直入 MainActivity（跳过库/文件列表界面）。"""
        cmd = self._adb(need_pkg=PKG)
        current = self._launch(cmd)
        self.assertIn("MainActivity", current,
                      f"V2 失守：预置启动后应直入 MainActivity；实际 mCurrentFocus={current!r}")
        self.assertNotIn("LauncherActivity", current, "V2 失守：不得停留在库界面")

    # ---------------------------------------------------------------- V3

    def test_v3_title_frame_nonempty(self):
        """V3：标题画面存在（截图非空即可；视觉判定属 05 手验）。"""
        cmd = self._adb(need_pkg=PKG)
        self._launch(cmd)
        shot = subprocess.run(cmd + ["exec-out", "screencap", "-p"],
                              capture_output=True).stdout
        self.assertGreater(len(shot), 10_000,
                           "V3 失守：截图字节过小，标题画面未渲染")
        self.assertEqual(b"\x89PNG\r\n\x1a\n", shot[:8], "V3 失守：截图不是 PNG")

    # ---------------------------------------------------------------- V4

    def test_v4_external_game_dir(self):
        """V4：预置展开到 Android/data/<pkg>/files/game（Game.ini 在外部存档根可见）。"""
        cmd = self._adb(need_pkg=PKG)
        remote = f"{APP_GAME_DIR}/Game.ini"
        out = subprocess.run(cmd + ["shell", "ls", remote],
                             capture_output=True, text=True)
        self.assertEqual(0, out.returncode,
                         f"V4 失守：{remote} 不存在（预置未展开到 externalDir）")

    # ---------------------------------------------------------------- V5

    def test_touch_polish(self):
        """正锚（V5）：触摸确认键（Space→Input::C）不崩溃、画面持续渲染。

        「はじめから→オープニングを見ますか？」的视觉确认属 05 W4 手验（manual-required），
        本骨架只自动断言触摸链路存活。
        """
        cmd = self._adb(need_pkg=PKG)
        current = self._launch(cmd)
        self.assertIn("MainActivity", current, "V5 前置失守：未进入 MainActivity")
        wm = subprocess.run(cmd + ["shell", "wm", "size"],
                            capture_output=True, text=True).stdout
        m = re.search(r"(\d+)x(\d+)", wm)
        self.assertIsNotNone(m, f"V5 失守：wm size 不可解析（{wm!r}）")
        width, height = int(m.group(1)), int(m.group(2))
        x, y = int(width * 0.93), int(height * 0.62)  # genericDefault 确认键位
        subprocess.run(cmd + ["shell", "input", "tap", str(x), str(y)],
                       capture_output=True)
        time.sleep(2)
        # 游戏进程名为 <pkg>:game（pidof 按 comm 截断 15 字符，匹配不到全名）
        ps = subprocess.run(cmd + ["shell", "ps", "-A"],
                            capture_output=True, text=True).stdout
        self.assertIn(PKG, ps, "V5 失守：确认键触摸后进程消失（触摸链路崩溃）")
        shot = subprocess.run(cmd + ["exec-out", "screencap", "-p"],
                              capture_output=True).stdout
        self.assertGreater(len(shot), 10_000, "V5 失守：触摸后画面未渲染")
        print("manual-required: 「オープニングを見ますか？」视觉确认属 05 W4 手验；"
              "本用例仅断言触摸链路不崩溃")

    def test_default_keymap_missing(self):
        """负锚（V5）：缺确认键（Space）绑定的默认布局必须被判失配。"""
        missing = 'l.controls.add(b(KeyEvent.KEYCODE_C, "C", 0.93f, 0.62f));'
        fixed = 'l.controls.add(b(KeyEvent.KEYCODE_SPACE, "C", 0.93f, 0.62f));'
        self.assertTrue(confirm_key_missing(missing),
                        "负例失守：C 字母键映射未被判缺确认键")
        self.assertFalse(confirm_key_missing(fixed),
                         "负例失守：Space 确认键被误判缺失")

    # ---------------------------------------------------------------- V6

    def test_audio_bgm_se(self):
        """正锚（V6）：音量经菜单落盘——Game.ini 含 [AudioVol] 且 BGM 非 0。"""
        cmd = self._adb(need_pkg=PKG)
        remote = f"{APP_GAME_DIR}/Game.ini"
        out = subprocess.run(cmd + ["shell", "cat", remote], capture_output=True)
        self.assertEqual(0, out.returncode, f"V6 前置缺失：读不到 {remote}")
        # Game.ini 为 cp932 编码（日文注释），按键行 ASCII——按替换解码保行结构
        text = out.stdout.decode("utf-8", "replace")
        self.assertFalse(volume_trap(text),
                         f"V6 失守：Game.ini 音量段落 0/缺失（IniFile 陷阱）——{text[-400:]!r}")

    def test_silent_volume_zero(self):
        """负锚（V6）：缺段/缺键/BGM=0 的静音陷阱必须被检出。"""
        self.assertTrue(volume_trap("[Game]\nTitle=Sample\n"),
                        "负例失守：缺 [AudioVol] 段未被判静音陷阱")
        self.assertTrue(volume_trap("[AudioVol]\nBGM=0\nSE=100\n"),
                        "负例失守：BGM=0 未被判静音陷阱")
        self.assertFalse(volume_trap("[AudioVol]\nBGM=85\nSE=100\nBGS=100\nME=100\n"),
                         "负例失守：正常音量被误判")

    # ---------------------------------------------------------------- V7/V8

    def test_acceptance_docs(self):
        """正锚（V7/V8）：交付 APK 随包 licenses（GPL-3.0/SOURCE）且 SOURCE.txt 含
        fork pin；验收记录绑定本次构建 sha。"""
        apk = ARTIFACT_APK
        if not apk.is_file():
            self.skipTest(f"具名 skip：交付 APK 不在本机（{apk}；可用 PC2A_RGSS3_APK 指向）")
        with zipfile.ZipFile(apk) as zf:
            names = set(zf.namelist())
            gpl = (zf.read("assets/licenses/GPL-3.0.txt").decode("utf-8", "replace")
                   if "assets/licenses/GPL-3.0.txt" in names else "")
            source_txt = (zf.read("assets/licenses/SOURCE.txt").decode("utf-8", "replace")
                          if "assets/licenses/SOURCE.txt" in names else "")
        self.assertFalse(
            licenses_missing(names, source_txt),
            f"V7/V8 失守：licenses 随包不全——{sorted(n for n in names if 'licenses' in n)}")
        self.assertIn("GNU GENERAL PUBLIC LICENSE", gpl, "GPL-3.0.txt 正文缺失")
        self.assertIn("Version 3", gpl, "GPL-3.0.txt 版本行缺失")
        self.assertIn(FORK_PIN, source_txt, "SOURCE.txt 缺 fork pin 行")

        digest = hashlib.sha256()
        with open(apk, "rb") as fh:
            for chunk in iter(lambda: fh.read(1 << 20), b""):
                digest.update(chunk)
        apk_sha = digest.hexdigest()
        records = sorted(ACCEPT_DIR.glob("validation-*.md"))
        self.assertTrue(records, "验收记录缺失：acceptance/ 下须有 validation-*.md")
        bound = [p.name for p in records
                 if apk_sha in p.read_text(encoding="utf-8", errors="replace")]
        self.assertTrue(bound, f"验收记录未绑定构建 sha {apk_sha}（证据须钉在本次构建上）")

    def test_gpl_entry_missing(self):
        """负锚（V7/V8）：缺 licenses 条目或缺 fork pin 的包必须被判合规缺失。"""
        good = {"assets/licenses/GPL-3.0.txt", "assets/licenses/SOURCE.txt"}
        self.assertTrue(licenses_missing(set(), f"pin {FORK_PIN}"),
                        "负例失守：空包未被判缺 licenses")
        self.assertTrue(licenses_missing({"assets/licenses/GPL-3.0.txt"},
                                         f"pin {FORK_PIN}"),
                        "负例失守：缺 SOURCE.txt 未被判合规缺失")
        self.assertTrue(licenses_missing(good, "no fork pin"),
                        "负例失守：缺 fork pin 未被判合规缺失")
        self.assertFalse(licenses_missing(good, f"commit {FORK_PIN}"),
                         "负例失守：合规包被误判")


if __name__ == "__main__":
    unittest.main()
