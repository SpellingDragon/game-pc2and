"""unsupported-engines 直译锚（用户视角端到端）。

症状（S1/S3/S8）：`~/Downloads` 下的黑教室、巢作龙、新说魔法少女、七人 The Motion、cabi 五个游戏被 `detect_engine`
判为 `unknown`。本文件是验收矩阵第一行：夹具级识别锚首日必须红着（规划期
2026-12-05 落档，实现前运行结果为 FAIL）；真机锚按 `PC2A_DEVICE_TEST` 三态门控。
"""
import importlib.util
import shutil
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / 'skills' / 'pc2android' / 'scripts' / 'pc2android.py'
SPEC = importlib.util.spec_from_file_location('pc2android_engine_onboarding', SCRIPT)
pc2android = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(pc2android)

# cabi（用户称 NekoPack）为非脚本化引擎，依 S8 以逻辑移植形态接入（域 08）。
GAMES = (
    # (引擎, 真实游戏目录名, 最小夹具特征文件)
    ('bishop', '黑教室', ('bsxx.ini', 'data/Graphics.bsa')),
    ('aoi', '巢作龙', ('AGS.dll', 'ani.vfs')),
    ('srpgstudio', '新说魔法少女', ('data.dts', 'runtime.rts')),
    ('artemis', '七人', ('root.pfs',)),
    ('prison', 'cabi-被隔离的人们-解压', ('system/system.dat', 'pic/black.tad')),
)


def build_fixture(root, engine):
    for name in next(files for key, _, files in GAMES if key == engine):
        path = root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(b'')
    return root


class TestEngineOnboarding(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix='p2a-engines-')).resolve()
        self.addCleanup(shutil.rmtree, self.tmp, True)

    def test_detect_recognises_supported_engines(self):
        for engine, _, _ in GAMES:
            with self.subTest(engine=engine):
                fixture = build_fixture(self.tmp / engine, engine)
                self.assertEqual('crysirror', pc2android.detect_engine(fixture))

    def test_unknown_tree_stays_unknown(self):
        (self.tmp / 'readme.txt').write_text('not a game', encoding='utf-8')
        self.assertEqual('unknown', pc2android.detect_engine(self.tmp))

    def test_game_root_descends_to_engine_root(self):
        wrapped = self.tmp / '下载' / '解压'
        build_fixture(wrapped / '游戏', 'bishop')
        self.assertEqual((wrapped / '游戏').resolve(), pc2android.game_root(wrapped))

    def _device_test(self, engine, stage):
        self.assertTrue(callable(stage), f'{engine}: stage_crysirror_game 未导出')
        if not __import__('os').environ.get('PC2A_DEVICE_TEST'):
            self.skipTest('PC2A_DEVICE_TEST 未设置：真机锚跳过')
        adb = __import__('shutil').which('adb')
        if adb is None:
            self.fail('PC2A_DEVICE_TEST=1 但找不到 adb：有门缺设备是 Fatal，不是 Skip')
        import subprocess
        devices = subprocess.run([adb, 'devices'], capture_output=True, text=True, check=True).stdout
        if '\tdevice' not in devices:
            self.fail('PC2A_DEVICE_TEST=1 但 adb devices 无在线设备：有门缺设备是 Fatal')
        self.fail(f'真机锚尚未实现（05.4–05.5、05.8–05.10）：需 {stage.__name__} 构建 APK、安装、启动到标题并登记 runtime-evidence.tsv')

    def test_bishop_apk_reaches_title(self):
        self._device_test('bishop', pc2android.stage_crysirror_game)

    def test_aoi_apk_reaches_title(self):
        self._device_test('aoi', pc2android.stage_crysirror_game)

    def test_srpgstudio_apk_reaches_title(self):
        self._device_test('srpgstudio', pc2android.stage_crysirror_game)

    def test_artemis_apk_reaches_title(self):
        self._device_test('artemis', pc2android.stage_crysirror_game)

    def test_prison_apk_reaches_title(self):
        self._device_test('prison', pc2android.stage_crysirror_game)

    def test_device_test_gate_without_device_is_fatal(self):
        import subprocess
        import sys
        env = {'PC2A_DEVICE_TEST': '1', 'PATH': '/nonexistent'}
        result = subprocess.run(
            [sys.executable, '-m', 'unittest', 'tests.test_engine_onboarding.TestEngineOnboarding.test_bishop_apk_reaches_title'],
            capture_output=True, text=True, env=env, cwd=ROOT)
        self.assertNotEqual(0, result.returncode)
        self.assertIn('找不到 adb', result.stderr)

    def test_runtime_evidence_hash_mismatch_rejected(self):
        manifest = self.tmp / 'runtime-evidence.tsv'
        manifest.write_text(
            'kind\tpath\tsha256\nsource\t%s\t%s\nartifact\t%s\t%s\ninstalled\t%s\t%s\n'
            % (self.tmp, 'a' * 64, self.tmp / 'a.apk', 'b' * 64, self.tmp / 'i.apk', 'c' * 64),
            encoding='utf-8')
        import subprocess
        result = subprocess.run(
            ['bash', str(Path.home() / '.qoder/skills/openspec-multilevel-planning/scripts/validate.sh'),
             'runtime-evidence', str(manifest)],
            capture_output=True, text=True)
        self.assertNotEqual(0, result.returncode)


if __name__ == '__main__':
    unittest.main()
