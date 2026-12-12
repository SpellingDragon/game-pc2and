"""Glossary strategies: frequency candidates, one-pass cleaning, fallbacks.

Candidate generation is deterministic (document-frequency n-grams); the model
cleaning pass is a single structured request per chunk. Failures degrade to the
rules glossary (or explicit terms) instead of aborting a cold start.
"""
import argparse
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
from tests.test_studio_options_symptom import pc2android  # noqa: E402

ROWS = [
    'ハルカ「おはよう」',
    'ハルカ「行くよ」',
    '天狗の廊下で会った',
    '天狗の廊下は長い',
    # 天狗 and 廊下 also stand on their own here. Nested-independent screening
    # (C-value) keeps a contained string only when enough of its rows are its
    # own, so without these two pairs the shorter terms would be slices of
    # 天狗の廊下 rather than terms in their own right.
    '山の天狗が現れた',
    '天狗は空を飛ぶ',
    '廊下を掃除した',
    '廊下の窓が開いた',
]


class TestFrequencyCandidates(unittest.TestCase):

    def test_document_frequency_keeps_names_and_nouns(self):
        candidates = dict(glossary.frequency_candidates(ROWS))
        self.assertEqual(2, candidates['ハルカ'])
        self.assertIn('天狗', candidates)
        self.assertIn('廊下', candidates)
        self.assertNotIn('の', candidates)

    def test_cleaning_keeps_only_known_candidates(self):
        seen = []

        def request(prompt, max_tokens, schema):
            seen.append(prompt)
            return json.dumps([
                {'source': 'ハルカ', 'target': '遥', 'keep': True},
                {'source': '天狗', 'target': '天狗', 'keep': False},
                {'source': '未知', 'target': '未知', 'keep': True},
            ], ensure_ascii=False)

        kept = glossary.clean_with_model(
            [('ハルカ', 3), ('天狗', 2)], request, '简体中文')
        self.assertEqual([('ハルカ', '遥')], kept)
        self.assertIn('候选术语', seen[0])


class TestHybridBuild(unittest.TestCase):

    def test_hybrid_merges_rules_and_cleaned_terms(self):
        def translate_label(label):
            return '遥'

        def request(prompt, max_tokens, schema):
            return json.dumps([{'source': '天狗', 'target': '天狗大人', 'keep': True}],
                              ensure_ascii=False)

        rows = ['【ハルカ】おはよう', 'ハルカさんが来た'] + ROWS
        built, meta = glossary.build(rows, 'hybrid', translate_label, request, '简体中文')
        sources = {source for source, _ in built}
        self.assertIn('【ハルカ】', sources)
        self.assertNotIn('ハルカさん', sources)
        self.assertIn('天狗', sources)
        self.assertEqual('hybrid', meta['strategy'])
        self.assertGreaterEqual(meta['kept'], 1)

    def test_label_translation_failure_falls_back_to_the_label(self):
        def translate_label(label):
            raise RuntimeError('server down')

        built, _ = glossary.build(['【ハルカ】おはよう'], 'rules', translate_label,
                                  lambda *a: '[]', '简体中文')
        self.assertIn(('【ハルカ】', '【ハルカ】'), built)


class TestGlossaryWiring(unittest.TestCase):

    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix='p2a-glossary-'))
        self.addCleanup(shutil.rmtree, self.tmp, True)
        self.module = pc2android()

    def prepare(self, **overrides):
        args = argparse.Namespace(
            hymt3_settings=overrides.pop('hymt3_settings', {}),
            target_language=overrides.pop('target_language', 'zh-Hans'),
            hymt3_workers=1)
        rows = overrides.pop('rows', ['日本語'])
        server = overrides.pop('server', 'http://fake')
        with mock.patch.object(self.module.glossary_lib, 'build',
                          return_value=([], {'strategy': 'hybrid'})), \
                mock.patch.object(self.module, 'hymt3_request',
                                  side_effect=lambda *a, **k: json.dumps(['日语'], ensure_ascii=False)):
            return self.module.prepare_hymt3_catalog(
                self.tmp, args, rows=rows, server=server,
                cache=self.tmp / 'cache.json', **overrides)

    def test_terms_reach_the_primary_structured_prompt(self):
        prompts = []

        def fake_request(server, prompt, max_tokens=1024, schema=None):
            prompts.append(prompt)
            return json.dumps(['日语'], ensure_ascii=False)

        args = argparse.Namespace(hymt3_settings={}, target_language='zh-Hans', hymt3_workers=1)
        with mock.patch.object(self.module.glossary_lib, 'build',
                          return_value=([], {'strategy': 'hybrid'})), \
                mock.patch.object(self.module, 'hymt3_request', side_effect=fake_request):
            self.module.prepare_hymt3_catalog(
                self.tmp, args, rows=['日本語'], server='http://fake',
                cache=self.tmp / 'cache.json', extra_terms=[('日本語', '日语')])
        self.assertTrue(any('日本語 → 日语' in prompt for prompt in prompts))

    def test_bootstrap_failure_continues_without_model_terms(self):
        args = argparse.Namespace(hymt3_settings={},
                                  target_language='zh-Hans', hymt3_workers=1)
        with mock.patch.object(self.module.glossary_lib, 'build',
                               side_effect=RuntimeError('cleaner down')), \
                mock.patch.object(self.module, 'hymt3_request',
                                  side_effect=lambda *a, **k: json.dumps(['日语'], ensure_ascii=False)):
            catalog, report = self.module.prepare_hymt3_catalog(
                self.tmp, args, rows=['日本語'], server='http://fake',
                cache=self.tmp / 'cache.json')
        self.assertEqual({'日本語': '日语'}, catalog.exact_map())
        self.assertTrue(report['glossary']['failed'])
        self.assertTrue(any('bootstrap failed' in item for item in self.module.REMEDIATION))


    def test_hint_terms_keep_proper_nouns_only(self):
        terms = [('日高', '日高'), ('コイン', '硬币'), ('催眠', '催眠'), ('【男子】', '【男子】'),
                 ('Silver Crown', '银冠'), ('Орден Зари', '黎明教团'), ('hello', '你好'),
                 ('привет', '你好'), ('星', '星'), ('・アイ', '艾'), ('ー星辰', '星辰')]
        self.assertEqual([('日高', '日高'), ('コイン', '硬币'), ('催眠', '催眠'),
                          ('【男子】', '【男子】'), ('Silver Crown', '银冠'),
                          ('Орден Зари', '黎明教团')], glossary.hint_terms(terms))

    def test_cache_identity_includes_model_language_pivot_and_strategy(self):
        keys = {}
        for label, overrides in (
            ('base', {}),
            ('model', {'model': Path('other.gguf')}),
            ('language', {'target_language': 'en'}),
            ('pivot', {'hymt3_settings': {'pivot_language': 'en'}}),
        ):
            _, report = self.prepare(**overrides)
            keys[label] = report['content_key']
        self.assertEqual(len(set(keys.values())), len(keys), keys)


if __name__ == '__main__':
    unittest.main()
