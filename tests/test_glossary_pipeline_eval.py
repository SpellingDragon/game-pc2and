"""Pipeline wiring, eval metrics, and docs contract tests for glossary-local-specificity."""
import argparse
import hashlib
import inspect
import json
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

import glossary  # noqa: E402
import glossary_eval  # noqa: E402
import workbook_template  # noqa: E402
from tests.test_studio_options_symptom import pc2android  # noqa: E402


class TestPipelineCacheIdentity(unittest.TestCase):

    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix='p2a-glossary-pipe-'))
        self.addCleanup(shutil.rmtree, self.tmp, True)
        self.module = pc2android()

    def _make_args(self):
        return argparse.Namespace(
            hymt3_settings={},
            target_language='zh-Hans',
            hymt3_workers=1,
            hymt3_model=None,
            hymt3_cache=None,
            hymt3_server=None,
            hymt3_model_url=None,
            hymt3_pivot=None,
            hymt3_limit=0,
        )

    def _fake_settings(self, model_path):
        return {
            'model': model_path,
            'model_url': None,
            'workers': 1,
            'workers_explicit': True,
            'target_language': 'zh-Hans',
            'pivot_language': None,
            'cache': None,
            'server': 'http://fake',
            'limit': 0,
        }

    def test_cache_identity_uses_glossary_single_source(self):
        args = self._make_args()
        rows = ['日本語テスト']
        model = self.tmp / 'Hy-MT3-1.8B.gguf'
        model.write_bytes(b'fake-model')
        home = self.tmp / 'home'
        expected_inputs = rows + [
            'language=zh-Hans',
            'pivot=',
            f'model={model.name}',
            glossary.CACHE_IDENTITY,
        ]
        expected_key = workbook_template.content_cache_key(expected_inputs)

        with mock.patch.object(self.module.hymt3_settings, 'pc2android_home', return_value=home), \
                mock.patch.object(self.module.glossary_lib, 'build',
                                  return_value=([], {'strategy': 'hybrid'})), \
                mock.patch.object(self.module, 'hymt3_request',
                                  side_effect=lambda *a, **k: json.dumps(['日语测试'], ensure_ascii=False)), \
                mock.patch.object(self.module.hymt3_settings, 'load_settings', return_value={}), \
                mock.patch.object(self.module.hymt3_settings, 'resolve_settings',
                                  return_value=self._fake_settings(model)):
            expected_path = self.module.hymt3_cache_path(expected_inputs)
            _, prep_report = self.module.prepare_hymt3_catalog(
                self.tmp, args, rows=rows, model=model, server='http://fake')
            self.assertTrue(expected_path.is_file(), 'prepare_hymt3_catalog did not write default v2 cache')
            run_result = self.module.run_hymt3_translation(
                self.tmp, rows, args, translator=lambda text: '日语测试',
                downloader=lambda target, sources: model, adapter_name='qlie')
            run_result_again = self.module.run_hymt3_translation(
                self.tmp, rows, args, translator=lambda text: '日语测试',
                downloader=lambda target, sources: model, adapter_name='qlie')

        self.assertEqual(expected_key, prep_report['content_key'])
        self.assertEqual(expected_key, run_result['report']['content_key'])
        self.assertEqual(expected_path, Path(run_result['cache']))
        self.assertEqual(Path(run_result['cache']), Path(run_result_again['cache']))

        # Cleaning failure inside glossary.build keeps rules terms and emits remediation (r4 B1)
        clean_rows = ['【ハルカ】おはよう', 'ハルカ「行くよ」', 'ハルカ「待つよ」']
        self.module.REMEDIATION.clear()

        def failing_request(server, prompt, max_tokens=1024, schema=None):
            if '候选术语' in prompt:
                raise RuntimeError('cleaner offline')
            if '说话人标签' in prompt:
                return '遥'
            return json.dumps(['【遥】早安', '遥「走吧」', '遥「等等」'], ensure_ascii=False)

        with mock.patch.object(self.module.hymt3_settings, 'pc2android_home', return_value=self.tmp / 'home-clean'), \
                mock.patch.object(self.module, 'hymt3_request', side_effect=failing_request):
            _, clean_report = self.module.prepare_hymt3_catalog(
                self.tmp, args, rows=clean_rows, model=model, server='http://fake')
        self.assertTrue(clean_report['glossary'].get('cleaning_failed'))
        self.assertGreater(clean_report['glossary'].get('rules', 0), 0)
        self.assertTrue(
            any('hymt3 glossary cleaning failed' in item for item in self.module.REMEDIATION),
            f'missing cleaning_failed remediation: {self.module.REMEDIATION}',
        )

    def test_legacy_cache_identity_literal_absent_and_isolated(self):
        source_text = (SCRIPTS / 'pc2android.py').read_text(encoding='utf-8')
        self.assertFalse("'glossary=hybrid'" in source_text, "legacy single-quoted 'glossary=hybrid' remains")
        self.assertFalse('"glossary=hybrid"' in source_text, 'legacy double-quoted "glossary=hybrid" remains')
        self.assertGreaterEqual(source_text.count('glossary_lib.CACHE_IDENTITY'), 2)

        args = self._make_args()
        rows = ['日本語テスト']
        model = self.tmp / 'Hy-MT3-1.8B.gguf'
        model.write_bytes(b'fake-model')
        home = self.tmp / 'home-iso'
        legacy_inputs = rows + ['language=zh-Hans', 'pivot=', f'model={model.name}', 'glossary=hybrid']

        with mock.patch.object(self.module.hymt3_settings, 'pc2android_home', return_value=home):
            legacy_path = self.module.hymt3_cache_path(legacy_inputs)
            legacy_path.parent.mkdir(parents=True, exist_ok=True)
            legacy_bytes = json.dumps({'日本語テスト': '旧缓存译文'}, ensure_ascii=False).encode('utf-8')
            legacy_path.write_bytes(legacy_bytes)
            legacy_sha = hashlib.sha256(legacy_bytes).hexdigest()

            with mock.patch.object(self.module.glossary_lib, 'build',
                                   return_value=([], {'strategy': 'hybrid'})), \
                    mock.patch.object(self.module, 'hymt3_request',
                                      side_effect=lambda *a, **k: json.dumps(['新译文'], ensure_ascii=False)), \
                    mock.patch.object(self.module.hymt3_settings, 'load_settings', return_value={}), \
                    mock.patch.object(self.module.hymt3_settings, 'resolve_settings',
                                      return_value=self._fake_settings(model)):
                _, prep_v2 = self.module.prepare_hymt3_catalog(
                    self.tmp, args, rows=rows, model=model, server='http://fake')
                run_v2 = self.module.run_hymt3_translation(
                    self.tmp, rows, args, translator=lambda text: '新译文',
                    downloader=lambda target, sources: model, adapter_name='qlie')
                self.assertEqual(prep_v2['content_key'], run_v2['report']['content_key'])
                self.assertNotEqual(legacy_path, Path(run_v2['cache']))
                # Legacy cache file stays byte-identical and isolated
                self.assertEqual(legacy_sha, hashlib.sha256(legacy_path.read_bytes()).hexdigest())

                # Mutating glossary.CACHE_IDENTITY shifts both entry points identically
                with mock.patch.object(self.module.glossary_lib, 'CACHE_IDENTITY', 'glossary=hybrid-v99'):
                    _, prep_v99 = self.module.prepare_hymt3_catalog(
                        self.tmp, args, rows=rows, model=model, server='http://fake')
                    run_v99 = self.module.run_hymt3_translation(
                        self.tmp, rows, args, translator=lambda text: '新译文',
                        downloader=lambda target, sources: model, adapter_name='qlie')
                self.assertEqual(prep_v99['content_key'], run_v99['report']['content_key'])
                self.assertNotEqual(prep_v2['content_key'], prep_v99['content_key'])
                self.assertNotEqual(Path(run_v2['cache']), Path(run_v99['cache']))


class TestGlossaryEvalMetrics(unittest.TestCase):

    def test_eval_score_reports_precision_and_long_term_stats(self):
        rows = [
            '昨日、私立星見学園高等部へ向かう。解析室で星辰盤が光る。',
            '朝に私立星見学園高等部の門前で待つ。祭壇に星辰盤を拾う。',
            '皆と私立星見学園高等部で発見した。書庫から星辰盤が共鳴する。',
            '実は私立星見学園高等部が封鎖された。鞄の中に星辰盤を調べる。',
        ]
        gold = {'私立星見学園高等部': '私立星见学园高等部', '星辰盤': '星辰盘'}
        candidates = glossary.frequency_candidates(rows)
        cand_sources = {src for src, _ in candidates}
        expected_precision = round(len(set(gold) & cand_sources) / max(len(cand_sources), 1), 4)
        expected_long = sum(1 for src in cand_sources if len(src) > 6)
        expected_ratio = round(expected_long / max(len(cand_sources), 1), 4)

        result = glossary_eval.score(rows, gold, None, 'hybrid', None)
        for existing_key in ('strategy', 'rows', 'gold', 'candidates', 'candidate_recall', 'glossary', 'meta'):
            self.assertIn(existing_key, result)
        self.assertEqual(expected_precision, result['candidate_precision'])
        self.assertEqual(expected_long, result['long_candidates'])
        self.assertEqual(expected_ratio, result['long_candidate_ratio'])
        self.assertGreater(result['candidate_precision'], 0.0)
        self.assertGreaterEqual(result['long_candidates'], 1)
        # mine_silver default top_k tracks glossary.MAX_CANDIDATES
        self.assertEqual(
            glossary.MAX_CANDIDATES,
            inspect.signature(glossary_eval.mine_silver).parameters['top_k'].default,
        )
        # Deterministic rerun
        self.assertEqual(result, glossary_eval.score(rows, gold, None, 'hybrid', None))

    def test_eval_handles_empty_gold_and_missing_table_safely(self):
        empty_gold = glossary_eval.score(['解析室で星辰盤が起動した', '書庫から星辰盤を停止させる'], {}, None, 'hybrid', None)
        self.assertEqual(0.0, empty_gold['candidate_precision'])
        self.assertEqual(0.0, empty_gold['candidate_recall'])
        empty_rows = glossary_eval.score([], {'星辰盤': '星辰盘'}, None, 'hybrid', None)
        self.assertEqual(0.0, empty_rows['candidate_precision'])
        self.assertEqual(0, empty_rows['long_candidates'])
        self.assertEqual(0.0, empty_rows['long_candidate_ratio'])
        missing = '/tmp/nonexistent-pc2and-glossary-table.tsv'
        with mock.patch.object(sys, 'argv', ['glossary_eval.py', '--table', missing]):
            with self.assertRaises(FileNotFoundError):
                glossary_eval.main()


class TestDocsContract(unittest.TestCase):

    def test_docs_describe_local_specificity_and_eval_aggregates(self):
        strategy_doc = (ROOT / 'docs' / 'glossary-strategy.md').read_text(encoding='utf-8')
        pipeline_doc = (ROOT / 'docs' / 'translation-pipeline.md').read_text(encoding='utf-8')
        self.assertIn('单字', strategy_doc)
        self.assertIn('特异性', strategy_doc)
        self.assertIn(str(glossary.MAX_NGRAM), strategy_doc)
        self.assertIn('candidate_precision', strategy_doc)
        self.assertIn('0.0867', strategy_doc)
        self.assertIn('0.0733', strategy_doc)
        self.assertIn(glossary.CACHE_IDENTITY, pipeline_doc)

    def test_docs_do_not_reference_external_lexicon_dependency(self):
        reqs = (ROOT / 'requirements.txt').read_text(encoding='utf-8').lower()
        for pkg in ('wordfreq', 'jieba', 'janome', 'fugashi', 'sudachipy'):
            self.assertNotIn(pkg, reqs)
        strategy_doc = (ROOT / 'docs' / 'glossary-strategy.md').read_text(encoding='utf-8')
        self.assertIn('零外部词典', strategy_doc)


if __name__ == '__main__':
    unittest.main()
