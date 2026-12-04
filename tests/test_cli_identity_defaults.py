"""01-defaults 01.9：`--name` / `--application-id` 缺省时自动推导。

用户不指定即推荐默认：二者缺省时由 ``derive_identity`` 从游戏目录推导
（``index.html`` 标题 → ``package.json`` → 目录名 → ``.exe`` 名），显式给值
原样保留。测试名按 closure.tsv 冻结，改名 = 重开叶。
"""
import contextlib
import io
import re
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

from tests.test_studio_options_symptom import pc2android  # noqa: E402

PACKAGE_ID = r'[A-Za-z][A-Za-z0-9_]*(\.[A-Za-z][A-Za-z0-9_]*)+'


class TestIdentityDefaults(unittest.TestCase):

    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix='p2a-identity-'))
        self.addCleanup(shutil.rmtree, self.tmp, True)
        self.module = pc2android()
        self.game = self.tmp / 'SaiminYugi'
        (self.game / 'www').mkdir(parents=True)
        (self.game / 'www' / 'index.html').write_text(
            '<html><head><title>催眠遊戯</title></head><body></body></html>', encoding='utf-8')

    def test_name_and_application_id_derived_when_omitted(self):
        args = self.module.parse_args(['--source', str(self.game), '--dry-run'])
        self.assertEqual('催眠遊戯', args.name)
        self.assertTrue(args.application_id.startswith('com.pc2android.'), args.application_id)

    def test_derived_application_id_is_valid_package(self):
        args = self.module.parse_args(['--source', str(self.game), '--dry-run'])
        self.assertIsNotNone(re.fullmatch(PACKAGE_ID, args.application_id), args.application_id)
        self.assertEqual(self.module.derive_identity(self.game)[1], args.application_id)

    def test_explicit_name_and_application_id_are_kept(self):
        args = self.module.parse_args([
            '--source', str(self.game), '--dry-run',
            '--name', 'My Game', '--application-id', 'com.example.mygame',
        ])
        self.assertEqual('My Game', args.name)
        self.assertEqual('com.example.mygame', args.application_id)

    def test_directory_name_used_when_no_title(self):
        (self.game / 'www' / 'index.html').unlink()
        args = self.module.parse_args(['--source', str(self.game), '--dry-run'])
        self.assertEqual('SaiminYugi', args.name)

    def test_application_id_follows_explicit_name(self):
        args = self.module.parse_args(['--source', str(self.game), '--dry-run', '--name', 'My Game'])
        self.assertEqual('My Game', args.name)
        self.assertEqual('com.pc2android.mygame', args.application_id)

    def test_invalid_explicit_application_id_rejected(self):
        stream = io.StringIO()
        with contextlib.redirect_stderr(stream), self.assertRaises(SystemExit):
            self.module.parse_args(['--source', str(self.game), '--dry-run', '--application-id', 'not a package'])
        self.assertIn('--application-id must be a valid Java package name', stream.getvalue())


if __name__ == '__main__':
    unittest.main()
