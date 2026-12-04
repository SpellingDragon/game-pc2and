"""02.2/02.3 RPG Maker text extraction and write-back on staged assets.

The staged ``data/*.json`` copy is what gets translated; the game directory is
only ever read, so every test re-checks its hash after a write-back.

02.5 adds the two wiring anchors of ``pc2android.localize_webview_assets``
(its name set is frozen by closure.tsv; renaming one reopens the leaf).
"""
import contextlib
import io
import json
import os
import shutil
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / 'skills' / 'pc2android' / 'scripts'
for entry in (ROOT, SCRIPTS):
    if str(entry) not in sys.path:
        sys.path.insert(0, str(entry))

import localization_core
import rpgm_localization
from localization import LocalizationCatalog
from tests import fixtures_rpgm
from tests.test_studio_options_symptom import pc2android, write_xlsx

TOTAL_UNITS = sum(len(units) for units in fixtures_rpgm.EXPECTED_UNITS.values())


class TestRpgmLocalization(unittest.TestCase):

    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix='p2a-rpgm-'))
        self.addCleanup(shutil.rmtree, self.tmp, True)
        self.game = fixtures_rpgm.write_assets(self.tmp / 'game')
        self.game_hash = fixtures_rpgm.hash_tree(self.game)
        self.assets = fixtures_rpgm.write_assets(self.tmp / 'assets')

    def catalog(self, mapping):
        return LocalizationCatalog.from_exact_map(mapping, 'rpgm')

    def map_document(self):
        return json.loads((self.assets / 'data' / 'Map001.json').read_text(encoding='utf-8'))

    def test_extract_covers_all_text_commands(self):
        scripts = rpgm_localization.extract_texts(self.assets)
        self.assertEqual(fixtures_rpgm.EXPECTED_UNITS, scripts)
        self.assertEqual(TOTAL_UNITS, sum(len(units) for units in scripts.values()))

    def test_extract_rejects_missing_data_dir(self):
        bare = self.tmp / 'bare'
        bare.mkdir()
        with self.assertRaises(FileNotFoundError):
            rpgm_localization.extract_texts(bare)
        with self.assertRaises(FileNotFoundError):
            rpgm_localization.apply_translations(bare, self.catalog({}))

    def test_extract_preserves_escape_codes(self):
        marked = '\\C[1]ハルカ\\C[0]\n二行目'
        scripted = '\\P[1]は\\N[2]から\\I[3]を\\{受け取り\\}、\\V[4]を得た。'
        units = rpgm_localization.extract_texts(self.assets)['data/Map001.json']
        self.assertIn(marked, units)
        self.assertIn(scripted, units)
        self.assertIn('%1にダメージ', rpgm_localization.extract_texts(self.assets)['data/Skills.json'])
        masked, tokens = rpgm_localization.protect_escapes(marked)
        self.assertNotIn('\\C[', masked)
        self.assertEqual(['\\C[', '\\C['], tokens)
        self.assertEqual(marked, rpgm_localization.restore_escapes(masked, tokens))
        self.assertEqual('no tokens here', rpgm_localization.restore_escapes('no tokens here', tokens))
        # 官方控制码全表：MV/MZ 共有 16 个 + MZ 独有 3 个 + 技能/物品消息占位 %1。
        self.assertEqual(
            ('\\V[', '\\N[', '\\P[', '\\G', '\\C[', '\\I[', '\\{', '\\}', '\\\\',
             '\\$', '\\.', '\\|', '\\!', '\\>', '\\<', '\\^',
             '\\PX[', '\\PY[', '\\FS[', '%1'),
            rpgm_localization.ESCAPE_TOKENS)
        for code in rpgm_localization.ESCAPE_TOKENS:
            masked_code, code_tokens = rpgm_localization.protect_escapes(f'前{code}後')
            self.assertEqual([code], code_tokens, code)
            self.assertEqual(f'前{code}後',
                             rpgm_localization.restore_escapes(masked_code, code_tokens), code)
        # 小写变体与 \% 不是官方控制码，保持为普通文本。
        for variant in ('\\c[', '\\n[', '\\v[', '\\%'):
            _, variant_tokens = rpgm_localization.protect_escapes(f'前{variant}後')
            self.assertEqual([], variant_tokens, variant)
        # 抽取与回写之后，大写控制码逐字不变。
        rpgm_localization.apply_translations(self.assets, self.catalog(fixtures_rpgm.FULL_CATALOG))
        after = self.map_document()['events'][0]['pages'][0]['list']
        self.assertEqual('\\C[1]遥\\C[0]\n第二行', after[2]['parameters'][0])
        self.assertEqual('\\P[1]从\\N[2]处\\{收下\\}\\I[3]，获得\\V[4]。', after[7]['parameters'][0])

    def test_rpgm_line_count_mismatch_falls_back_to_source(self):
        source = '\\C[1]ハルカ\\C[0]\n二行目'
        report = rpgm_localization.apply_translations(self.assets, self.catalog({source: '一行だけ'}))
        document = self.map_document()
        self.assertEqual(source, document['events'][0]['pages'][0]['list'][2]['parameters'][0])
        self.assertEqual(0, report['matched'])
        self.assertEqual(report['scripts_total'], report['unmatched'])
        self.assertEqual(['rpgm line-count mismatch: data/Map001.json#1'], report['remediations'])
        self.assertEqual(self.game_hash, fixtures_rpgm.hash_tree(self.game))

    def test_apply_keeps_command_structure(self):
        before = self.map_document()
        before_list = before['events'][0]['pages'][0]['list']
        codes_before = fixtures_rpgm.command_codes(before)
        report = rpgm_localization.apply_translations(self.assets, self.catalog(fixtures_rpgm.FULL_CATALOG))
        after = self.map_document()
        after_list = after['events'][0]['pages'][0]['list']
        self.assertEqual(codes_before, fixtures_rpgm.command_codes(after))
        self.assertEqual(len(before_list), len(after_list))
        self.assertEqual(list(before), list(after))
        self.assertEqual(list(before_list[0]), list(after_list[0]))
        self.assertEqual('你好', after_list[1]['parameters'][0])
        self.assertEqual('\\C[1]遥\\C[0]\n第二行', after_list[2]['parameters'][0])
        self.assertEqual(['是', '否'], after_list[3]['parameters'][0])
        self.assertEqual('console.log("こんにちは");', after_list[4]['parameters'][0])
        self.assertEqual('コメント', after_list[5]['parameters'][0])
        self.assertEqual('滚动', after_list[6]['parameters'][0])
        self.assertEqual('\\P[1]从\\N[2]处\\{收下\\}\\I[3]，获得\\V[4]。', after_list[7]['parameters'][0])
        self.assertIsNone(localization_core.validate_report(report))
        self.assertEqual('rpgm', report['engine'])
        self.assertEqual(TOTAL_UNITS, report['scripts_total'])
        self.assertEqual(TOTAL_UNITS, report['matched'])
        self.assertEqual(0, report['unmatched'])
        self.assertEqual(1, report['multiline'])
        self.assertEqual('utf-8', report['encoding'])
        self.assertTrue(report['original_unchanged'])
        self.assertEqual(str((self.assets / 'data').resolve()), report['override_path'])
        self.assertEqual(self.game_hash, fixtures_rpgm.hash_tree(self.game))

    def test_apply_translates_database_records(self):
        rpgm_localization.apply_translations(self.assets, self.catalog(fixtures_rpgm.FULL_CATALOG))
        actors = json.loads((self.assets / 'data' / 'Actors.json').read_text(encoding='utf-8'))
        self.assertEqual('遥', actors[0]['name'])
        self.assertEqual('ハル', actors[0]['nickname'])
        self.assertEqual('プロフィール', actors[0]['profile'])
        skills = json.loads((self.assets / 'data' / 'Skills.json').read_text(encoding='utf-8'))
        self.assertEqual('斩', skills[0]['name'])
        self.assertEqual('说明', skills[0]['description'])
        self.assertEqual('消耗MP', skills[0]['message1'])
        self.assertEqual('对%1造成伤害', skills[0]['message2'])
        states = json.loads((self.assets / 'data' / 'States.json').read_text(encoding='utf-8'))
        self.assertEqual(['中毒', '毒一', '毒二', '毒三', '毒四'],
                         [states[0][field] for field in ('name', 'message1', 'message2', 'message3', 'message4')])
        map_infos = json.loads((self.assets / 'data' / 'MapInfos.json').read_text(encoding='utf-8'))
        self.assertEqual('村', map_infos[0]['name'])

    def test_apply_is_idempotent_on_staged_assets(self):
        catalog = self.catalog(fixtures_rpgm.FULL_CATALOG)
        rpgm_localization.apply_translations(self.assets, catalog)
        snapshot = {path.name: path.read_bytes()
                    for path in sorted((self.assets / 'data').glob('*.json'))}
        rpgm_localization.apply_translations(self.assets, catalog)
        after = {path.name: path.read_bytes()
                 for path in sorted((self.assets / 'data').glob('*.json'))}
        self.assertEqual(snapshot, after)

    def test_apply_keeps_the_original_json_indentation(self):
        path = self.assets / 'data' / 'CommonEvents.json'
        path.write_text(json.dumps(fixtures_rpgm.COMMON_EVENTS, ensure_ascii=False, indent=2),
                        encoding='utf-8')
        rpgm_localization.apply_translations(self.assets, self.catalog({'共通イベント': '公共事件'}))
        text = path.read_text(encoding='utf-8')
        self.assertIn('\n  {\n    "id": 1', text)
        self.assertIn('公共事件', text)

    def test_apply_matches_a_catalog_built_from_protected_rows(self):
        masked, tokens = rpgm_localization.protect_escapes('%1にダメージ')
        catalog = self.catalog({masked: '对\ue0000\ue001造成伤害'})
        report = rpgm_localization.apply_translations(self.assets, catalog)
        skills = json.loads((self.assets / 'data' / 'Skills.json').read_text(encoding='utf-8'))
        self.assertEqual('对%1造成伤害', skills[0]['message2'])
        self.assertEqual(1, report['matched'])
        self.assertEqual(TOTAL_UNITS - 1, report['unmatched'])
        self.assertEqual(['%1'], tokens)

    # 02.5: wiring of pc2android.localize_webview_assets ----------------------

    def wired(self, source, *extra):
        """Load the CLI module with a temporary home and parse flags for ``source``."""
        home = self.tmp / 'home'
        home.mkdir(exist_ok=True)
        environment = mock.patch.dict(os.environ, {'PC2ANDROID_HOME': str(home)})
        environment.start()
        self.addCleanup(environment.stop)
        module = pc2android()
        argv = ['--source', str(source), '--name', 'x', '--application-id', 'com.example.x',
                '--dry-run', '--hymt3-cache', str(home / 'cache.json'), *extra]
        with contextlib.redirect_stdout(io.StringIO()):
            args = module.parse_args(argv)
        return module, args

    def forbid_model_work(self, module):
        chain = mock.patch.object(module.hymt3_settings, 'ensure_model_chain',
                                  side_effect=AssertionError('no model download in this test'))
        server = mock.patch.object(module, 'start_hymt3_server',
                                   side_effect=AssertionError('no model server in this test'))
        return chain, server

    def test_localize_webview_requires_staged_assets(self):
        # The write-back target is the staged ``data`` directory and nothing else:
        # when it is absent the run fails by name instead of falling back to the
        # game directory, and neither the game nor the missing path is touched.
        module, hymt3 = self.wired(self.game, '--localization-source', 'hymt3')
        with_workbook = fixtures_rpgm.write_assets(self.tmp / 'game_with_workbook')
        write_xlsx(with_workbook / '文本对照.xlsx', [('こんにちは', '你好'), ('ハルカ', '遥')])
        workbook_hash = fixtures_rpgm.hash_tree(with_workbook)
        _, workbook = self.wired(with_workbook, '--localization-source', 'workbook')
        chain, server = self.forbid_model_work(module)
        for label, args, source, before in (
            ('hymt3', hymt3, self.game, self.game_hash),
            ('workbook', workbook, with_workbook, workbook_hash),
        ):
            absent = self.tmp / f'absent-{label}'
            no_data = self.tmp / f'no-data-{label}'
            no_data.mkdir()
            (no_data / 'index.html').write_text('<html></html>', encoding='utf-8')
            for staged in (absent, no_data):
                with self.subTest(route=label, staged=staged.name):
                    with chain as chain_mock, server as server_mock, \
                            contextlib.redirect_stdout(io.StringIO()):
                        with self.assertRaises(FileNotFoundError) as caught:
                            module.localize_webview_assets(staged, args)
                    chain_mock.assert_not_called()
                    server_mock.assert_not_called()
                    self.assertEqual(f'RPG Maker data directory not found: {(staged / "data").resolve()}',
                                     str(caught.exception))
                    self.assertEqual(before, fixtures_rpgm.hash_tree(source))
            self.assertFalse(absent.exists())
            self.assertEqual(['index.html'], sorted(path.name for path in no_data.iterdir()))
        # 对照表路线的落点：只写暂存资产，原游戏目录哈希不变。
        assets = shutil.copytree(with_workbook, self.tmp / 'staged-workbook')
        with contextlib.redirect_stdout(io.StringIO()):
            report = module.localize_webview_assets(assets, workbook)
        self.assertEqual('workbook', report['route'])
        self.assertEqual(str((assets / 'data').resolve()), report['localization']['override_path'])
        self.assertTrue(report['localization']['original_unchanged'])
        self.assertEqual('你好', json.loads((assets / 'data' / 'Map001.json').read_text(encoding='utf-8'))
                         ['events'][0]['pages'][0]['list'][1]['parameters'][0])
        self.assertEqual(workbook_hash, fixtures_rpgm.hash_tree(with_workbook))

    def test_localize_webview_skips_when_localization_none(self):
        # A shipped workbook does not change the meaning of ``none``: nothing is
        # discovered, extracted, translated or injected, and the staged tree and
        # the game directory stay byte identical.
        with_workbook = fixtures_rpgm.write_assets(self.tmp / 'game_with_workbook')
        write_xlsx(with_workbook / '文本对照.xlsx', [('こんにちは', '你好'), ('ハルカ', '遥')])
        workbook_hash = fixtures_rpgm.hash_tree(with_workbook)
        assets = shutil.copytree(with_workbook, self.tmp / 'assets-none')
        staged_hash = fixtures_rpgm.hash_tree(assets)
        module, args = self.wired(with_workbook, '--localization-source', 'none')
        chain, server = self.forbid_model_work(module)
        forbidden = (
            mock.patch.object(module.workbook_template, 'find_workbook',
                              side_effect=AssertionError('none must not look for a workbook')),
            mock.patch.object(module.rpgm_localization, 'extract_texts',
                              side_effect=AssertionError('none must not extract text')),
            mock.patch.object(module, 'run_hymt3_translation',
                              side_effect=AssertionError('none must not translate')),
            mock.patch.object(module.font_fallback, 'ensure_glyph_coverage',
                              side_effect=AssertionError('none must not inject a font')),
        )
        with contextlib.ExitStack() as stack:
            mocks = [stack.enter_context(patcher) for patcher in (chain, server, *forbidden)]
            for _ in range(2):
                with contextlib.redirect_stdout(io.StringIO()):
                    report = module.localize_webview_assets(assets, args)
                self.assertEqual(
                    {'engine': 'rmmv', 'route': 'none', 'workbook': None, 'localization': None,
                     'font': None, 'translated_text': ''}, report)
            for never in mocks:
                never.assert_not_called()
        self.assertEqual(staged_hash, fixtures_rpgm.hash_tree(assets))
        self.assertEqual(workbook_hash, fixtures_rpgm.hash_tree(with_workbook))
        # 引擎不在 rmmv/rmmz 时同样不翻译，即使请求的是 hymt3。
        _, hymt3 = self.wired(with_workbook, '--localization-source', 'hymt3')
        with contextlib.redirect_stdout(io.StringIO()):
            report = module.localize_webview_assets(assets, hymt3, info={'engine': 'nwjs'})
        self.assertEqual(('nwjs', 'none'), (report['engine'], report['route']))
        self.assertIsNone(report['localization'])
        self.assertEqual(staged_hash, fixtures_rpgm.hash_tree(assets))

    # 02.8 -----------------------------------------------------------------

    def map_text(self, assets):
        document = json.loads((assets / 'data' / 'Map001.json').read_text(encoding='utf-8'))
        return document['events'][0]['pages'][0]['list'][1]['parameters'][0]

    def hymt3_run(self, module, translations):
        return mock.patch.object(
            module, 'run_hymt3_translation',
            return_value={'translations': translations, 'cache': None, 'workers': 1,
                          'target_language': 'zh-Hans', 'model': None})

    def no_font_download(self, module):
        return mock.patch.object(
            module.font_fallback, 'ensure_glyph_coverage',
            return_value={'covered': True, 'injected': False})

    def test_plan_route_matches_execution_route(self):
        # One decision feeds the plan and the real run: a shipped workbook plus
        # an explicit hymt3 request goes to the model, not to the workbook.
        with_workbook = fixtures_rpgm.write_assets(self.tmp / 'game_route')
        write_xlsx(with_workbook / '文本对照.xlsx', [('こんにちは', '你好')])
        before = fixtures_rpgm.hash_tree(with_workbook)
        module, args = self.wired(with_workbook, '--localization-source', 'hymt3')
        plan = module.plan_localization(with_workbook, args)
        self.assertEqual('hymt3', plan['route'])
        staged = shutil.copytree(with_workbook, self.tmp / 'assets_route')
        with self.hymt3_run(module, {'こんにちは': '模型译文'}) as run, self.no_font_download(module):
            with contextlib.redirect_stdout(io.StringIO()):
                report = module.localize_webview_assets(staged, args)
        run.assert_called_once()
        self.assertEqual('hymt3', report['route'])
        self.assertEqual('模型译文', self.map_text(staged))
        self.assertEqual(before, fixtures_rpgm.hash_tree(with_workbook))
        # The pipeline hands the same plan in; the route does not change.
        with self.hymt3_run(module, {'こんにちは': '模型译文'}) as run, self.no_font_download(module):
            with contextlib.redirect_stdout(io.StringIO()):
                again = module.localize_webview_assets(
                    staged, args, info={'engine': 'rmmv', 'plan': plan})
        run.assert_called_once()
        self.assertEqual('hymt3', again['route'])
        # Under auto the same shipped workbook is used as-is; the model never runs.
        staged_auto = shutil.copytree(with_workbook, self.tmp / 'assets_auto')
        _, auto = self.wired(with_workbook)
        with self.hymt3_run(module, {}) as run:
            with contextlib.redirect_stdout(io.StringIO()):
                report = module.localize_webview_assets(staged_auto, auto)
        run.assert_not_called()
        self.assertEqual(('workbook', '你好'), (report['route'], self.map_text(staged_auto)))

    def test_blank_workbook_translations_keep_source_text(self):
        # The exported template shape (source filled, target empty) must never
        # blank the staged text: an empty target means "not translated yet".
        with_blank = fixtures_rpgm.write_assets(self.tmp / 'game_blank')
        write_xlsx(with_blank / '文本对照.xlsx', [('こんにちは', '你好'), ('ハルカ', ''), ('薬', '   ')])
        before = fixtures_rpgm.hash_tree(with_blank)
        module, args = self.wired(with_blank, '--localization-source', 'workbook')
        staged = shutil.copytree(with_blank, self.tmp / 'assets_blank')
        stream = io.StringIO()
        with contextlib.redirect_stdout(stream):
            report = module.localize_webview_assets(staged, args)
        self.assertEqual('workbook', report['route'])
        self.assertEqual(1, report['workbook']['entries'])
        self.assertEqual(1, report['localization']['matched'])
        self.assertIn('workbook blank translations skipped: 2', stream.getvalue())
        self.assertEqual('你好', self.map_text(staged))
        actors = json.loads((staged / 'data' / 'Actors.json').read_text(encoding='utf-8'))
        self.assertEqual('ハルカ', actors[0]['name'])
        items = json.loads((staged / 'data' / 'Items.json').read_text(encoding='utf-8'))
        self.assertEqual('薬', items[0]['name'])
        self.assertEqual(before, fixtures_rpgm.hash_tree(with_blank))

    def test_dry_run_reports_real_extraction_count(self):
        # Without a workbook the model translates what the game says, so the
        # dry-run report counts the extracted units rather than zero, and the
        # real run hands the model that same number of rows.
        module, args = self.wired(self.game, '--localization-source', 'hymt3')
        before = fixtures_rpgm.hash_tree(self.game)
        plan = module.plan_localization(self.game, args)
        self.assertEqual('hymt3', plan['route'])
        expected = len(module.workbook_template.rows_from_scripts(
            rpgm_localization.extract_texts(self.assets)))
        self.assertGreater(expected, 0)
        self.assertEqual(expected, len(plan['rows']))
        self.assertEqual(expected, len(set(plan['rows'])))
        stream = io.StringIO()
        with contextlib.redirect_stdout(stream):
            gated = module.gate_dry_run_localization(args, plan)
        self.assertTrue(gated)
        self.assertIn(f'将翻译 {expected} 条', stream.getvalue())
        self.assertNotIn('将翻译 0 条', stream.getvalue())
        self.assertEqual(before, fixtures_rpgm.hash_tree(self.game))
        with self.hymt3_run(module, {}) as run, self.no_font_download(module):
            with contextlib.redirect_stdout(io.StringIO()):
                module.localize_webview_assets(self.assets, args)
        self.assertEqual(expected, len(run.call_args.args[1]))


if __name__ == '__main__':
    unittest.main()
