"""Contract tests for 00-glossary-no-hardcoding: respect model output, no hardcoded glossaries."""
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / 'skills' / 'pc2android' / 'scripts'
for entry in (ROOT, SCRIPTS):
    if str(entry) not in sys.path:
        sys.path.insert(0, str(entry))

import glossary  # noqa: E402


class TestGlossaryNoHardcoding(unittest.TestCase):

    def test_build_respects_model_labels_without_hardcoded_terms(self):
        rows = [
            '【男子】こんにちは',
            '【女子】おはよう',
            '【男子１】こちらです',
            '日高さんが来た。',
            '若旦那、多分そうです。',
            '父さんと姉さんが待っている。',
        ]
        replies = {
            '【男子】': '【男子】',
            '【女子】': '【女子】',
            '【男子１】': '【男子１】',
        }
        seen_labels = []

        def translate_label(label, contexts):
            seen_labels.append(label)
            return replies[label]

        for strategy in ('rules', 'hybrid'):
            built, meta = glossary.build(
                rows, strategy, translate_label, lambda *args: '[]', '简体中文',
            )
            mapping = dict(built)
            self.assertEqual('【男子】', mapping.get('【男子】'), f'{strategy} rewrote 男子 label')
            self.assertEqual('【女子】', mapping.get('【女子】'), f'{strategy} rewrote 女子 label')
            self.assertEqual('【男子１】', mapping.get('【男子１】'), f'{strategy} rewrote fullwidth digit')
            for forbidden in (
                '日高さん', '若旦那', '多分', 'たぶん', 'きっと', 'やはり',
                'やっぱり', '本当に', 'すごく', 'ちょっと', 'ずっと', 'もっと',
                '全然', '父さん', '姉さん',
            ):
                self.assertNotIn(forbidden, mapping, f'hardcoded term leaked under {strategy}: {forbidden}')
            self.assertEqual(3, meta['rules'], f'expected only 3 speaker labels in rules layer: {meta}')
        self.assertEqual(6, len(seen_labels))

    def test_label_failure_falls_back_and_hardcoded_symbols_removed(self):
        def failing_label(label, contexts):
            raise RuntimeError('model server unavailable')

        first, _ = glossary.build(
            ['【男子】こんにちは'], 'rules', failing_label, lambda *args: '[]', '简体中文',
        )
        second, _ = glossary.build(
            ['【男子】こんにちは'], 'rules', failing_label, lambda *args: '[]', '简体中文',
        )
        self.assertEqual([('【男子】', '【男子】')], first)
        self.assertEqual(first, second)
        self.assertFalse(hasattr(glossary, 'normalize_labels'), 'normalize_labels must be removed')
        self.assertNotIn('normalize_labels', glossary.__all__)
        self.assertFalse(hasattr(glossary, '_names'), '_names honorific extractor must be removed')

    def test_is_hint_term_uses_structural_rules_without_stoplist(self):
        self.assertFalse(hasattr(glossary, 'PROPER_NOUN_STOPLIST'), 'PROPER_NOUN_STOPLIST must be removed')
        for valid in (
            '【男子】',
            '私立星見学園高等部',
            'ヴァルプルギス・ナイト',
            '天狗の回廊跡',
            'Silver Crown',
            'Орден Зари',
            '은빛 왕관',
            'Anna',
            'ナナミ',
            'アリア',
            '本当',
            '時間',
            '自分',
        ):
            self.assertTrue(glossary.is_hint_term(valid), f'structural term rejected: {valid}')

    def test_is_hint_term_rejects_malformed_and_overlong_shapes(self):
        for invalid in (
            '',
            '星',
            'hello',
            'привет',
            'a',
            '【】',
            '蒼穹聖域幻想魔導書庫管理機構本部',
            '・・・',
            'ーーー',
            'ー・ー',
            '・アイ',
            'アイ・',
            'ー星辰',
            'Silver  Crown',
            'ぬぬ',
            'るるる',
            'ぺぺぺ',
            'ぽぺぺぺ',
            'ぬぽぬぬ',
            '星見ぬぬぬぬ',
            'Goooal',
            'AAA',
        ):
            self.assertFalse(glossary.is_hint_term(invalid), f'invalid shape accepted: {invalid}')

    def test_cache_identity_v3_and_cleaning_fallback_preserves_labels(self):
        self.assertEqual('glossary=hybrid-v5', glossary.CACHE_IDENTITY)
        self.assertEqual(14, glossary.MAX_NGRAM)
        self.assertEqual(14, glossary.HINT_MAX_KANJI_LEN)
        self.assertEqual(150, glossary.MAX_CANDIDATES)
        self.assertEqual(glossary.MAX_CANDIDATES, glossary.TOP_K)

        rows = [
            '【男子】星辰盤が光る。',
            '【男子】星辰盤を見つけた。',
            '日高さんが星辰盤を調べる。',
        ]

        def failing_cleaner(prompt, max_tokens, schema):
            raise RuntimeError('cleaner offline')

        built, meta = glossary.build(rows, 'hybrid', lambda label, contexts: label, failing_cleaner, '简体中文')
        self.assertEqual([('【男子】', '【男子】')], built)
        self.assertTrue(meta.get('cleaning_failed'))
        self.assertEqual(0, meta['kept'])
        self.assertEqual(1, meta['rules'])
        self.assertEqual(glossary.MAX_NGRAM, meta['max_ngram'])
        self.assertGreater(meta['unigram_vocab'], 0)
        self.assertIn('raw_candidates', meta)
        self.assertIn('filtered_candidates', meta)

    def test_build_drops_unknown_cleaned_sources_and_keeps_label_on_error(self):
        rows = [
            '【男子】星辰盤が光る。',
            '【男子】星辰盤を見つけた。',
            '星辰盤を祭壇に置く。',
        ]

        def cleaner(prompt, max_tokens, schema):
            return (
                '[{"source":"捏造詞","target":"伪词","keep":true},'
                '{"source":"星辰盤","target":"星辰盘","keep":true}]'
            )

        first, meta = glossary.build(rows, 'hybrid', lambda label, contexts: label, cleaner, '简体中文')
        second, _ = glossary.build(rows, 'hybrid', lambda label, contexts: label, cleaner, '简体中文')
        self.assertEqual(first, second)
        mapping = dict(first)
        self.assertNotIn('捏造詞', mapping)
        self.assertEqual('星辰盘', mapping.get('星辰盤'))
        self.assertEqual('【男子】', mapping.get('【男子】'))
        self.assertFalse(meta.get('cleaning_failed', False))

    def test_clean_with_model_enforces_target_script_orthogonality(self):
        candidates = [
            ('星辰盤', 12),
            ('ぼぬ', 10),
            ('プヌ', 10),
            ('ゾルム', 10),
            ('メノラ', 10),
            ('Silver Crown', 8),
            ('ビタミンA', 8),
        ]

        def zh_cleaner(prompt, max_tokens, schema):
            return (
                '[{"source":"星辰盤","target":"星辰盘","keep":true},'
                '{"source":"ぼぬ","target":"bonu","keep":true},'
                '{"source":"プヌ","target":"闪punu","keep":true},'
                '{"source":"ゾルム","target":"zorumu","keep":true},'
                '{"source":"メノラ","target":"メノラ","keep":true},'
                '{"source":"Silver Crown","target":"Silver Crown","keep":true},'
                '{"source":"ビタミンA","target":"维生素A","keep":true}]'
            )

        kept_zh = dict(glossary.clean_with_model(candidates, zh_cleaner, '简体中文'))
        self.assertEqual('星辰盘', kept_zh.get('星辰盤'))
        self.assertEqual('Silver Crown', kept_zh.get('Silver Crown'))
        self.assertEqual('维生素A', kept_zh.get('ビタミンA'))
        for dropped in ('ぼぬ', 'プヌ', 'ゾルム', 'メノラ'):
            self.assertNotIn(dropped, kept_zh, f'invalid script target survived zh cleaning: {dropped}')

        def en_cleaner(prompt, max_tokens, schema):
            return (
                '[{"source":"星辰盤","target":"Star Dial","keep":true},'
                '{"source":"メノラ","target":"星辰盤","keep":true},'
                '{"source":"ゾルム","target":"...","keep":true}]'
            )

        kept_en = dict(glossary.clean_with_model(candidates, en_cleaner, 'English'))
        self.assertEqual({'星辰盤': 'Star Dial'}, kept_en)


if __name__ == '__main__':
    unittest.main()
