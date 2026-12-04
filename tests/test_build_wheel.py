"""01-defaults 01.8：desktop/build.py 的 fontTools wheel 解析。

可选 `--fonttools-wheel PATH` 内置并在 SHA256SUMS 登记；不给路径则返回 None 走
在线兜底；路径不存在即报错。`main()` 需要 clang/go，本机跑不了，所以内置与登记
两项以源码断言钉住，解析本身是真实调用。测试名按 closure.tsv 冻结，改名 = 重开叶。
"""
import importlib.util
import inspect
import shutil
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BUILD = ROOT / 'desktop' / 'build.py'


def load_build():
    spec = importlib.util.spec_from_file_location('desktop_build_wheel', BUILD)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class TestBuildWheel(unittest.TestCase):

    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix='p2a-wheel-'))
        self.addCleanup(shutil.rmtree, self.tmp, True)
        self.build = load_build()

    def make_wheel(self, name='fonttools-4.69.1-py3-none-any.whl'):
        wheel = self.tmp / name
        wheel.write_bytes(b'PK\x03\x04fonttools')
        return wheel

    def test_build_fonttools_wheel_resolution(self):
        wheel = self.make_wheel()
        self.assertEqual(wheel, self.build.resolve_fonttools_wheel(wheel))
        self.assertEqual(wheel, self.build.resolve_fonttools_wheel(str(wheel)))
        self.assertTrue(self.build.resolve_fonttools_wheel(wheel).is_file())

    def test_build_fonttools_wheel_missing_file_rejected(self):
        missing = self.tmp / 'nope.whl'
        with self.assertRaises(FileNotFoundError) as caught:
            self.build.resolve_fonttools_wheel(missing)
        self.assertIn('nope.whl', str(caught.exception))
        with self.assertRaises(FileNotFoundError):
            self.build.resolve_fonttools_wheel(self.tmp)

    def test_build_fonttools_wheel_none_falls_back_to_online(self):
        self.assertIsNone(self.build.resolve_fonttools_wheel(None))

    def test_bundled_wheel_is_copied_and_registered_in_sha256sums(self):
        source = inspect.getsource(self.build.main)
        self.assertIn("stage / 'wheels' / fonttools_wheel.name", source)
        self.assertIn('fonttools_wheel.name}', source)
        self.assertIn('SHA256SUMS', source)

    def test_sha256sums_keeps_the_installer_line_first(self):
        source = inspect.getsource(self.build.main)
        self.assertIn("sums.insert(0, f'{installer_sha}  {installer.name}')", source)

    def test_resolution_is_repeatable(self):
        wheel = self.make_wheel()
        results = {self.build.resolve_fonttools_wheel(wheel) for _ in range(10)}
        self.assertEqual({wheel}, results)


if __name__ == '__main__':
    unittest.main()
