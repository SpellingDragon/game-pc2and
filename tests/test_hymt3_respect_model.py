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
        self.assertTrue(module.hymt3_plain_kana('これは日本語'))
        self.assertFalse(module.hymt3_plain_kana('这是中文'))
        self.assertFalse(module.hymt3_plain_kana('阿尔托・莉亚[n]'))
        self.assertEqual(('你好', True), module.hymt3_acceptable('こんにちは', '你好', [], 'zh-Hans'))
        self.assertEqual(('Hello', True), module.hymt3_acceptable('こんにちは', 'Hello', [], 'en'))

        # Chinese-only checks: kana residue and prompt-leak sanity
        for source, target in (
            ('彼は行かない。', '彼は行かない。'),
            ('こんにちは', '修正后译文'),
        ):
            self.assertEqual((target, False), module.hymt3_acceptable(source, target, [], 'zh-Hans'))
            self.assertEqual((target, True), module.hymt3_acceptable(source, target, [], 'en'))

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
        self.assertEqual('hy-mt3-single-v3', module.HYMT3_PIPELINE_VERSION)
        self.assertEqual('glossary=hybrid-v3', glossary.CACHE_IDENTITY)
        args = self._make_args(workers=1)
        rows = ['日本語テスト']
        model = self.tmp / 'Hy-MT3-1.8B-Q4_K_M.gguf'
        model.write_bytes(b'fake-model')
        home = self.tmp / 'home-v3'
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

        self.assertTrue(expected_path.name.startswith('hy-mt3-single-v3-'))
        self.assertEqual('hy-mt3-single-v3', prep_report['pipeline'])
        self.assertEqual('hy-mt3-single-v3', run_result['report']['pipeline'])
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

        self.assertIn('glossary=hybrid-v3', strategy_doc)
        self.assertIn('尊重模型输出', strategy_doc)
        self.assertIn('glossary=hybrid-v3', pipeline_doc)
        self.assertIn('hy-mt3-single-v3', pipeline_doc)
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


if __name__ == '__main__':
    unittest.main()
