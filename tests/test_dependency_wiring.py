"""01-defaults 01.8：fontTools 依赖接线——requirements.txt 与 desktop/build.py。

`STUDIO_PYTHON_REQUIREMENTS` 与 `--ensure-env` 探针归 01.4（W3 接线单），本模块
只断言本波落地的两个文件。测试名按 claims/closure 冻结，改名 = 重开叶。
"""
import importlib.util
import re
import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BUILD = ROOT / 'desktop' / 'build.py'


def requirement_lines():
    text = (ROOT / 'requirements.txt').read_text(encoding='utf-8')
    return [line.strip() for line in text.splitlines()
            if line.strip() and not line.strip().startswith('#')]


def load_build():
    spec = importlib.util.spec_from_file_location('desktop_build_wiring', BUILD)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class TestDependencyWiring(unittest.TestCase):

    def test_requirements_list_fonttools(self):
        entries = requirement_lines()
        matches = [entry for entry in entries if re.match(r'(?i)^fonttools\b', entry)]
        self.assertEqual(1, len(matches), entries)
        self.assertEqual('fonttools>=4.50', matches[0])
        self.assertIn('websocket-client>=1.8,<2', entries)
        self.assertIn('Pillow>=10,<13', entries)

    def test_build_declares_the_fonttools_wheel_option(self):
        module = load_build()
        self.assertTrue(callable(module.resolve_fonttools_wheel))
        help_text = subprocess.run(
            [sys.executable, str(BUILD), '--help'],
            stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, check=True).stdout
        self.assertIn('--fonttools-wheel', help_text)

    def test_fonttools_is_importable_for_the_ensure_env_probe(self):
        import fontTools
        major, minor = (int(part) for part in fontTools.version.split('.')[:2])
        self.assertGreaterEqual((major, minor), (4, 50))


if __name__ == '__main__':
    unittest.main()
