"""02.1 workbook discovery, template export and content cache keys.

Discovery has to walk a game tree that also holds this repository's backend
directories and the build staging area, and the exported template has to stay
readable by the loader the build already uses.
"""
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

import pc2android
import workbook_template
from tests.test_studio_options_symptom import write_xlsx


class TestWorkbookTemplate(unittest.TestCase):

    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix='p2a-workbook-'))
        self.addCleanup(shutil.rmtree, self.tmp, True)

    def test_workbook_template_round_trips_through_loader(self):
        rows = ['こんにちは', 'ハルカ', '薬']
        written = workbook_template.write_workbook_template(self.tmp / '文本对照.xlsx', rows)
        read_back = pc2android.load_translation_workbook(written, include_unchanged=True)
        self.assertEqual({row: '' for row in rows}, read_back)
        # A blank template is "not translated yet": the loader reads it back, but
        # discovery never adopts it, so it cannot silence a real table.
        self.assertIsNone(workbook_template.find_workbook(self.tmp))
        write_xlsx(written, [(rows[0], '你好'), (rows[1], ''), (rows[2], '')])
        found = workbook_template.find_workbook(self.tmp)
        self.assertIsNotNone(found)
        path, translations = found
        self.assertEqual(written, path)
        self.assertEqual({'こんにちは': '你好', 'ハルカ': '', '薬': ''}, translations)

    def test_workbook_recursive_discovery_skips_hidden_and_work_dirs(self):
        for pruned in ('.hidden', '.android-port-work', 'skills', 'openspec'):
            (self.tmp / pruned).mkdir()
            write_xlsx(self.tmp / pruned / '文本对照.xlsx', [('a', '甲'), ('b', '乙'), ('c', '丙')])
        (self.tmp / 'patch').mkdir()
        write_xlsx(self.tmp / 'patch' / '文本对照.xlsx', [('e', '戊'), ('f', '己')])
        found = workbook_template.find_workbook(self.tmp)
        self.assertIsNotNone(found)
        path, translations = found
        self.assertEqual(self.tmp / 'patch' / '文本对照.xlsx', path)
        self.assertEqual({'e': '戊', 'f': '己'}, translations)

    def test_workbook_root_preferred_on_tie(self):
        write_xlsx(self.tmp / '文本对照.xlsx', [('a', '甲')])
        (self.tmp / 'patch').mkdir()
        write_xlsx(self.tmp / 'patch' / '文本对照.xlsx', [('b', '乙')])
        found = workbook_template.find_workbook(self.tmp)
        self.assertIsNotNone(found)
        path, translations = found
        self.assertEqual(self.tmp / '文本对照.xlsx', path)
        self.assertEqual({'a': '甲'}, translations)

    def test_workbook_prefers_the_richest_table(self):
        write_xlsx(self.tmp / '文本对照.xlsx', [('a', '甲')])
        (self.tmp / 'patch').mkdir()
        write_xlsx(self.tmp / 'patch' / '文本对照.xlsx', [('b', '乙'), ('c', '丙')])
        found = workbook_template.find_workbook(self.tmp)
        self.assertIsNotNone(found)
        path, translations = found
        self.assertEqual(self.tmp / 'patch' / '文本对照.xlsx', path)
        self.assertEqual(2, len(translations))

    def test_workbook_subdirectory_candidate_needs_header(self):
        (self.tmp / 'patch').mkdir()
        write_xlsx(self.tmp / 'patch' / '中文对照.xlsx', [('a', '甲')], headers=('項目', '値'))
        self.assertIsNone(workbook_template.find_workbook(self.tmp))
        write_xlsx(self.tmp / '文本对照.xlsx', [('a', '甲')], headers=('項目', '値'))
        found = workbook_template.find_workbook(self.tmp)
        self.assertIsNotNone(found)
        self.assertEqual(self.tmp / '文本对照.xlsx', found[0])

    def test_workbook_absent_returns_none(self):
        self.assertIsNone(workbook_template.find_workbook(self.tmp))
        self.assertIsNone(workbook_template.find_workbook(self.tmp / 'missing'))

    def test_content_cache_key_changes_with_rows(self):
        first = self.tmp / '文本对照.xlsx'
        second = self.tmp / 'translation.xlsx'
        write_xlsx(first, [('こんにちは', '你好')])
        write_xlsx(second, [('こんにちは', '你好')])
        rows = list(pc2android.load_translation_workbook(first, include_unchanged=True))
        same_rows = list(pc2android.load_translation_workbook(second, include_unchanged=True))
        self.assertEqual(rows, same_rows)
        key = workbook_template.content_cache_key(rows)
        self.assertEqual(64, len(key))
        self.assertEqual(key, workbook_template.content_cache_key(list(same_rows)))
        self.assertNotEqual(key, workbook_template.content_cache_key(rows + ['ハルカ']))
        self.assertNotEqual(
            workbook_template.content_cache_key(['a', 'b']),
            workbook_template.content_cache_key(['b', 'a']),
        )
        self.assertNotEqual(
            workbook_template.content_cache_key(['ab']),
            workbook_template.content_cache_key(['a', 'b']),
        )

    def test_rows_from_scripts_deduplicates_in_first_seen_order(self):
        scripts = {'data/A.json': ['b', 'a', ''], 'data/B.json': ['a', 'c']}
        self.assertEqual(['b', 'a', 'c'], workbook_template.rows_from_scripts(scripts))


if __name__ == '__main__':
    unittest.main()
