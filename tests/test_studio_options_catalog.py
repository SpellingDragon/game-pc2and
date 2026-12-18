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

    def test_rgss_exposes_cheat_and_localization(self):
        """正锚（04.2/C8）：rgss1/2/3 经 build_options 暴露 cheat 与翻译选项。"""
        for engine in ('rgss1', 'rgss2', 'rgss3'):
            info = {'engine': engine}
            self.assertTrue(self.studio_options.translation_capable(info), engine)
            options = self.studio_options.build_options(info)
            by_id = {option['id']: option for option in options}
            self.assertIn('cheat', by_id, engine)
            self.assertEqual('--cheat', by_id['cheat']['flag'], engine)
            self.assertEqual('bool', by_id['cheat']['type'], engine)
            self.assertEqual('build', by_id['cheat']['group'], engine)
            self.assertIn('localization', by_id, engine)
            self.assertEqual(
                ['auto', 'none', 'hymt3'],
                [choice['value'] for choice in by_id['localization']['choices']], engine)
            self.assertIn('target_lang', by_id, engine)
            self.assertEqual({'localization': 'hymt3'}, by_id['target_lang']['requires'], engine)

        nwjs = {option['id']: option
                for option in self.studio_options.build_options({'engine': 'nwjs'})}
        self.assertIn('cheat', nwjs)
        self.assertNotIn('localization', nwjs)
        self.assertFalse(self.studio_options.translation_capable({'engine': 'nwjs'}))
        windows = {option['id'] for option in
                   self.studio_options.build_options({'engine': 'windows'})}
        self.assertNotIn('cheat', windows)
        self.assertNotIn('localization', windows)
        self.assertFalse(self.studio_options.translation_capable({'engine': 'windows'}))
        qlie = {option['id'] for option in
                self.studio_options.build_options({'engine': 'crysirror', 'qlie': True})}
        self.assertNotIn('cheat', qlie)
        self.assertIn('localization', qlie)

        fixture = self.tmp / 'rgss-inspect'
        (fixture / 'Data').mkdir(parents=True)
        (fixture / 'Game.ini').write_bytes(
            b'[Game]\r\nLibrary=System\\RGSS301.dll\r\n')
        (fixture / 'Game.rgss3a').write_bytes(
            b'RGSSAD\x03\x00\x00\x00' + bytes(32))
        payload = self.module.studio_inspect(str(fixture))
        self.assertEqual(1, payload['contract'])
        self.assertEqual('rgss3', payload['engine'])
        ids_set = {option['id'] for option in payload['options']}
        self.assertTrue({'cheat', 'localization', 'target_lang'} <= ids_set)


if __name__ == '__main__':
    unittest.main()
