"""01-defaults 01.4/01.6：目标语言默认值、dry-run 门与 hymt3 引擎范围。

`PC2ANDROID_HOME` 指到临时目录，既不读也不写真实的 `~/.pc2android`；所有
`parse_args` 调用都带 `--dry-run`，解析阶段不会去装工具链。dry-run 门的三条禁令
（下载模型、启动服务、准备目录）用会抛错的替身钉住：门只要漏调一次，用例立刻红。
测试名按 closure.tsv 冻结，改名 = 重开叶。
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

import qlie_localization  # noqa: E402
from localization import LocalizationCatalog  # noqa: E402
from tests import fixtures_rpgm  # noqa: E402
from tests.test_studio_options_symptom import make_qlie_game, pc2android, write_xlsx  # noqa: E402

WORKBOOK = '文本对照.xlsx'
WORKBOOK_ROWS = [('こんにちは', '你好'), ('ハルカ', '遥')]


class TestLocalizationDefaults(unittest.TestCase):

    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix='p2a-defaults-'))
        self.addCleanup(shutil.rmtree, self.tmp, True)
        self.home = self.tmp / 'home'
        self.home.mkdir()
        environment = mock.patch.dict(os.environ, {'PC2ANDROID_HOME': str(self.home)})
        environment.start()
        self.addCleanup(environment.stop)
        self.module = pc2android()

    def argv(self, game, *extra):
        return ['--source', str(game), '--name', 'x', '--application-id', 'com.example.x', *extra]

    def rpgm_game(self, name, workbook=False):
        game = fixtures_rpgm.write_assets(self.tmp / name)
        if workbook:
            write_xlsx(game / WORKBOOK, WORKBOOK_ROWS)
        return game

    def parse(self, game, *extra):
        stream = io.StringIO()
        with contextlib.redirect_stdout(stream):
            return self.module.parse_args(self.argv(game, '--dry-run', *extra))

    # 01.4 -----------------------------------------------------------------

    def test_invalid_target_language_rejected(self):
        game = self.rpgm_game('game')
        # en 是提示词层的已知语言，但 CLI 首版只提供 zh-Hans，同样拒绝；
        # 大小写与连字符变体、空串、未知语言一律拒绝。
        for value in ('en', 'zh-Hant', 'zh', 'zh-hans', 'ZH-HANS', 'ja', 'klingon', ''):
            with self.subTest(target_language=value):
                stderr = io.StringIO()
                with contextlib.redirect_stderr(stderr), contextlib.redirect_stdout(io.StringIO()):
                    with self.assertRaises(SystemExit) as caught:
                        self.module.parse_args(self.argv(game, '--dry-run', '--target-language', value))
                self.assertEqual(2, caught.exception.code)
                self.assertIn('--target-language', stderr.getvalue())
                self.assertIn('zh-Hans', stderr.getvalue())
        self.assertEqual([], sorted(path.name for path in self.home.iterdir()))

    def test_default_target_language_is_zh_hans(self):
        game = self.rpgm_game('game')
        for extra in ((), ('--localization-source', 'hymt3'), ('--target-language', 'zh-Hans')):
            with self.subTest(flags=extra):
                args = self.parse(game, *extra)
                self.assertEqual('zh-Hans', args.target_language)
                self.assertEqual('zh-Hans', args.hymt3_settings['target_language'])
        # 重复解析结果一致；上一次被拒绝的解析不留任何残留。
        first = vars(self.parse(game))
        with self.assertRaises(SystemExit):
            with contextlib.redirect_stderr(io.StringIO()), contextlib.redirect_stdout(io.StringIO()):
                self.module.parse_args(self.argv(game, '--dry-run', '--target-language', 'klingon'))
        second = vars(self.parse(game))
        self.assertEqual(first, second)
        self.assertEqual('zh-Hans', second['target_language'])
        # 解析阶段不写盘：home 下没有任何产物。
        self.assertEqual([], sorted(path.name for path in self.home.iterdir()))

    # 01.6 -----------------------------------------------------------------

    def _forbid_model_work(self):
        """三条禁令的替身：dry-run 下谁被调用谁抛错。"""
        hymt3_settings = self.module.hymt3_settings
        return (
            mock.patch.object(hymt3_settings, 'ensure_model_chain',
                              side_effect=AssertionError('dry-run must not download the model')),
            mock.patch.object(self.module, 'start_hymt3_server',
                              side_effect=AssertionError('dry-run must not start the model server')),
            mock.patch.object(self.module, 'prepare_hymt3_catalog',
                              side_effect=AssertionError('dry-run must not translate')),
        )

    def test_dry_run_never_translates_or_downloads(self):
        module = self.module
        game = self.rpgm_game('game')
        out = self.tmp / 'out'
        args = module.parse_args(self.argv(
            game, '--out', str(out), '--dry-run', '--localization-source', 'hymt3'))
        plan = module.plan_localization(game, args)
        self.assertEqual('hymt3', plan['route'])
        before = fixtures_rpgm.hash_tree(game)
        chain, server, catalog = self._forbid_model_work()
        localize = mock.patch.object(
            module, 'localize_webview_assets',
            side_effect=AssertionError('dry-run must not write the staged assets'))
        staged_write = mock.patch.object(module, 'write_project')
        gate_stream = io.StringIO()
        pipeline_stream = io.StringIO()
        with chain as chain_mock, server as server_mock, catalog as catalog_mock, \
                localize as localize_mock, staged_write:
            with contextlib.redirect_stdout(gate_stream):
                gated = module.gate_dry_run_localization(args, plan)
            # 真实流水线：暂存之后由同一道门决定是否翻译。write_project 只生成
            # Android 工程脚手架（图标需要 Pillow），与翻译无关，故替身为空操作。
            with contextlib.redirect_stdout(pipeline_stream):
                module.run_pipeline(args)
        self.assertTrue(gated)
        for forbidden in (chain_mock, server_mock, catalog_mock, localize_mock):
            forbidden.assert_not_called()
        self.assertEqual(1, gate_stream.getvalue().count('将翻译'))
        self.assertIn('目标语言 zh-Hans', gate_stream.getvalue())
        output = pipeline_stream.getvalue()
        self.assertEqual(1, output.count('将翻译'))
        self.assertIn('目标语言 zh-Hans', output)
        self.assertIn('Dry run complete. Staged project:', output)
        staged = out / '.android-port-work' / 'app' / 'src' / 'main' / 'assets'
        for name in fixtures_rpgm.DATA_FILES:
            self.assertEqual((game / 'data' / name).read_bytes(),
                             (staged / 'data' / name).read_bytes(), name)
        self.assertFalse((staged / 'css').exists())
        self.assertEqual(before, fixtures_rpgm.hash_tree(game))
        self.assertEqual([], sorted(path.name for path in self.home.iterdir()))

    def test_hymt3_on_unsupported_engine_rejected(self):
        module = self.module
        self.assertEqual('rpgm', module.ensure_hymt3_engine_supported('rmmv'))
        self.assertEqual('rpgm', module.ensure_hymt3_engine_supported('rmmz'))
        self.assertEqual('rgss1', module.ensure_hymt3_engine_supported('rgss1'))
        self.assertEqual('rgss2', module.ensure_hymt3_engine_supported('rgss2'))
        self.assertEqual('rgss3', module.ensure_hymt3_engine_supported('rgss3'))
        self.assertEqual('godot', module.ensure_hymt3_engine_supported('godot'))
        self.assertEqual('qlie', module.ensure_hymt3_engine_supported('crysirror', qlie=True))
        for t3 in ('reallive', 'malie', 'siglus'):
            self.assertEqual(
                t3,
                module.ensure_hymt3_engine_supported('crysirror', localization_engine=t3),
            )
        for engine, qlie in (('crysirror', False), ('nwjs', False), ('electron', False),
                             ('windows', False), ('unknown', False), (None, False)):
            with self.subTest(engine=engine):
                with self.assertRaises(module.LocalizationEngineError) as caught:
                    module.ensure_hymt3_engine_supported(engine, qlie)
                self.assertIn('hymt3', str(caught.exception))
                self.assertIn(str(engine), str(caught.exception))
        # 经 plan_localization 的真实入口：只有 hymt3 路线受限，其他路线不受影响。
        qlie = self.tmp / 'qlie'
        make_qlie_game(qlie)
        self.assertEqual('hymt3', module.plan_localization(qlie, self.parse(qlie, '--localization-source', 'hymt3'))['route'])
        rpgm = self.rpgm_game('rpgm')
        self.assertEqual('hymt3', module.plan_localization(rpgm, self.parse(rpgm, '--localization-source', 'hymt3'))['route'])
        godot_game = self.tmp / 'godot_game'
        godot_game.mkdir()
        (godot_game / 'project.godot').write_text(
            'config_version=5\n[application]\nconfig/name="Demo"\n', encoding='utf-8')
        (godot_game / 'main.gd').write_text(
            'extends Node\nfunc _ready():\n\tprint(tr("こんにちは"))\n', encoding='utf-8')
        self.assertEqual(
            'hymt3',
            module.plan_localization(
                godot_game,
                self.parse(godot_game, '--engine', 'godot', '--localization-source', 'hymt3'),
            )['route'],
        )
        nwjs = self.tmp / 'nwjs'
        nwjs.mkdir()
        (nwjs / 'package.json').write_text('{}', encoding='utf-8')
        (nwjs / 'index.html').write_text('<html></html>', encoding='utf-8')
        from tests import fixtures_krkr
        kirikiri = self.tmp / 'kirikiri'
        kirikiri.mkdir()
        fixtures_krkr.build(kirikiri)
        self.assertEqual('crysirror', module.detect_engine(kirikiri))
        self.assertEqual('hymt3', module.plan_localization(
            kirikiri, self.parse(kirikiri, '--localization-source', 'hymt3'))['route'])
        for game, engine in ((nwjs, 'nwjs'),):
            args = self.parse(game, '--localization-source', 'hymt3')
            self.assertEqual(engine, module.detect_engine(game))
            with self.subTest(game=engine):
                with self.assertRaises(module.LocalizationEngineError) as caught:
                    module.plan_localization(game, args)
                self.assertIn(engine, str(caught.exception))
        electron_args = self.parse(nwjs, '--engine', 'electron', '--localization-source', 'hymt3')
        with self.assertRaises(module.LocalizationEngineError) as caught:
            module.plan_localization(nwjs, electron_args)
        self.assertIn('electron', str(caught.exception))
        for source in ('auto', 'none'):
            self.assertEqual('none', module.plan_localization(
                nwjs, self.parse(nwjs, '--localization-source', source))['route'])
        # 显式 workbook 而无表：具名拒绝，不再静默当成不翻（与 --help 的
        # “workbook=require a workbook”一致）。
        with self.assertRaises(RuntimeError) as caught:
            module.plan_localization(nwjs, self.parse(nwjs, '--localization-source', 'workbook'))
        self.assertIn('--localization-source workbook requires', str(caught.exception))

    def test_dry_run_reports_would_translate_count(self):
        module = self.module
        with_workbook = self.rpgm_game('with', workbook=True)
        workbook = with_workbook / WORKBOOK
        entries = len(WORKBOOK_ROWS)

        def report(args, plan):
            stream = io.StringIO()
            with contextlib.redirect_stdout(stream):
                gated = module.gate_dry_run_localization(args, plan)
            return gated, stream.getvalue()

        # hymt3 路线：QLIE 的原文行由引擎适配器从剧本抽取（不再依赖对照表），
        # dry-run 报告的条数就是实跑要翻译的行数。
        qlie = self.tmp / 'qlie'
        make_qlie_game(qlie)
        write_xlsx(qlie / WORKBOOK, WORKBOOK_ROWS)
        hymt3 = self.parse(qlie, '--localization-source', 'hymt3')
        plan = module.plan_localization(qlie, hymt3)
        self.assertEqual('hymt3', plan['route'])
        extracted = [text for texts in qlie_localization.extract_texts(qlie).values()
                     for text in texts]
        self.assertEqual(extracted, plan['rows'])
        gated, output = report(hymt3, plan)
        self.assertTrue(gated)
        self.assertIn(f'将翻译 {len(extracted)} 条', output)
        self.assertNotIn('将使用对照表', output)
        # 重复执行报告一致。
        self.assertEqual((gated, output), report(hymt3, plan))
        # 对照表路线：报告将使用的对照表路径与条目数。
        for source in ('auto', 'workbook'):
            args = self.parse(with_workbook, '--localization-source', source)
            plan = module.plan_localization(with_workbook, args)
            self.assertEqual('workbook', plan['route'])
            gated, output = report(args, plan)
            self.assertTrue(gated)
            self.assertIn(f'将使用对照表 {workbook}（{entries} 条）', output)
            self.assertNotIn('将翻译', output)
            self.assertEqual((gated, output), report(args, plan))
        # 不带 dry-run 时门放行，且不打印任何报告。
        args = self.parse(with_workbook, '--localization-source', 'hymt3')
        args.dry_run = False
        gated, output = report(args, module.plan_localization(with_workbook, args))
        self.assertFalse(gated)
        self.assertEqual('', output)
        self.assertEqual([], sorted(path.name for path in self.home.iterdir()))

    # 01.10 -----------------------------------------------------------------

    def write_config(self, hymt3):
        (self.home / 'config.json').write_text(
            json.dumps({'hymt3': hymt3}, ensure_ascii=False), encoding='utf-8')

    def fake_model(self):
        model = self.tmp / 'model.gguf'
        model.write_bytes(b'ggml')
        return lambda destination, sources: model

    def test_config_target_language_is_honoured(self):
        module = self.module
        game = self.rpgm_game('game')
        args = self.parse(game, '--localization-source', 'hymt3')
        # No config: the default is written back for direct readers.
        self.assertEqual('zh-Hans', args.target_language)
        with contextlib.redirect_stdout(io.StringIO()):
            first = module.run_hymt3_translation(
                game, ['こんにちは'], args, translator=lambda text: '你好',
                downloader=self.fake_model(), probe=lambda workers: float(workers))
        self.assertEqual('zh-Hans', first['target_language'])
        self.assertEqual({'こんにちは': '你好'}, first['translations'])
        # A config written after parsing is honoured by the run-time re-resolve,
        # although the parse-time value was already written back onto args.
        self.write_config({'target_language': 'en'})
        with contextlib.redirect_stdout(io.StringIO()):
            second = module.run_hymt3_translation(
                game, ['ありがとう'], args, translator=lambda text: 'Hello',
                downloader=self.fake_model(), probe=lambda workers: float(workers))
        self.assertEqual('en', second['target_language'])
        self.assertEqual({'ありがとう': 'Hello'}, second['translations'])
        # A fresh parse picks the config value up as well.
        parsed = self.parse(game)
        self.assertEqual('en', parsed.target_language)
        self.assertEqual('en', parsed.hymt3_settings['target_language'])

    def test_config_unknown_target_language_rejected(self):
        module = self.module
        game = self.rpgm_game('game')
        self.write_config({'target_language': 'klingon'})
        args = self.parse(game, '--localization-source', 'hymt3')
        chain = mock.patch.object(module.hymt3_settings, 'ensure_model_chain',
                                  side_effect=AssertionError('must not download'))
        server = mock.patch.object(module, 'start_hymt3_server',
                                   side_effect=AssertionError('must not start a server'))
        # The run layer rejects it by name before any model work.
        with chain as chain_mock, server as server_mock:
            with contextlib.redirect_stdout(io.StringIO()):
                with self.assertRaises(ValueError) as caught:
                    module.run_hymt3_translation(
                        game, ['こんにちは'], args, downloader=self.fake_model())
        self.assertIn('unsupported HYMT3 target language', str(caught.exception))
        self.assertIn('klingon', str(caught.exception))
        chain_mock.assert_not_called()
        server_mock.assert_not_called()
        # The dry-run gate rejects it too, so a bad config never passes silently.
        plan = module.plan_localization(game, args)
        with contextlib.redirect_stdout(io.StringIO()):
            with self.assertRaises(ValueError) as caught:
                module.gate_dry_run_localization(args, plan)
        self.assertIn('klingon', str(caught.exception))
        # An explicit flag still wins, so the user can override the config.
        self.assertEqual('zh-Hans', self.parse(game, '--target-language', 'zh-Hans').target_language)

    def test_config_server_is_used_by_hymt3_run(self):
        module = self.module
        game = self.rpgm_game('game')
        self.write_config({'server': 'http://127.0.0.1:18099'})
        args = self.parse(game, '--localization-source', 'hymt3')
        seen = []

        def tuned(probe, baseline):
            probe(baseline)
            raise RuntimeError('stop before the main pass')

        with mock.patch.object(module, 'start_hymt3_server',
                               side_effect=AssertionError('the config server must be used')) as start, \
                mock.patch.object(module.glossary_lib, 'build',
                          return_value=([], {'strategy': 'hybrid'})), \
                mock.patch.object(module, 'hymt3_chat',
                                  side_effect=lambda server, text, **options: seen.append(server) or '你好'), \
                mock.patch.object(module.hymt3_settings, 'autotune_workers', side_effect=tuned), \
                contextlib.redirect_stdout(io.StringIO()):
            with self.assertRaises(RuntimeError):
                module.prepare_hymt3_catalog(
                    game, args, rows=['こんにちは'], model=self.tmp / 'model.gguf',
                    target_language='zh-Hans')
        start.assert_not_called()
        self.assertEqual(['http://127.0.0.1:18099'], seen)

    def test_autotune_runs_without_explicit_workers(self):
        module = self.module
        game = self.rpgm_game('game')
        measured = []

        def tuned(probe, baseline):
            measured.append(probe(baseline))
            raise RuntimeError('stop before the main pass')

        # Nothing explicit anywhere: the catalog stage measures the live server.
        with mock.patch.object(module, 'start_hymt3_server', return_value=('http://fake', None)), \
                mock.patch.object(module.glossary_lib, 'build',
                          return_value=([], {'strategy': 'hybrid'})), \
                mock.patch.object(module, 'hymt3_chat', return_value='你好'), \
                mock.patch.object(module.hymt3_settings, 'autotune_workers', side_effect=tuned) as tune, \
                contextlib.redirect_stdout(io.StringIO()):
            with self.assertRaises(RuntimeError):
                module.run_hymt3_translation(
                    game, ['こんにちは'], self.parse(game, '--localization-source', 'hymt3'),
                    downloader=self.fake_model())
        tune.assert_called_once()
        self.assertEqual(1, len(measured))
        self.assertGreater(measured[0], 0)

        # An explicit flag or config value reaches the catalog stage as given.
        def handed_workers(args):
            with mock.patch.object(module, 'prepare_hymt3_catalog', return_value=(
                    LocalizationCatalog.from_exact_map({}, 'rpgm'), {'entries': 0})) as prepare, \
                    contextlib.redirect_stdout(io.StringIO()):
                module.run_hymt3_translation(game, ['こんにちは'], args, downloader=self.fake_model())
            return prepare.call_args.kwargs['workers']

        self.assertEqual(4, handed_workers(
            self.parse(game, '--localization-source', 'hymt3', '--hymt3-workers', '4')))
        self.write_config({'workers': 8})
        self.assertEqual(8, handed_workers(self.parse(game, '--localization-source', 'hymt3')))

    # post-wave round-11 ------------------------------------------------------

    def test_config_localization_source_reaches_the_plan(self):
        # The config route reaches the plan through the public entry points.
        module = self.module
        game = self.rpgm_game('game')
        self.assertEqual('none', module.plan_localization(game, self.parse(game))['route'])
        self.write_config({'localization_source': 'hymt3'})
        args = self.parse(game)
        self.assertEqual('hymt3', args.localization_source)
        plan = module.plan_localization(game, args)
        self.assertEqual('hymt3', plan['route'])
        self.assertGreater(len(plan['rows']), 0)
        self.assertEqual('none', self.parse(game, '--localization-source', 'none').localization_source)

    def test_qlie_workbook_in_subdirectory_is_used(self):
        # One workbook discovery: the QLIE staging route finds a workbook that
        # only the recursive finder can see, and it is the one the plan reports.
        module = self.module
        qlie = self.tmp / 'qlie'
        make_qlie_game(qlie)
        (qlie / 'patch').mkdir()
        write_xlsx(qlie / 'patch' / '中文对照.xlsx', WORKBOOK_ROWS)
        args = self.parse(qlie)
        self.assertEqual(('crysirror', 'workbook'), (module.detect_engine(qlie), module.plan_localization(qlie, args)['route']))
        staged = self.tmp / 'staged_qlie'
        seen = []

        def fake_localize(destination, table, executable=None):
            seen.append(table)
            return {'matched_sources': 1, 'changed_scripts': 1, 'pack': 'data2.pack', 'pack_bytes': 10}

        with mock.patch.object(qlie_localization, 'apply_table', side_effect=fake_localize), \
                contextlib.redirect_stdout(io.StringIO()):
            module.stage_crysirror_game(qlie, staged, args)
        self.assertEqual(1, len(seen))
        self.assertEqual(dict(WORKBOOK_ROWS), seen[0].exact_map())
        self.assertEqual('中文对照.xlsx', seen[0].source_name)

    def test_export_workbook_reads_the_game_not_the_staged_copy(self):
        # The template holds the untranslated source text even when the run
        # would translate the staged copy, and nothing is built.
        module = self.module
        game = self.rpgm_game('game', workbook=True)
        before = fixtures_rpgm.hash_tree(game)
        target = self.tmp / 'template.xlsx'
        for dry_run in (True, False):
            args = self.parse(game, '--export-workbook', str(target))
            args.dry_run = dry_run
            with self.subTest(dry_run=dry_run):
                with mock.patch.object(module, 'write_project') as build, \
                        mock.patch.object(module, 'localize_webview_assets') as localize, \
                        contextlib.redirect_stdout(io.StringIO()):
                    module.run_pipeline(args)
                build.assert_not_called()
                localize.assert_not_called()
                template = module.load_translation_workbook(target, include_unchanged=True)
                expected = set(module.workbook_template.rows_from_scripts(
                    module.rpgm_localization.extract_texts(game)))
                self.assertEqual(expected, set(template))
                self.assertIn('こんにちは', template)
                self.assertEqual(set(), {value for value in template.values() if value})
        self.assertEqual(before, fixtures_rpgm.hash_tree(game))

    def test_export_workbook_rejects_non_rpgm_by_name(self):
        # Every non-RPG Maker engine refuses the template export by name, before
        # any early return can swallow it.
        module = self.module
        qlie = self.tmp / 'qlie'
        make_qlie_game(qlie)
        target = self.tmp / 'qlie_template.xlsx'
        for dry_run in (True, False):
            args = self.parse(qlie, '--export-workbook', str(target))
            args.dry_run = dry_run
            with self.subTest(dry_run=dry_run):
                with contextlib.redirect_stdout(io.StringIO()):
                    with self.assertRaises(module.LocalizationEngineError) as caught:
                        module.run_pipeline(args)
                self.assertIn('--export-workbook 仅适用于 RPG Maker MV/MZ', str(caught.exception))
                self.assertIn('crysirror', str(caught.exception))
                self.assertFalse(target.exists())

    def test_translation_cache_is_keyed_by_rows(self):
        # The HYMT3 cache file is keyed by the rows' content plus the
        # translation identity (model/language/pivot/glossary strategy), so the
        # same text shares it and other text does not.
        module = self.module
        game = self.rpgm_game('game')
        args = self.parse(game, '--localization-source', 'hymt3')

        def cache_for(rows):
            catalog = LocalizationCatalog.from_exact_map({}, 'rpgm')
            with mock.patch.object(module, 'prepare_hymt3_catalog',
                                   return_value=(catalog, {'entries': 0})), \
                    contextlib.redirect_stdout(io.StringIO()):
                return module.run_hymt3_translation(game, rows, args, downloader=self.fake_model())['cache']

        self.assertEqual(cache_for(['こんにちは']), cache_for(['こんにちは']))
        self.assertNotEqual(cache_for(['こんにちは']), cache_for(['さようなら']))

    def test_translation_workbook_is_found_in_subdirectories(self):
        module = self.module
        game = self.rpgm_game('game')
        (game / 'patch').mkdir()
        write_xlsx(game / 'patch' / '中文对照.xlsx', WORKBOOK_ROWS)
        path, rows = module.find_translation_workbook(game)
        self.assertEqual((game / 'patch' / '中文对照.xlsx').resolve(), path.resolve())
        self.assertEqual(dict(WORKBOOK_ROWS), rows)
        self.assertEqual('workbook', module.plan_localization(game, self.parse(game))['route'])

    # post-wave round-12 (fix12) ----------------------------------------------

    def test_crysirror_real_run_enforces_the_plan(self):
        # A real (non-dry) run passes the same plan gate as the dry run: a
        # workbook request with no table fails by name before any toolchain work.
        module = self.module
        qlie = self.tmp / 'qlie'
        make_qlie_game(qlie)
        args = self.parse(qlie, '--localization-source', 'workbook',
                          '--out', str(self.tmp / 'out'))
        args.dry_run = False
        toolchain = mock.patch.object(
            module, 'ensure_crysirror_toolchain',
            side_effect=AssertionError('the plan gate must run before the toolchain'))
        with toolchain as toolchain_mock, contextlib.redirect_stdout(io.StringIO()):
            with self.assertRaises(RuntimeError) as caught:
                module.run_pipeline(args)
        self.assertIn('--localization-source workbook requires', str(caught.exception))
        toolchain_mock.assert_not_called()

    def test_export_workbook_needs_no_toolchain_and_no_staging(self):
        # A template export reads the game and exits: parsing on a clean machine
        # (no SDK/JDK/Gradle) must not install or probe a toolchain, and the run
        # never creates the build staging area.
        module = self.module
        game = self.rpgm_game('game')
        out = self.tmp / 'out'
        target = self.tmp / 'template.xlsx'
        toolchain = mock.patch.object(
            module, 'ensure_toolchain',
            side_effect=AssertionError('a template export must not touch the toolchain'))
        with toolchain as toolchain_mock, contextlib.redirect_stdout(io.StringIO()):
            args = module.parse_args(self.argv(
                game, '--export-workbook', str(target), '--out', str(out)))
            module.run_pipeline(args)
        toolchain_mock.assert_not_called()
        self.assertTrue(target.is_file())
        template = module.load_translation_workbook(target, include_unchanged=True)
        self.assertIn('こんにちは', template)
        self.assertFalse((out / '.android-port-work').exists())

    def test_export_workbook_refuses_the_game_tree(self):
        # A template inside the game tree would be discovered as a workbook by
        # the next run; the export refuses by name and leaves the tree untouched.
        module = self.module
        game = self.rpgm_game('game', workbook=True)
        before = fixtures_rpgm.hash_tree(game)
        target = game / '中文对照模板.xlsx'
        for dry_run in (True, False):
            args = self.parse(game, '--export-workbook', str(target))
            args.dry_run = dry_run
            with self.subTest(dry_run=dry_run):
                with contextlib.redirect_stdout(io.StringIO()):
                    with self.assertRaises(module.LocalizationEngineError) as caught:
                        module.run_pipeline(args)
                self.assertIn('位于游戏目录内', str(caught.exception))
                self.assertFalse(target.exists())
        self.assertEqual(before, fixtures_rpgm.hash_tree(game))

    def test_blank_template_in_game_tree_does_not_outrank_a_real_table(self):
        # Discovery ranks by filled translations: a full but blank exported
        # template at the root is not a candidate, so the smaller real table in
        # a subdirectory wins and is the one the run applies.
        module = self.module
        game = self.rpgm_game('game')
        rows = module.workbook_template.rows_from_scripts(
            module.rpgm_localization.extract_texts(game))
        write_xlsx(game / '中文对照模板.xlsx', [(row, '') for row in rows])
        (game / 'patch').mkdir()
        real = game / 'patch' / '中文对照.xlsx'
        write_xlsx(real, WORKBOOK_ROWS)
        args = self.parse(game)
        plan = module.plan_localization(game, args)
        self.assertEqual('workbook', plan['route'])
        self.assertEqual(real.resolve(), Path(plan['workbook']['path']).resolve())
        self.assertEqual(dict(WORKBOOK_ROWS), plan['translations'])
        staged = shutil.copytree(game, self.tmp / 'staged')
        with contextlib.redirect_stdout(io.StringIO()):
            report = module.localize_webview_assets(staged, args)
        self.assertEqual('workbook', report['route'])
        self.assertEqual(2, report['workbook']['entries'])
        document = json.loads((staged / 'data' / 'Map001.json').read_text(encoding='utf-8'))
        self.assertEqual('你好', document['events'][0]['pages'][0]['list'][1]['parameters'][0])
        actors = json.loads((staged / 'data' / 'Actors.json').read_text(encoding='utf-8'))
        self.assertEqual('遥', actors[0]['name'])

    def test_qlie_hymt3_route_consumes_config_model_and_cache(self):
        # The QLIE local-model branch goes through the one orchestration entry,
        # so the config model/cache reach the catalog stage unchanged.
        module = self.module
        qlie = self.tmp / 'qlie'
        make_qlie_game(qlie)
        write_xlsx(qlie / WORKBOOK, WORKBOOK_ROWS)
        model = self.tmp / 'custom-model.gguf'
        cache = self.tmp / 'custom-cache.json'
        self.write_config({'model': str(model), 'cache': str(cache)})
        out = self.tmp / 'out'
        out.mkdir()
        args = self.parse(qlie, '--localization-source', 'hymt3', '--out', str(out))
        seen = {}

        def fake_prepare(source, args, **kwargs):
            seen.update(kwargs)
            return LocalizationCatalog.from_exact_map({'こんにちは': '你好'}, 'qlie'), {'entries': 1}

        staged = self.tmp / 'staged_qlie'
        chain = mock.patch.object(
            module.hymt3_settings, 'ensure_model_chain',
            side_effect=lambda destination, sources: Path(destination))
        with chain, \
                mock.patch.object(module, 'prepare_hymt3_catalog', side_effect=fake_prepare), \
                mock.patch.object(qlie_localization, 'apply_table', return_value={
                    'matched_sources': 1, 'changed_scripts': 1,
                    'pack': 'data2.pack', 'pack_bytes': 10}), \
                contextlib.redirect_stdout(io.StringIO()):
            module.stage_crysirror_game(qlie, staged, args)
        self.assertEqual(model, seen['model'])
        self.assertEqual(cache, seen['cache'])
        self.assertEqual('zh-Hans', seen['target_language'])


if __name__ == '__main__':
    unittest.main()
