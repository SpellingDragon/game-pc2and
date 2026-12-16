"""End-to-end contract tests for respect-model-translation (01-hymt3-pipeline-docs)."""
import argparse
import contextlib
import hashlib
import inspect
import io
import json
import shutil
import sys
import tempfile
import threading
import time
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / 'skills' / 'pc2android' / 'scripts'
for entry in (ROOT, SCRIPTS):
    if str(entry) not in sys.path:
        sys.path.insert(0, str(entry))

import glossary  # noqa: E402
import workbook_template  # noqa: E402
from tests.test_studio_options_symptom import pc2android  # noqa: E402


class TestRespectModelTranslation(unittest.TestCase):

    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix='p2a-respect-model-'))
        self.addCleanup(shutil.rmtree, self.tmp, True)
        self.module = pc2android()

    def _make_args(self, workers=2):
        return argparse.Namespace(
            hymt3_settings={},
            target_language='zh-Hans',
            hymt3_workers=workers,
            hymt3_model=None,
            hymt3_cache=None,
            hymt3_server=None,
            hymt3_model_url=None,
            hymt3_pivot=None,
            hymt3_limit=0,
        )

    def _fake_settings(self, model_path, workers=2, cache=None):
        return {
            'model': model_path,
            'model_url': None,
            'workers': workers,
            'workers_explicit': True,
            'target_language': 'zh-Hans',
            'pivot_language': None,
            'cache': cache,
            'server': 'http://fake',
            'limit': 0,
        }

    def test_symptom_e2e_respects_model_output_without_hardcoded_rewrites(self):
        module = self.module
        args = self._make_args(workers=1)
        model = self.tmp / 'Hy-MT3-1.8B-Q4_K_M.gguf'
        model.write_bytes(b'fake-model')
        rows = [
            '【男子】「日高さんが来た。」',
            '若旦那、多分大丈夫です。',
        ]
        expected = {
            '【男子】「日高さんが来た。」': '【男子】「日高先生来了。」',
            '若旦那、多分大丈夫です。': '少东家，多半没问题。',
        }

        def fake_request(server, prompt, max_tokens=1024, schema=None):
            if '说话人标签' in prompt:
                return '【男子】'
            if '候选术语' in prompt:
                return '[]'
            if prompt.startswith('# 任务目标'):
                batch = json.loads(prompt.split('# 数据输入\n', 1)[1])
                return json.dumps([expected[item] for item in batch], ensure_ascii=False)
            raise AssertionError(f'unexpected retry/repair prompt for valid model output: {prompt[:80]}')

        with mock.patch.object(module, 'hymt3_request', side_effect=fake_request):
            catalog, report = module.prepare_hymt3_catalog(
                self.tmp,
                args,
                rows=rows,
                model=model,
                workers=1,
                cache=self.tmp / 'e2e-cache.json',
                server='http://fake',
                adapter='qlie',
            )
        self.assertEqual(expected, catalog.exact_map())
        self.assertEqual(1, report['glossary'].get('rules'), f'unexpected hardcoded rules: {report["glossary"]}')
        self.assertEqual(0, report['stats'].get('retry', 0))
        self.assertEqual(0, report['stats'].get('repair', 0))

        # Injected translator + explicit_terms must also never post-rewrite model output
        catalog_injected, _ = module.prepare_hymt3_catalog(
            self.tmp,
            args,
            rows=['【男子】日高さんが来た。', '若旦那'],
            translator=lambda text: '【男子】日高先生来了。' if '日高' in text else '少东家',
            model=model,
            workers=1,
            cache=self.tmp / 'injected-cache.json',
            extra_terms=[('日高さん', '日高同学'), ('若旦那', '小少爷')],
            adapter='qlie',
        )
        self.assertEqual(
            {'【男子】日高さんが来た。': '【男子】日高先生来了。', '若旦那': '少东家'},
            catalog_injected.exact_map(),
        )

        # Full run_hymt3_translation outer entry point preserves model output verbatim
        with mock.patch.object(module.hymt3_settings, 'pc2android_home', return_value=self.tmp / 'home'), \
                mock.patch.object(module.hymt3_settings, 'load_settings', return_value={}), \
                mock.patch.object(module.hymt3_settings, 'resolve_settings',
                                  return_value=self._fake_settings(model, workers=1)):
            result = module.run_hymt3_translation(
                self.tmp,
                ['【男子】日高さんが来た。'],
                args,
                translator=lambda text: '【男子】日高先生来了。',
                downloader=lambda target, sources: model,
                adapter_name='qlie',
                terms=[('日高さん', '日高同学')],
            )
        self.assertEqual({'【男子】日高さんが来た。': '【男子】日高先生来了。'}, result['translations'])

    def test_post_rewrite_symbols_removed_and_default_model_preserved(self):
        module = self.module
        self.assertEqual('Hy-MT3-1.8B-Q4_K_M.gguf', module.HYMT3_MODEL_NAME)
        self.assertEqual('Hy-MT3-1.8B-Q4_K_M.gguf', module.hymt3_settings.HYMT3_MODEL_NAME)
        self.assertFalse(hasattr(module, 'enforce_hymt3_glossary'), 'enforce_hymt3_glossary must be removed')
        self.assertFalse(hasattr(module, 'normalize_hymt3_labels'), 'normalize_hymt3_labels must be removed')

        honorific = module.hymt3_translation_confidence(
            '日高さんが来た。', '日高先生来了。', [('日高さん', '日高同学')],
        )
        self.assertFalse(honorific['signals']['glossary_variant'])
        wakadanna = module.hymt3_translation_confidence(
            '若旦那が来た。', '年轻旦那来了。', [('若旦那', '小少爷')],
        )
        self.assertFalse(wakadanna['signals']['glossary_variant'])
        untranslated = module.hymt3_translation_confidence(
            '星辰盤が光る。', '星辰盤发光了。', [('星辰盤', '星辰盘')],
        )
        self.assertTrue(untranslated['signals']['glossary_variant'])

    def test_semantic_regexes_removed_and_legitimate_translations_accepted(self):
        module = self.module
        for removed in (
            'HYMT3_NEGATIVE_SOURCE',
            'HYMT3_NEGATIVE_TARGET',
            'HYMT3_OBLIGATION_SOURCE',
            'HYMT3_OBLIGATION_TARGET',
            'HYMT3_OBLIGATION_BAD_TARGET',
            'HYMT3_NEGATIVE_EXTRA',
            'hymt3_source_negative',
            'hymt3_tone_sensitive',
        ):
            self.assertFalse(hasattr(module, removed), f'semantic heuristic must be removed: {removed}')

        cases = (
            ('何もない。', '空荡荡的。'),
            ('明日までに返さなければならない。', '最迟明天归还。'),
            ('隠れた場所がすぐに見えた。', '藏身之处一眼就看到了。'),
        )
        for source, target in cases:
            result = module.hymt3_acceptable(source, target, [], 'zh-Hans')
            self.assertEqual(2, len(result), 'hymt3_acceptable must return a 2-tuple (target, valid)')
            self.assertEqual((target, True), result)
            conf = module.hymt3_translation_confidence(source, target, [], language='zh-Hans')
            self.assertNotIn('negative_or_obligation', conf['reasons'])
            self.assertNotIn('semantic_risk', conf['signals'])
            self.assertNotIn('tone_sensitive', conf['signals'])
            self.assertFalse(conf['upgrade'])

        self.assertNotIn('negative', inspect.signature(module.hymt3_retry_prompt).parameters)
        self.assertNotIn('negative', inspect.signature(module.hymt3_repair_prompt).parameters)
        self.assertNotIn('【补充要求】', module.hymt3_retry_prompt('こんにちは', '参考', language='zh-Hans'))
        self.assertNotIn('【补充要求】', module.hymt3_repair_prompt('こんにちは', '你好', '参考', language='zh-Hans'))

        # End-to-end check: natural free translations of negative/antonym rows pass without retry or repair
        model = self.tmp / 'Hy-MT3-1.8B-Q4_K_M.gguf'
        model.write_bytes(b'fake-model')
        e2e_rows = ['隠れたのに見つけられない。', '何もない。']
        e2e_expected = {
            '隠れたのに見つけられない。': '藏起来之后大家一眼就看到了。',
            '何もない。': '空荡荡的。',
        }

        def e2e_request(server, prompt, max_tokens=1024, schema=None):
            if prompt.startswith('# 任务目标'):
                batch = json.loads(prompt.split('# 数据输入\n', 1)[1])
                return json.dumps([e2e_expected[item] for item in batch], ensure_ascii=False)
            raise AssertionError(f'unexpected retry/repair prompt for natural translation: {prompt[:80]}')

        with mock.patch.object(module.glossary_lib, 'build', return_value=([], {'strategy': 'hybrid'})), \
                mock.patch.object(module, 'hymt3_request', side_effect=e2e_request):
            catalog, report = module.prepare_hymt3_catalog(
                self.tmp,
                self._make_args(workers=1),
                rows=e2e_rows,
                model=model,
                workers=1,
                cache=self.tmp / 'semantic-e2e-cache.json',
                server='http://fake',
                adapter='qlie',
            )
        self.assertEqual(e2e_expected, catalog.exact_map())
        self.assertEqual(0, report['stats'].get('retry', 0))
        self.assertEqual(0, report['stats'].get('repair', 0))

    def test_format_leak_and_kana_guards_enforced_with_language_gating(self):
        module = self.module
        self.assertTrue(module.hymt3_foreign_script('これは日本語', 'zh-Hans'))
        self.assertTrue(module.hymt3_foreign_script('你好안녕하세요', 'zh-Hans'))
        self.assertTrue(module.hymt3_foreign_script('神器Артефакт', 'zh-Hans'))
        self.assertFalse(module.hymt3_foreign_script('这是中文 HP Boss', 'zh-Hans'))
        self.assertFalse(module.hymt3_foreign_script('阿尔托・莉亚[n]', 'zh-Hans'))
        self.assertTrue(module.hymt3_foreign_script('Hello 世界', 'en'))
        self.assertFalse(module.hymt3_foreign_script('Hello World', 'en'))
        self.assertEqual(('你好', True), module.hymt3_acceptable('こんにちは', '你好', [], 'zh-Hans'))
        self.assertEqual(('Hello', True), module.hymt3_acceptable('こんにちは', 'Hello', [], 'en'))

        # Target-script residue and prompt-leak sanity apply across all known target languages
        for source, target in (
            ('彼は行かない。', '彼は行かない。'),
            ('안녕하세요', '안녕하세요'),
            ('こんにちは', '修正后译文'),
        ):
            self.assertEqual((target, False), module.hymt3_acceptable(source, target, [], 'zh-Hans'))
            self.assertEqual((target, False), module.hymt3_acceptable(source, target, [], 'en'))

        # Non-zh-Hans run still marks experimental in report
        model = self.tmp / 'Hy-MT3-1.8B-Q4_K_M.gguf'
        model.write_bytes(b'fake-model')
        _, report = module.prepare_hymt3_catalog(
            self.tmp,
            self._make_args(workers=1),
            rows=['こんにちは'],
            translator=lambda text: 'Hello',
            model=model,
            workers=1,
            cache=self.tmp / 'en-cache.json',
            target_language='en',
            adapter='rpgm',
        )
        self.assertTrue(report['experimental'])
        self.assertEqual('en', report['target_language'])

    def test_corrupted_markup_leak_and_kana_residue_rejected(self):
        module = self.module
        # Single-line commentary leaks must pass structural validation so think_leak.detect is tested directly
        self.assertTrue(module.validate_hymt3_translation('こんにちは', '注：这是译文')[0])
        self.assertTrue(module.validate_hymt3_translation('こんにちは', 'Note: translated text')[0])
        neutral_bad = (
            ('%sを取得した。', '取得了。'),
            ('一行目\n二行目', '第一行 第二行'),
            ('こんにちは', '注：这是译文'),
            ('こんにちは', 'Note: translated text'),
            ('こんにちは', ''),
        )
        for language in ('zh-Hans', 'en'):
            for source, target in neutral_bad:
                result = module.hymt3_acceptable(source, target, [], language)
                self.assertEqual(2, len(result))
                self.assertFalse(result[1], f'expected reject for ({language}, {source!r}, {target!r})')

        for bad_zh in ('{"source":"x"}', 'これは日本語です', '参考下面的翻译'):
            result = module.hymt3_acceptable('こんにちは', bad_zh, [], 'zh-Hans')
            self.assertEqual(2, len(result))
            self.assertFalse(result[1], f'expected zh-Hans reject for {bad_zh!r}')

    def test_streaming_flush_persists_first_batch_before_later_batches_finish(self):
        module = self.module
        rows = [f'台詞{i:02d}' for i in range(16)]
        first_batch = set(rows[:8])
        model = self.tmp / 'Hy-MT3-1.8B-Q4_K_M.gguf'
        model.write_bytes(b'fake-model')
        cache_path = self.tmp / 'stream-cache.json'
        args = self._make_args(workers=2)
        first_done = threading.Event()
        observed = {'flushed': None, 'stdout': ''}
        stdout = io.StringIO()

        def fake_request(server, prompt, max_tokens=1024, schema=None):
            if not prompt.startswith('# 任务目标'):
                return '[]'
            batch = json.loads(prompt.split('# 数据输入\n', 1)[1])
            if batch[0] == rows[0]:
                first_done.set()
                return json.dumps([f'译文{item[2:]}' for item in batch], ensure_ascii=False)
            first_done.wait(timeout=3.0)
            deadline = time.monotonic() + 2.5
            while time.monotonic() < deadline:
                if cache_path.is_file():
                    try:
                        snapshot = json.loads(cache_path.read_text(encoding='utf-8'))
                    except ValueError:
                        snapshot = {}
                    if first_batch.issubset(snapshot) and 'HYMT3: 8/16 translated' in stdout.getvalue():
                        observed['flushed'] = snapshot
                        observed['stdout'] = stdout.getvalue()
                        break
                time.sleep(0.02)
            return json.dumps([f'译文{item[2:]}' for item in batch], ensure_ascii=False)

        with contextlib.redirect_stdout(stdout), \
                mock.patch.object(module.glossary_lib, 'build', return_value=([], {'strategy': 'hybrid'})), \
                mock.patch.object(module, 'hymt3_request', side_effect=fake_request), \
                mock.patch.object(module.hymt3_settings, 'load_settings', return_value={}), \
                mock.patch.object(module.hymt3_settings, 'resolve_settings',
                                  return_value=self._fake_settings(model, workers=2, cache=cache_path)):
            result = module.run_hymt3_translation(
                self.tmp,
                rows,
                args,
                downloader=lambda target, sources: model,
                adapter_name='qlie',
            )

        self.assertIsNotNone(
            observed['flushed'],
            'first batch was not atomically flushed to cache before second batch finished',
        )
        self.assertTrue(first_batch.issubset(observed['flushed']))
        self.assertIn('HYMT3: 8/16 translated', observed['stdout'])
        final_cache = json.loads(cache_path.read_text(encoding='utf-8'))
        self.assertEqual(16, len(final_cache))
        self.assertEqual(final_cache, result['translations'])
        self.assertEqual(100, module.HYMT3_CACHE_FLUSH_ITEMS)

    def test_interrupted_run_preserves_flushed_batch_and_resumes_only_remaining(self):
        module = self.module
        rows = [f'台詞{i:02d}' for i in range(16)]
        cache_path = self.tmp / 'resume-cache.json'
        model = self.tmp / 'Hy-MT3-1.8B-Q4_K_M.gguf'
        model.write_bytes(b'fake-model')
        args = self._make_args(workers=1)

        first_batch = set(rows[:8])

        def interrupting_request(server, prompt, max_tokens=1024, schema=None):
            batch = json.loads(prompt.split('# 数据输入\n', 1)[1])
            if batch[0] == rows[0]:
                return json.dumps([f'译文{item[2:]}' for item in batch], ensure_ascii=False)
            deadline = time.monotonic() + 0.6
            while time.monotonic() < deadline:
                if cache_path.is_file():
                    try:
                        if first_batch.issubset(json.loads(cache_path.read_text(encoding='utf-8'))):
                            break
                    except ValueError:
                        pass
                time.sleep(0.01)
            raise KeyboardInterrupt('simulated mid-run interrupt')

        with contextlib.redirect_stdout(io.StringIO()), \
                mock.patch.object(module.glossary_lib, 'build', return_value=([], {'strategy': 'hybrid'})), \
                mock.patch.object(module, 'hymt3_request', side_effect=interrupting_request):
            with self.assertRaises(KeyboardInterrupt):
                module.prepare_hymt3_catalog(
                    self.tmp, args, rows=rows, model=model, workers=1,
                    cache=cache_path, server='http://fake', adapter='qlie',
                )

        self.assertTrue(cache_path.is_file(), 'first batch cache missing after mid-run interrupt')
        persisted = json.loads(cache_path.read_text(encoding='utf-8'))
        self.assertEqual({rows[i]: f'译文{i:02d}' for i in range(8)}, persisted)

        resent = []

        def resuming_request(server, prompt, max_tokens=1024, schema=None):
            batch = json.loads(prompt.split('# 数据输入\n', 1)[1])
            resent.extend(batch)
            return json.dumps([f'译文{item[2:]}' for item in batch], ensure_ascii=False)

        with contextlib.redirect_stdout(io.StringIO()), \
                mock.patch.object(module.glossary_lib, 'build', return_value=([], {'strategy': 'hybrid'})), \
                mock.patch.object(module, 'hymt3_request', side_effect=resuming_request):
            catalog, _ = module.prepare_hymt3_catalog(
                self.tmp, args, rows=rows, model=model, workers=1,
                cache=cache_path, server='http://fake', adapter='qlie',
            )
        self.assertEqual(rows[8:], resent, 'resume must only translate unflushed batches')
        self.assertEqual({rows[i]: f'译文{i:02d}' for i in range(16)}, catalog.exact_map())

    def test_cache_identity_and_pipeline_version_isolate_legacy_v2(self):
        module = self.module
        self.assertEqual('hy-mt3-single-v4', module.HYMT3_PIPELINE_VERSION)
        self.assertEqual('glossary=hybrid-v5', glossary.CACHE_IDENTITY)
        args = self._make_args(workers=1)
        rows = ['日本語テスト']
        model = self.tmp / 'Hy-MT3-1.8B-Q4_K_M.gguf'
        model.write_bytes(b'fake-model')
        home = self.tmp / 'home-v4'
        expected_inputs = rows + [
            'language=zh-Hans',
            'pivot=',
            f'model={model.name}',
            glossary.CACHE_IDENTITY,
        ]
        expected_key = workbook_template.content_cache_key(expected_inputs)

        with mock.patch.object(module.hymt3_settings, 'pc2android_home', return_value=home), \
                mock.patch.object(module.glossary_lib, 'build', return_value=([], {'strategy': 'hybrid'})), \
                mock.patch.object(module, 'hymt3_request',
                                  side_effect=lambda *a, **k: json.dumps(['日语测试'], ensure_ascii=False)), \
                mock.patch.object(module.hymt3_settings, 'load_settings', return_value={}), \
                mock.patch.object(module.hymt3_settings, 'resolve_settings',
                                  return_value=self._fake_settings(model, workers=1)):
            expected_path = module.hymt3_cache_path(expected_inputs)
            _, prep_report = module.prepare_hymt3_catalog(
                self.tmp, args, rows=rows, model=model, workers=1, server='http://fake',
            )
            run_result = module.run_hymt3_translation(
                self.tmp, rows, args, translator=lambda text: '日语测试',
                downloader=lambda target, sources: model, adapter_name='qlie',
            )

        self.assertTrue(expected_path.name.startswith('hy-mt3-single-v4-'))
        self.assertEqual('hy-mt3-single-v4', prep_report['pipeline'])
        self.assertEqual('hy-mt3-single-v4', run_result['report']['pipeline'])
        self.assertEqual(expected_key, prep_report['content_key'])
        self.assertEqual(expected_key, run_result['report']['content_key'])
        self.assertEqual(expected_path, Path(run_result['cache']))

    def test_legacy_v2_cache_untouched_when_v3_runs(self):
        module = self.module
        args = self._make_args(workers=1)
        rows = ['日本語テスト']
        model = self.tmp / 'Hy-MT3-1.8B-Q4_K_M.gguf'
        model.write_bytes(b'fake-model')
        home = self.tmp / 'home-iso'
        legacy_inputs = rows + ['language=zh-Hans', 'pivot=', f'model={model.name}', 'glossary=hybrid-v2']
        legacy_key = workbook_template.content_cache_key(legacy_inputs)[:12]
        legacy_path = home / 'hymt3' / 'cache' / f'hy-mt3-single-v2-{legacy_key}.json'
        legacy_path.parent.mkdir(parents=True, exist_ok=True)
        legacy_bytes = json.dumps({'日本語テスト': '旧v2缓存译文'}, ensure_ascii=False).encode('utf-8')
        legacy_path.write_bytes(legacy_bytes)
        legacy_sha = hashlib.sha256(legacy_bytes).hexdigest()

        with mock.patch.object(module.hymt3_settings, 'pc2android_home', return_value=home), \
                mock.patch.object(module.hymt3_settings, 'load_settings', return_value={}), \
                mock.patch.object(module.hymt3_settings, 'resolve_settings',
                                  return_value=self._fake_settings(model, workers=1)):
            run_result = module.run_hymt3_translation(
                self.tmp, rows, args, translator=lambda text: '新v3译文',
                downloader=lambda target, sources: model, adapter_name='qlie',
            )

        self.assertNotEqual(legacy_path, Path(run_result['cache']))
        self.assertEqual({'日本語テスト': '新v3译文'}, run_result['translations'])
        self.assertEqual(legacy_sha, hashlib.sha256(legacy_path.read_bytes()).hexdigest())

    def test_rules_and_docs_record_respect_model_principle_and_v3_identity(self):
        agents_doc = (ROOT / 'AGENTS.md').read_text(encoding='utf-8')
        readme_doc = (ROOT / 'skills' / 'pc2android' / 'README.md').read_text(encoding='utf-8')
        strategy_doc = (ROOT / 'docs' / 'glossary-strategy.md').read_text(encoding='utf-8')
        pipeline_doc = (ROOT / 'docs' / 'translation-pipeline.md').read_text(encoding='utf-8')
        auto_doc = (ROOT / 'docs' / 'auto-translation.md').read_text(encoding='utf-8')

        for name, doc in (('AGENTS.md', agents_doc), ('README.md', readme_doc)):
            self.assertIn('Hy-MT3-1.8B-Q4_K_M.gguf', doc, f'{name} missing default model lock')
            self.assertIn('硬编码', doc, f'{name} missing no-hardcoding rule')
            self.assertIn('尊重模型输出', doc, f'{name} missing respect-model-output rule')
        self.assertIn('流式', readme_doc, 'README.md missing streaming cache flush contract')

        self.assertIn(glossary.CACHE_IDENTITY, strategy_doc)
        self.assertIn('尊重模型输出', strategy_doc)
        self.assertIn(glossary.CACHE_IDENTITY, pipeline_doc)
        self.assertIn(self.module.HYMT3_PIPELINE_VERSION, pipeline_doc)
        self.assertIn('流式', pipeline_doc)
        self.assertIn('尊重模型输出', auto_doc)

    def test_docs_remove_hardcoded_enforce_and_stoplist_claims(self):
        strategy_doc = (ROOT / 'docs' / 'glossary-strategy.md').read_text(encoding='utf-8')
        pipeline_doc = (ROOT / 'docs' / 'translation-pipeline.md').read_text(encoding='utf-8')
        auto_doc = (ROOT / 'docs' / 'auto-translation.md').read_text(encoding='utf-8')

        self.assertNotIn('PROPER_NOUN_STOPLIST', strategy_doc)
        self.assertNotIn('`…さん` 人名、固定词表', strategy_doc)
        self.assertNotIn('hybrid 词表继续用于重试/修复提示与 `enforce`', strategy_doc)
        self.assertNotIn('当前的后置 `enforce`', strategy_doc)
        self.assertNotIn('影响提示质量与 `enforce`', strategy_doc)
        self.assertNotIn('当前 `glossary=hybrid-v2`', strategy_doc)
        self.assertNotIn('当前 `glossary=hybrid-v2`', pipeline_doc)
        self.assertNotIn('规则层（标签、`さん` 人名、亲族、固定词）', auto_doc)
        self.assertNotIn('后置 `enforce` 只在输出仍含源词时替换', auto_doc)
        self.assertNotIn('继续用于提示与 `enforce`', auto_doc)

    def test_failed_translation_passed_as_negative_example_with_relevant_terms_and_relaxed_sampling(self):
        module = self.module
        args = self._make_args(workers=1)
        model = self.tmp / 'Hy-MT3-1.8B-Q4_K_M.gguf'
        model.write_bytes(b'fake-model')
        rows = ['「おや、星辰盤が光っている」']
        seen_calls = []

        def fake_request(server, prompt, max_tokens=1024, schema=None, *, sampling=None):
            seen_calls.append((prompt, sampling))
            if prompt.startswith('# 任务目标'):
                return json.dumps(['“おや、星辰盘在发光”'], ensure_ascii=False)
            return '“哎呀，星辰盘在发光”'

        with mock.patch.object(
            module.glossary_lib, 'build',
            return_value=([('星辰盤', '星辰盘'), ('無関係用語', '无关术语')], {'strategy': 'hybrid'}),
        ), mock.patch.object(module, 'hymt3_request', side_effect=fake_request):
            catalog, report = module.prepare_hymt3_catalog(
                self.tmp, args, rows=rows, model=model, workers=1,
                cache=self.tmp / 'neg-cache.json', server='http://fake', adapter='qlie',
            )

        self.assertEqual({'「おや、星辰盤が光っている」': '“哎呀，星辰盘在发光”'}, catalog.exact_map())
        self.assertEqual(2, len(seen_calls))
        retry_prompt, retry_sampling = seen_calls[1]
        self.assertIn('【错误译文（不可采用）】', retry_prompt)
        self.assertIn('“おや、星辰盘在发光”', retry_prompt)
        self.assertIn('【失败原因】', retry_prompt)
        self.assertIn('おや', retry_prompt)
        self.assertNotIn('【当前译文】', retry_prompt)
        self.assertIn('星辰盤 翻译成 星辰盘', retry_prompt)
        self.assertNotIn('無関係用語', retry_prompt)
        self.assertEqual(module.HYMT3_RETRY_SAMPLING, retry_sampling)
        self.assertEqual(1, report['stats'].get('retry', 0))
        self.assertEqual(0, report['unresolved'])

    def test_multiline_newline_failure_uses_delimiter_protection_and_rejects_trailing_fake_marker(self):
        module = self.module
        args = self._make_args(workers=1)
        model = self.tmp / 'Hy-MT3-1.8B-Q4_K_M.gguf'
        model.write_bytes(b'fake-model')
        source = '「北の塔で\n\u3000地図を広げよう」'
        prompts = []

        def fake_request(server, prompt, max_tokens=1024, schema=None, *, sampling=None):
            prompts.append(prompt)
            if len(prompts) == 1:
                self.assertIn('换行锁定', prompt)
                return json.dumps(['“去北塔展开地图吧”'], ensure_ascii=False)
            if len(prompts) == 2:
                self.assertIn('[n]', prompt)
                self.assertIn('【错误译文（不可采用）】', prompt)
                # Model tries to cheat newline count by putting [n] at the end -> must be rejected
                return '“去北塔展开地图吧”[n]'
            self.assertIn('[n]', prompt)
            self.assertIn(module.HYMT3_DELIMITERS_RULE, prompt)
            return '“去北塔[n]\u3000展开地图吧”'

        with mock.patch.object(module.glossary_lib, 'build', return_value=([], {'strategy': 'hybrid'})), \
                mock.patch.object(module, 'hymt3_request', side_effect=fake_request):
            catalog, report = module.prepare_hymt3_catalog(
                self.tmp, args, rows=[source], model=model, workers=1,
                cache=self.tmp / 'nl-cache.json', server='http://fake', adapter='rpgm',
            )

        self.assertEqual('“去北塔\n\u3000展开地图吧”', catalog.exact_map()[source])
        self.assertEqual(3, len(prompts))
        self.assertEqual(1, report['stats'].get('retry', 0))
        self.assertEqual(1, report['stats'].get('repair', 0))
        self.assertEqual(0, report['unresolved'])
        self.assertEqual('[nl]', module._choose_newline_marker('含[n]标记\n第二行'))

    def test_edge_newlines_preserved_across_output_cleaning(self):
        module = self.module
        source_crlf = '古い真鍮の羅針盤を机に置いた。\r\n'
        restored, ok = module.hymt3_acceptable(source_crlf, '把古老的黄铜罗盘放在了桌上。', [], 'zh-Hans')
        self.assertTrue(ok)
        self.assertEqual('把古老的黄铜罗盘放在了桌上。\r\n', restored)

        wrapped = '\n一行目\n二行目\n'
        restored_multi, ok_multi = module.hymt3_acceptable(wrapped, '第一行\n第二行', [], 'zh-Hans')
        self.assertTrue(ok_multi)
        self.assertEqual('\n第一行\n第二行\n', restored_multi)
        _, ok_merged = module.hymt3_acceptable(wrapped, '第一行第二行', [], 'zh-Hans')
        self.assertFalse(ok_merged)

    def test_unresolved_not_cached_and_stale_invalid_cache_requeued_as_negative(self):
        module = self.module
        args = self._make_args(workers=1)
        model = self.tmp / 'Hy-MT3-1.8B-Q4_K_M.gguf'
        model.write_bytes(b'fake-model')

        # Part 1: unresolved item must NOT pollute disk cache, while resolved item is cached
        cache_unres = self.tmp / 'unres-cache.json'
        rows = ['日本語', '「この扉は星辰盤で開く」']

        def always_fail_second(server, prompt, max_tokens=1024, schema=None, *, sampling=None):
            if prompt.startswith('# 任务目标'):
                batch = json.loads(prompt.split('# 数据输入\n', 1)[1])
                return json.dumps(['中文' if item == '日本語' else '“この门要用星辰盘打开”' for item in batch], ensure_ascii=False)
            return '“この门要用星辰盘打开”'

        with mock.patch.object(module.glossary_lib, 'build', return_value=([], {'strategy': 'hybrid'})), \
                mock.patch.object(module, 'hymt3_request', side_effect=always_fail_second):
            catalog, report = module.prepare_hymt3_catalog(
                self.tmp, args, rows=rows, model=model, workers=1,
                cache=cache_unres, server='http://fake', adapter='qlie',
            )

        self.assertEqual({'日本語': '中文', '「この扉は星辰盤で開く」': '「この扉は星辰盤で開く」'}, catalog.exact_map())
        self.assertEqual(1, report['unresolved'])
        self.assertEqual(module.HYMT3_MAX_RECOVERY_PASSES, report['stats'].get('recovery_pass', 0))
        persisted = json.loads(cache_unres.read_text(encoding='utf-8'))
        self.assertEqual({'日本語': '中文'}, persisted)
        self.assertNotIn('「この扉は星辰盤で開く」', persisted)

        # Part 2: loading a stale cache with untranslated/bad entries rejects only invalid ones
        stale_cache = self.tmp / 'stale-cache.json'
        stale_cache.write_text(json.dumps({
            'こんにちは': '你好',
            '【星見】': '【星見】',
            '実験用の文だよ': '実験用の文だよ',
            '「ほら、雨が降るよ」': '“ほら、要下雨了”',
        }, ensure_ascii=False), encoding='utf-8')
        seen_prompts = []

        def fix_stale(server, prompt, max_tokens=1024, schema=None, *, sampling=None):
            seen_prompts.append(prompt)
            if prompt.startswith('# 任务目标'):
                batch = json.loads(prompt.split('# 数据输入\n', 1)[1])
                self.assertNotIn('こんにちは', batch)
                self.assertNotIn('【星見】', batch)
                return json.dumps([
                    '是实验用句哦' if item == '実験用の文だよ' else '“ほら、快下雨了”'
                    for item in batch
                ], ensure_ascii=False)
            return '“瞧，要下雨了”'

        with mock.patch.object(module.glossary_lib, 'build', return_value=([], {'strategy': 'hybrid'})), \
                mock.patch.object(module, 'hymt3_request', side_effect=fix_stale):
            catalog2, report2 = module.prepare_hymt3_catalog(
                self.tmp, args,
                rows=['こんにちは', '【星見】', '実験用の文だよ', '「ほら、雨が降るよ」'],
                model=model, workers=1, cache=stale_cache, server='http://fake', adapter='qlie',
            )

        self.assertEqual(2, report2['cache_rejected'])
        self.assertEqual(0, report2['unresolved'])
        self.assertEqual({
            'こんにちは': '你好',
            '【星見】': '【星見】',
            '実験用の文だよ': '是实验用句哦',
            '「ほら、雨が降るよ」': '“瞧，要下雨了”',
        }, catalog2.exact_map())
        retry_prompts = [p for p in seen_prompts if '【错误译文（不可采用）】' in p]
        self.assertTrue(retry_prompts)
        # Cached bad translation (non-source) was carried as initial negative example
        self.assertIn('“ほら、要下雨了”', retry_prompts[0])
        self.assertEqual(catalog2.exact_map(), json.loads(stale_cache.read_text(encoding='utf-8')))

    def test_batch_failure_splits_in_half_before_falling_back_to_single(self):
        module = self.module
        args = self._make_args(workers=1)
        model = self.tmp / 'Hy-MT3-1.8B-Q4_K_M.gguf'
        model.write_bytes(b'fake-model')
        rows = [f'台詞{i}' for i in range(4)]
        batch_sizes = []

        def split_request(server, prompt, max_tokens=1024, schema=None, *, sampling=None):
            batch = json.loads(prompt.split('# 数据输入\n', 1)[1])
            batch_sizes.append(len(batch))
            if len(batch) > 2:
                raise ValueError('simulated truncation on batch of 4')
            return json.dumps([f'译文{item[2:]}' for item in batch], ensure_ascii=False)

        with mock.patch.object(module.glossary_lib, 'build', return_value=([], {'strategy': 'hybrid'})), \
                mock.patch.object(module, 'hymt3_request', side_effect=split_request):
            catalog, report = module.prepare_hymt3_catalog(
                self.tmp, args, rows=rows, model=model, workers=1,
                cache=self.tmp / 'split-cache.json', server='http://fake', adapter='qlie',
            )

        self.assertEqual([4, 2, 2], batch_sizes)
        self.assertEqual({f'台詞{i}': f'译文{i}' for i in range(4)}, catalog.exact_map())
        self.assertEqual(0, report['stats'].get('primary_batch_failed', 0))
        self.assertEqual(0, report['stats'].get('primary_single', 0))

    def test_negative_prompt_leak_markers_and_language_gating(self):
        module = self.module
        for leaked in (
            '【错误译文（不可采用）】\n你好',
            '【失败原因】\n仍残留日文假名',
            '未通过校验：请重试',
            '禁止沿用旧译文',
        ):
            self.assertFalse(module.hymt3_output_sane(leaked), f'must reject leak: {leaked!r}')
            _, ok = module.hymt3_acceptable('こんにちは', leaked, [], 'zh-Hans')
            self.assertFalse(ok)

        en_prompt = module.hymt3_repair_prompt(
            'Hello\nWorld', 'Hello World', '', language='en',
            failures=[('Hello World', [('newline', '换行符数量不一致（原文 1 个，译文 0 个）')])],
        )
        self.assertIn('English', en_prompt)
        self.assertNotIn('简体中文', en_prompt)
        self.assertIn('【错误译文（不可采用）】', en_prompt)

    def test_newline_validation_follows_adapter_semantics(self):
        module = self.module
        adapters = module.localization_adapters
        self.assertTrue(adapters.requires_exact_newlines('rpgm'))
        for flexible in ('willplus', 'krkr', 'rgss3', 'qlie', 'aoi'):
            self.assertFalse(adapters.requires_exact_newlines(flexible), flexible)

        # Direct validator: exact vs max ceiling
        src_two = '一行目\n二行目\n三行目'
        self.assertFalse(module.validate_hymt3_translation(src_two, '第一行\n第二行', exact_newlines=True)[0])
        self.assertTrue(module.validate_hymt3_translation(src_two, '第一行\n第二行', exact_newlines=False)[0])
        self.assertTrue(module.validate_hymt3_translation(src_two, '合为一行', exact_newlines=False)[0])
        self.assertFalse(module.validate_hymt3_translation(src_two, '一\n二\n三\n四', exact_newlines=False)[0])
        # Single-line source still strictly rejects invented newlines in both modes
        self.assertFalse(module.validate_hymt3_translation('一行だけ', '第一行\n第二行', exact_newlines=False)[0])

        # End-to-end with adapter='willplus': fewer newlines accepted without [n], extra newlines rejected
        args = self._make_args(workers=1)
        model = self.tmp / 'Hy-MT3-1.8B-Q4_K_M.gguf'
        model.write_bytes(b'fake-model')
        src_multi = '「北の灯台守は『霧が出たら\n\u3000青い合図灯を三回点けろ』と\n\u3000メモに書いた」'
        src_single = '「短い確認文です」'
        seen = []

        def fake_request(server, prompt, max_tokens=1024, schema=None, *, sampling=None):
            seen.append(prompt)
            if prompt.startswith('# 任务目标'):
                self.assertIn('换行控制', prompt)
                self.assertNotIn('换行锁定', prompt)
                return json.dumps([
                    '「北方灯塔守在便条上写道：\n\u3000起雾时点亮三次蓝信号灯」',
                    '「简短\n确认句」',
                ], ensure_ascii=False)
            self.assertIn('换行符过多', prompt)
            self.assertNotIn('[n]', prompt)
            return '「简短确认句」'

        with mock.patch.object(module.glossary_lib, 'build', return_value=([], {'strategy': 'hybrid'})), \
                mock.patch.object(module, 'hymt3_request', side_effect=fake_request):
            catalog, report = module.prepare_hymt3_catalog(
                self.tmp, args, rows=[src_multi, src_single], model=model, workers=1,
                cache=self.tmp / 'willplus-nl-cache.json', server='http://fake', adapter='willplus',
            )
        self.assertEqual(0, report['unresolved'])
        self.assertEqual(1, report['stats'].get('retry', 0))
        self.assertEqual('「北方灯塔守在便条上写道：\n\u3000起雾时点亮三次蓝信号灯」', catalog.exact_map()[src_multi])
        self.assertEqual('「简短确认句」', catalog.exact_map()[src_single])

    def test_stuck_kana_segment_self_translated_and_guided_via_official_term_prompt(self):
        module = self.module
        args = self._make_args(workers=1)
        model = self.tmp / 'Hy-MT3-1.8B-Q4_K_M.gguf'
        model.write_bytes(b'fake-model')
        src = '古い日誌の表紙には“星詠み、星巡り”と記され、霧島は静かに頁をめくった。'
        prompts = []

        def fake_request(server, prompt, max_tokens=1024, schema=None, *, sampling=None):
            prompts.append((prompt, sampling))
            if prompt.startswith('# 任务目标'):
                return json.dumps(['旧日志的封面上写着“星詠み、星巡”，雾岛安静地翻开了书页。'], ensure_ascii=False)
            if '【错误译文（不可采用）】' in prompt:
                # Full stuck segment (not bare 'み') must be reported in failure reason
                self.assertIn('星詠み', prompt)
                return '旧日志封面记着“星詠み、星巡”，雾岛轻轻翻开了书页。'
            if prompt.startswith('在以下原文句子语境中：'):
                # Simulate model echoing quoted word once -> triggers fallback prompt
                self.assertNotIn('日文', prompt)
                return '“星詠み”'
            if prompt.endswith('\n\n星詠み'):
                self.assertEqual(module.HYMT3_RETRY_SAMPLING, sampling)
                return '观星'
            if prompt.startswith('参考下面的翻译：\n'):
                self.assertIn('星詠み 翻译成 观星', prompt)
                self.assertNotIn('【错误译文（不可采用）】', prompt)
                return '旧日志的封面上写着“观星、巡星”，雾岛安静地翻开了书页。'
            raise AssertionError(f'unexpected prompt: {prompt!r}')

        with mock.patch.object(module.glossary_lib, 'build', return_value=([], {'strategy': 'hybrid'})), \
                mock.patch.object(module, 'hymt3_request', side_effect=fake_request):
            catalog, report = module.prepare_hymt3_catalog(
                self.tmp, args, rows=[src], model=model, workers=1,
                cache=self.tmp / 'seg-cache.json', server='http://fake', adapter='willplus',
            )

        self.assertEqual('旧日志的封面上写着“观星、巡星”，雾岛安静地翻开了书页。', catalog.exact_map()[src])
        self.assertEqual(0, report['unresolved'])
        self.assertEqual(1, report['stats'].get('retry', 0))
        self.assertEqual(1, report['stats'].get('repair', 0))
        self.assertEqual(5, len(prompts))
        self.assertTrue(any(p.startswith('在以下原文句子语境中：') for p, _ in prompts))

    def test_non_japanese_source_foreign_script_self_translation_works(self):
        module = self.module
        args = self._make_args(workers=1)
        model = self.tmp / 'Hy-MT3-1.8B-Q4_K_M.gguf'
        model.write_bytes(b'fake-model')
        src = '우리는 오래된 “성진반”을 발견했다.'
        prompts = []

        def fake_request(server, prompt, max_tokens=1024, schema=None, *, sampling=None):
            prompts.append(prompt)
            if prompt.startswith('# 任务目标'):
                self.assertNotIn('日文', prompt)
                return json.dumps(['我们发现了古老的“성진반”。'], ensure_ascii=False)
            if '【错误译文（不可采用）】' in prompt:
                self.assertIn('성진반', prompt)
                return '我们找到了古老的“성진반”。'
            if prompt.startswith('在以下原文句子语境中：'):
                self.assertIn('「성진반」', prompt)
                return '星辰盘'
            if prompt.startswith('参考下面的翻译：\n'):
                self.assertIn('성진반 翻译成 星辰盘', prompt)
                return '我们发现了古老的“星辰盘”。'
            raise AssertionError(f'unexpected prompt: {prompt!r}')

        with mock.patch.object(module.glossary_lib, 'build', return_value=([], {'strategy': 'hybrid'})), \
                mock.patch.object(module, 'hymt3_request', side_effect=fake_request):
            catalog, report = module.prepare_hymt3_catalog(
                self.tmp, args, rows=[src], model=model, workers=1,
                cache=self.tmp / 'ko-seg-cache.json', server='http://fake', adapter='willplus',
            )

        self.assertEqual('我们发现了古老的“星辰盘”。', catalog.exact_map()[src])
        self.assertEqual(0, report['unresolved'])
        self.assertEqual(0, report['foreign_script'])
        self.assertEqual(4, len(prompts))

    def test_prompt_leak_in_retry_uses_clean_escape_and_recovery_skips_redundant_batch(self):
        module = self.module
        args = self._make_args(workers=1)
        model = self.tmp / 'Hy-MT3-1.8B-Q4_K_M.gguf'
        model.write_bytes(b'fake-model')
        src = '「急いで橋を渡ろう」'
        calls = []

        def fake_request(server, prompt, max_tokens=1024, schema=None, *, sampling=None):
            calls.append(prompt)
            idx = len(calls)
            if idx == 1:
                self.assertTrue(prompt.startswith('# 任务目标'))
                return json.dumps(['「急いで橋を渡ろう」'], ensure_ascii=False)
            if idx == 2:
                # Step 1 retry leaks prompt marker -> Step 2 must switch to clean Delimiters without negative block
                self.assertIn('【错误译文（不可采用）】', prompt)
                return '【失败原因】请重新翻译'
            if idx == 3:
                self.assertNotIn('【错误译文（不可采用）】', prompt)
                self.assertIn('请重新将以下文本翻译为', prompt)
                return '「急いで过桥吧」'
            if idx == 4:
                # Step 3 plain structured single still fails -> enters recovery pass 1
                self.assertTrue(prompt.startswith('# 任务目标'))
                return json.dumps(['「急いで走过桥」'], ensure_ascii=False)
            if idx == 5:
                # Recovery pass 1 must skip redundant batch and go straight to negative repair with accumulated history
                self.assertIn('【错误译文（不可采用）】', prompt)
                self.assertIn('「急いで过桥吧」', prompt)
                self.assertIn('「急いで走过桥」', prompt)
                return '「快点过桥吧」'
            raise AssertionError(f'unexpected call #{idx}: {prompt!r}')

        with mock.patch.object(module.glossary_lib, 'build', return_value=([], {'strategy': 'hybrid'})), \
                mock.patch.object(module, 'hymt3_request', side_effect=fake_request):
            catalog, report = module.prepare_hymt3_catalog(
                self.tmp, args, rows=[src], model=model, workers=1,
                cache=self.tmp / 'rec-cache.json', server='http://fake', adapter='willplus',
            )

        self.assertEqual('「快点过桥吧」', catalog.exact_map()[src])
        self.assertEqual(0, report['unresolved'])
        self.assertEqual(1, report['stats'].get('recovery_pass', 0))
        self.assertEqual(5, len(calls))

    def test_structured_prompt_injects_newline_constraint_only_for_multiline_batches(self):
        module = self.module
        single_exact = module.hymt3_structured_prompt(['星辰盤が光る', '天文台へ向かう'], 'zh-Hans', exact_newlines=True)
        single_flex = module.hymt3_structured_prompt(['星辰盤が光る', '天文台へ向かう'], 'zh-Hans', exact_newlines=False)
        for prompt in (single_exact, single_flex):
            self.assertNotIn('换行锁定', prompt)
            self.assertNotIn('换行控制', prompt)
            self.assertNotIn('5. ', prompt.split('# 严格约束\n', 1)[1])

        multi_exact = module.hymt3_structured_prompt(['こんにちは', '一行目\n二行目'], 'zh-Hans', exact_newlines=True)
        multi_flex = module.hymt3_structured_prompt(['こんにちは', '一行目\n二行目'], 'zh-Hans', exact_newlines=False)
        self.assertIn('5. 换行锁定：', multi_exact)
        self.assertNotIn('换行控制', multi_exact)
        self.assertIn('5. 换行控制：', multi_flex)
        self.assertNotIn('换行锁定', multi_flex)


if __name__ == '__main__':
    unittest.main()
