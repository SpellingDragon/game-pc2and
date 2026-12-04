"""00-catalog 目录测试：选项按引擎/对照表条件出现，inspect 载荷加法且契约仍为 1。"""
import re
import shutil
import tempfile
import unittest
from pathlib import Path

from tests.test_studio_options_symptom import SCRIPTS, load_module, make_qlie_game, make_rpgm_game, pc2android


def ids(options):
    return [option['id'] for option in options]


class TestStudioOptionsCatalog(unittest.TestCase):

    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix='p2a-catalog-'))
        self.addCleanup(shutil.rmtree, self.tmp, True)
        self.module = pc2android()
        self.studio_options = load_module('studio_options', SCRIPTS / 'studio_options.py')

    def inspect(self, name, builder, workbook=None):
        root = self.tmp / name
        root.mkdir()
        builder(root, workbook=workbook) if workbook else builder(root)
        return self.module.studio_inspect(str(root))

    def test_options_follow_engine_and_workbook(self):
        rpgm = self.inspect('rpgm', make_rpgm_game, '文本对照.xlsx')
        self.assertEqual(['dry_run', 'keep_work', 'cheat', 'localization', 'target_lang'], ids(rpgm['options']))
        localization = next(o for o in rpgm['options'] if o['id'] == 'localization')
        self.assertEqual(['auto', 'none', 'hymt3'], [c['value'] for c in localization['choices']])
        self.assertEqual('auto', localization['default'])
        self.assertEqual('文本对照.xlsx', Path(localization['workbook']['path']).name)
        target = next(o for o in rpgm['options'] if o['id'] == 'target_lang')
        self.assertEqual({'localization': 'hymt3'}, target['requires'])
        qlie = self.inspect('qlie', make_qlie_game, '文本对照.xlsx')
        self.assertEqual(['dry_run', 'keep_work', 'localization', 'target_lang'], ids(qlie['options']))
        bare = self.inspect('bare', make_rpgm_game)
        self.assertEqual(['dry_run', 'keep_work', 'cheat', 'localization', 'target_lang'], ids(bare['options']))
        self.assertIsNone(bare['workbook'])
        localization = next(option for option in bare['options'] if option['id'] == 'localization')
        self.assertNotIn('workbook', localization)
        self.assertEqual('自动（不翻译）', localization['choices'][0]['label'])

    def test_options_ignore_workbook_for_engines_without_adapter(self):
        root = self.tmp / 'nwjs'
        root.mkdir()
        (root / 'package.json').write_text('{}', encoding='utf-8')
        (root / 'index.html').write_text('<html></html>', encoding='utf-8')
        from tests.test_studio_options_symptom import write_xlsx
        write_xlsx(root / '文本对照.xlsx', [('a', 'b')])
        payload = self.module.studio_inspect(str(root))
        self.assertEqual('nwjs', payload['engine'])
        self.assertEqual(['dry_run', 'keep_work', 'cheat'], ids(payload['options']))

    def test_inspect_payload_is_additive(self):
        payload = self.inspect('rpgm2', make_rpgm_game, '文本对照.xlsx')
        self.assertEqual(1, payload['contract'])
        for key in ('source', 'engine', 'name', 'application_id', 'requires_toolchain', 'problems',
                    'options', 'backend_version', 'workbook', 'qlie'):
            self.assertIn(key, payload)
        self.assertTrue(re.fullmatch(r'\d+\.\d+\.\d+', payload['backend_version']), payload['backend_version'])
        self.assertEqual(2, payload['workbook']['entries'])

    def test_build_options_rejects_malformed_info(self):
        with self.assertRaises(ValueError):
            self.studio_options.build_options({'engine': None})
        with self.assertRaises(ValueError):
            self.studio_options.build_options({})


if __name__ == '__main__':
    unittest.main()
