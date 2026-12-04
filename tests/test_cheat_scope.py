"""00-catalog 00.5：`--cheat` 的适用范围与不适用时的告警。

作弊补丁只读 RPG Maker 数据与 HTML5 GameData；其它引擎即使打开开关也不会
有任何效果。告警只打印一行、不中止流程，也不改动任何旗标。测试名按
closure.tsv 冻结，改名 = 重开叶。
"""
import contextlib
import io
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / 'skills' / 'pc2android' / 'scripts'
for entry in (ROOT, SCRIPTS):
    if str(entry) not in sys.path:
        sys.path.insert(0, str(entry))

from tests.test_studio_options_symptom import load_module, pc2android  # noqa: E402


class TestCheatScope(unittest.TestCase):

    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix='p2a-cheat-'))
        self.addCleanup(shutil.rmtree, self.tmp, True)
        self.module = pc2android()

    def warn(self, engine, cheat):
        stream = io.StringIO()
        with contextlib.redirect_stdout(stream):
            result = self.module.warn_cheat_inapplicable(engine, cheat)
        return result, stream.getvalue()

    def test_cheat_warns_on_inapplicable_engine(self):
        for engine in ('crysirror', 'godot'):
            stream = io.StringIO()
            with contextlib.redirect_stdout(stream):
                warned = self.module.warn_cheat_inapplicable(engine, True)
            output = stream.getvalue()
            self.assertTrue(warned, engine)
            self.assertIn('WARNING', output)
            self.assertIn(engine, output)
            self.assertIn('--cheat', output)
        for engine in ('rmmv', 'rmmz', 'nwjs', 'electron'):
            warned, output = self.warn(engine, True)
            self.assertFalse(warned, engine)
            self.assertEqual('', output, engine)

    def test_cheat_unknown_engine_treated_as_inapplicable(self):
        for engine in ('unknown', 'windows', '', None):
            warned, output = self.warn(engine, True)
            self.assertTrue(warned, engine)
            self.assertIn('WARNING', output)
            self.assertIn(str(engine), output)

    def test_cheat_warning_keeps_flags_unchanged(self):
        game = self.tmp / 'qlie'
        game.mkdir()
        (game / 'GameData').mkdir()
        (game / 'GameData' / 'data1.pack').write_bytes(b'pack')
        args = self.module.parse_args([
            '--source', str(game), '--name', 'x', '--application-id', 'com.example.x',
            '--cheat', '--dry-run',
        ])
        before = dict(vars(args))
        warned, output = self.warn('crysirror', args.cheat)
        self.assertTrue(warned)
        self.assertIn('WARNING', output)
        self.assertTrue(args.cheat)
        self.assertEqual(before, dict(vars(args)))
        # 关闭开关时不告警，也不改动任何旗标。
        warned, output = self.warn('crysirror', False)
        self.assertFalse(warned)
        self.assertEqual('', output)
        self.assertEqual(before, dict(vars(args)))

    def test_cheat_help_states_the_real_scope(self):
        stream = io.StringIO()
        with contextlib.redirect_stdout(stream):
            with self.assertRaises(SystemExit):
                self.module.parse_args(['--help'])
        self.assertIn('价格/经验作弊（RPG Maker 数据 + HTML5 GameData）', stream.getvalue())


if __name__ == '__main__':
    unittest.main()
