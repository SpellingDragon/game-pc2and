import importlib.util
import json
import tempfile
import unittest
import zipfile
from pathlib import Path
from types import SimpleNamespace
from unittest import mock
from xml.sax.saxutils import escape


ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / 'skills/pc2android/scripts/pc2android.py'
SPEC = importlib.util.spec_from_file_location('pc2android', SCRIPT)
pc2android = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(pc2android)


def write_workbook(path, pairs):
    strings = []
    indexes = {}
    for source, target in pairs:
        for value in (source, target):
            if value not in indexes:
                indexes[value] = len(strings)
                strings.append(value)
    shared = ['<?xml version="1.0" encoding="UTF-8"?>']
    shared.append('<sst xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main" count="{}" uniqueCount="{}">'.format(len(strings) * len(pairs), len(strings)))
    for value in strings:
        shared.append('<si><t xml:space="preserve">{}</t></si>'.format(escape(value)))
    shared.append('</sst>')
    rows = ['<?xml version="1.0" encoding="UTF-8"?>']
    rows.append('<worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main"><sheetData>')
    for index, (source, target) in enumerate(pairs, 1):
        rows.append('<row r="{0}"><c r="A{0}" t="s"><v>{1}</v></c><c r="B{0}" t="s"><v>{2}</v></c></row>'.format(index, indexes[source], indexes[target]))
    rows.append('</sheetData></worksheet>')
    with zipfile.ZipFile(path, 'w') as archive:
        archive.writestr('xl/sharedStrings.xml', ''.join(shared))
        archive.writestr('xl/worksheets/sheet1.xml', ''.join(rows))


class HyMt3TranslationTests(unittest.TestCase):
    def test_workbook_can_include_unchanged_and_empty_targets(self):
        with tempfile.TemporaryDirectory() as temporary:
            workbook = Path(temporary) / '文本对照.xlsx'
            write_workbook(workbook, [('日本語', '中文'), ('同じ', '同じ'), ('空', '')])
            self.assertEqual(
                pc2android.load_translation_workbook(workbook),
                {'日本語': '中文'},
            )
            self.assertEqual(
                pc2android.load_translation_workbook(workbook, include_unchanged=True),
                {'日本語': '中文', '同じ': '同じ', '空': ''},
            )

    def test_markup_validation_preserves_tags_placeholders_and_newlines(self):
        source = '[c,$FFFFFFDD][rc,$FFFFFFDD]%s\n日本語'
        self.assertTrue(pc2android.validate_hymt3_translation(source, '[c,$FFFFFFDD][rc,$FFFFFFDD]%s\n中文')[0])
        self.assertFalse(pc2android.validate_hymt3_translation(source, '%s\n中文')[0])
        self.assertFalse(pc2android.validate_hymt3_translation(source, '[c,$FFFFFFDD][rc,$FFFFFFDD]%s中文')[0])
        restored = pc2android.restore_hymt3_markup(
            '[rb,春風駘蕩,しゅんぷうたいとう]小春日和',
            '[rb,春风駘蕩,しゅんぷうたいとう]春日暖阳',
        )
        self.assertEqual(restored, '[rb,春風駘蕩,しゅんぷうたいとう]春日暖阳')

    def test_ruby_source_is_flattened_and_terminology_is_enforced(self):
        self.assertEqual(
            pc2android.prepare_hymt3_source('かたわらに、[rb,付箋,ふせん]とメモ帳。'),
            'かたわらに、付箋とメモ帳。',
        )
        glossary = [('日高さん', '日高同学')]
        self.assertEqual(
            pc2android.enforce_hymt3_glossary('日高先生が歩いた。', glossary),
            '日高同学が歩いた。',
        )

    def test_negative_and_obligation_checks_avoid_common_false_positives(self):
        glossary = []
        target, ok, negative = pc2android.hymt3_acceptable(
            '何をしたのか全部しゃべること、という約束は、破らなければならない。',
            '必须遵守“把所做的一切都说出来”这一约定，绝不可违背。',
            glossary,
        )
        self.assertTrue(ok)
        self.assertFalse(negative)
        target, ok, negative = pc2android.hymt3_acceptable(
            'その彼女に、催眠術をかけることができたら……驚いてくれるんじゃないかな。',
            '如果能对她施展催眠术的话……大家应该也会更加惊讶吧。',
            glossary,
        )
        self.assertTrue(ok)
        self.assertFalse(negative)
        # 「〜ではないか」 is rhetorical; 「しまいます」 is completive, not まい.
        target, ok, negative = pc2android.hymt3_acceptable(
            'お前達の知りたい事は多い、その全てに答えてやろうではないか',
            '你们想知道的事情很多，就让我来一一回答吧',
            glossary,
        )
        self.assertTrue(ok)
        self.assertFalse(negative)
        target, ok, negative = pc2android.hymt3_acceptable(
            '\u3000大きな声を出したら……お父さんの部下が来てしまいます……♪」',
            '要是大声嚷嚷……爸爸的手下会过来的……♪」',
            glossary,
        )
        self.assertTrue(ok)
        self.assertFalse(negative)
        # 「ちまう」 is a colloquial completive, not the まい conjecture;
        # 「〜ないと＋引用動詞」 quotes a wish, it is not an obligation.
        target, ok, negative = pc2android.hymt3_acceptable(
            '\u3000また不覚を取っちまいましたよぉ……',
            '又栽了个跟头啊……',
            glossary,
        )
        self.assertTrue(ok)
        self.assertFalse(negative)
        target, ok, negative = pc2android.hymt3_acceptable(
            '「だってサンプル様、俺の話は聞きたくもないと仰いますし……',
            '“因为塞雷斯大人也说了，根本不想看我这个……',
            glossary,
        )
        self.assertTrue(ok)
        self.assertFalse(negative)

    def test_confidence_classifies_selective_upgrade_candidates(self):
        glossary = []
        high = pc2android.hymt3_translation_confidence('日本語', '中文', glossary)
        self.assertGreaterEqual(high['score'], 0.9)
        self.assertFalse(high['upgrade'])
        markup = pc2android.hymt3_translation_confidence('[c]日本語', '中文', glossary)
        self.assertTrue(markup['upgrade'])
        self.assertIn('markup', markup['reasons'])
        kana = pc2android.hymt3_translation_confidence('ひらがな', 'ひらがな', glossary)
        self.assertTrue(kana['upgrade'])
        self.assertIn('kana_residue', kana['reasons'])
        negative = pc2android.hymt3_translation_confidence('何もない', '有什么', glossary)
        self.assertTrue(negative['upgrade'])
        self.assertIn('negative_or_obligation', negative['reasons'])
        proper_name = pc2android.hymt3_translation_confidence('【柳】', '【柳】', glossary)
        self.assertFalse(proper_name['upgrade'])
        short = pc2android.hymt3_translation_confidence('日本語のテキストです。', '中', glossary)
        self.assertTrue(short['upgrade'])
        self.assertIn('length_ratio_extreme', short['reasons'])
        numeric = pc2android.hymt3_translation_confidence('２人', '3人', glossary)
        self.assertTrue(numeric['upgrade'])
        self.assertIn('numeric_mismatch', numeric['reasons'])
        chinese_number = pc2android.hymt3_translation_confidence('４人', '四个人', glossary)
        self.assertFalse(chinese_number['upgrade'])
        glossary_variant = pc2android.hymt3_translation_confidence(
            '若旦那', '年轻旦那', [('若旦那', '小少爷')],
        )
        self.assertTrue(glossary_variant['upgrade'])
        self.assertIn('glossary_variant', glossary_variant['reasons'])
        inconsistent = pc2android.hymt3_translation_confidence(
            'これは日本語の長いテキストです。', '这是一段很长的日文文本。', glossary,
            agreement=0.70,
        )
        self.assertTrue(inconsistent['upgrade'])
        self.assertIn('low_self_consistency', inconsistent['reasons'])
        consistent = pc2android.hymt3_translation_confidence(
            'これは日本語の長いテキストです。', '这是一段很长的日文文本。', glossary,
            agreement=0.95,
        )
        self.assertFalse(consistent['upgrade'])
        tone = pc2android.hymt3_translation_confidence(
            '「夜空に星が瞬く、幻想的な景色だった……」',
            '星星在夜空中闪烁，景色如梦似幻……',
            glossary,
            agreement=0.80,
        )
        self.assertTrue(tone['signals']['tone_sensitive'])
        self.assertFalse(tone['upgrade'])

    def test_repair_prompt_can_include_second_reference(self):
        prompt = pc2android.hymt3_repair_prompt(
            '日本語', '中文', '', alternate='第二译文',
        )
        self.assertIn('【第二参考译文】\n第二译文', prompt)
        self.assertIn('不要只做同义改写', prompt)
        styled = pc2android.hymt3_repair_prompt('日本語', '中文', '', style=True)
        self.assertIn('保留人物身份、人物关系、时代感与场景氛围', styled)

    def test_request_uses_response_format_and_no_think_mode(self):
        class Response:
            def __enter__(self):
                return self

            def __exit__(self, *args):
                return False

            def read(self):
                return json.dumps({'choices': [{'message': {'content': '["中文"]'}}]}).encode()

        schema = {'type': 'array', 'items': {'type': 'string'}, 'minItems': 1, 'maxItems': 1}
        with mock.patch('urllib.request.urlopen', return_value=Response()) as opened:
            result = pc2android.hymt3_request('http://127.0.0.1:18080', 'prompt', 256, schema)
        self.assertEqual(result, '["中文"]')
        payload = json.loads(opened.call_args.args[0].data)
        self.assertEqual(payload['response_format'], {'type': 'json_schema', 'schema': schema})
        self.assertNotIn('json_schema', payload)
        self.assertEqual(payload['chat_template_kwargs']['reasoning_effort'], 'no_think')

    def test_marked_text_uses_delimiters_template(self):
        plain = pc2android.hymt3_prompt_for_language('こんにちは', 'zh-Hans')
        self.assertIn('注意只需要输出翻译后的结果', plain)
        self.assertNotIn('保留等量的分隔符', plain)
        marked = pc2android.hymt3_prompt_for_language('[c]こんにちは[/c]', 'zh-Hans')
        self.assertIn('保留等量的分隔符，绝对不可遗漏、转义或翻译该符号', marked)
        self.assertTrue(marked.endswith('[c]こんにちは[/c]'))
        retry = pc2android.hymt3_retry_prompt('[c]こんにちは[/c]', '参考', False, 'zh-Hans')
        self.assertIn('保留等量的分隔符', retry)
        self.assertNotIn('【补充要求】', retry)
        negative = pc2android.hymt3_retry_prompt('こんにちは', '参考', True, 'zh-Hans')
        self.assertIn('【补充要求】', negative)
        self.assertIn('参考下面的翻译', negative.split('【补充要求】')[0])

    def test_structured_prompt_injects_history_before_data(self):
        prompt = pc2android.hymt3_structured_prompt(
            ['現在の文'], 'zh-Hans', history=['一つ前の文', '二つ前の文'])
        self.assertIn('# 历史前文（仅用于理解指代与语气）', prompt)
        self.assertIn('"history"', prompt)
        self.assertIn('"do_not_translate": true', prompt)
        self.assertIn('"role": "context"', prompt)
        self.assertIn('一つ前の文', prompt)
        self.assertLess(prompt.index('# 历史前文'), prompt.index('# 数据输入'))
        without = pc2android.hymt3_structured_prompt(['現在の文'], 'zh-Hans')
        self.assertNotIn('# 历史前文', without)

    def test_stage_uses_single_model_and_writes_report(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            source = root / 'source'
            source.mkdir()
            workbook = source / '文本对照.xlsx'
            write_workbook(workbook, [('日本語', '中文'), ('同じ', '同じ')])
            destination = root / 'staged'
            destination.mkdir()
            args = SimpleNamespace(
                hymt3_limit=None,
                hymt3_cache=root / 'cache.json',
                hymt3_model=root / 'model.gguf',
                hymt3_workers=2,
                hymt3_server='http://18',
            )

            def fake_request(server, prompt, max_tokens=1024, schema=None):
                if prompt.startswith('# 任务目标'):
                    return '["中文", "相同"]'
                return '中文'

            with mock.patch.object(pc2android.glossary_lib, 'build',
                          return_value=([], {'strategy': 'hybrid'})), \
                    mock.patch.object(pc2android, 'hymt3_request', side_effect=fake_request):
                catalog, report = pc2android.prepare_hymt3_catalog(source, args)
            self.assertEqual(len(catalog.units), 2)
            self.assertEqual(catalog.exact_map(), {'日本語': '中文', '同じ': '相同'})
            self.assertEqual(report['engine'], 'hymt3')
            self.assertEqual(report['pipeline'], 'hy-mt3-single-v2')
            self.assertEqual(report['entries'], 2)
            self.assertEqual(report['localization']['schema_version'], 1)
            self.assertEqual(report['localization']['adapter'], 'qlie')
            self.assertEqual(report['localization']['locale'], 'zh-Hans')
            self.assertEqual(report['license'], 'Apache-2.0')
            self.assertEqual(report['models'], {'primary': 'model.gguf'})
            cache = json.loads((root / 'cache.json').read_text(encoding='utf-8'))
            self.assertEqual(cache, catalog.exact_map())

    def test_stage_reuses_final_cache_checkpoint(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            source = root / 'source'
            source.mkdir()
            workbook = source / '文本对照.xlsx'
            write_workbook(workbook, [('日本語', '中文'), ('同じ', '同じ')])
            cache_path = root / 'cache.json'
            cache_path.write_text(json.dumps({'日本語': '中文'}, ensure_ascii=False), encoding='utf-8')
            destination = root / 'staged'
            destination.mkdir()
            args = SimpleNamespace(
                hymt3_limit=None,
                hymt3_cache=cache_path,
                hymt3_model=root / 'model.gguf',
                hymt3_workers=2,
                hymt3_server='http://18',
            )
            structured = []

            def fake_request(server, prompt, max_tokens=1024, schema=None):
                if prompt.startswith('# 任务目标'):
                    structured.append(json.loads(prompt.split('# 数据输入\n', 1)[1]))
                    return '["相同"]'
                return '中文'

            with mock.patch.object(pc2android.glossary_lib, 'build',
                          return_value=([], {'strategy': 'hybrid'})), \
                    mock.patch.object(pc2android, 'hymt3_request', side_effect=fake_request):
                catalog, _ = pc2android.prepare_hymt3_catalog(source, args)
            self.assertEqual(len(catalog.units), 2)
            self.assertEqual(structured, [['同じ']])
            self.assertEqual(catalog.exact_map(), {'日本語': '中文', '同じ': '相同'})

    def test_complete_cache_builds_without_model_server(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            source = root / 'source'
            source.mkdir()
            workbook = source / '文本对照.xlsx'
            write_workbook(workbook, [('日本語', '中文')])
            cache_path = root / 'cache.json'
            cache_path.write_text(json.dumps({'日本語': '中文'}, ensure_ascii=False), encoding='utf-8')
            destination = root / 'staged'
            destination.mkdir()
            args = SimpleNamespace(
                hymt3_limit=None,
                hymt3_cache=cache_path,
                hymt3_model=root / 'missing.gguf',
                hymt3_workers=2,
                hymt3_server=None,
            )
            with mock.patch.object(pc2android, 'start_hymt3_server') as start_server, \
                    mock.patch.object(pc2android.glossary_lib, 'build') as bootstrap, \
                    mock.patch.object(pc2android, 'hymt3_request') as request:
                catalog, _ = pc2android.prepare_hymt3_catalog(source, args)
            self.assertEqual(len(catalog.units), 1)
            start_server.assert_not_called()
            bootstrap.assert_not_called()
            request.assert_not_called()
            self.assertEqual(catalog.exact_map(), {'日本語': '中文'})

    def test_stage_survives_single_request_failure(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            source = root / 'source'
            source.mkdir()
            workbook = source / '文本对照.xlsx'
            write_workbook(workbook, [('日本語', '中文')])
            destination = root / 'staged'
            destination.mkdir()
            args = SimpleNamespace(
                hymt3_limit=None,
                hymt3_cache=root / 'cache.json',
                hymt3_model=root / 'model.gguf',
                hymt3_workers=2,
                hymt3_server='http://18',
            )
            calls = []

            def fake_request(server, prompt, max_tokens=1024, schema=None):
                calls.append((server, prompt))
                if prompt.startswith('# 任务目标'):
                    raise RuntimeError('batch failed')
                if prompt.startswith('参考下面的翻译'):
                    retries = sum(
                        1 for item in calls
                        if item[1].startswith('参考下面的翻译')
                    )
                    if retries == 1:
                        raise RuntimeError('single failed')
                    return '中文'
                return '中文'

            with mock.patch.object(pc2android.glossary_lib, 'build',
                          return_value=([], {'strategy': 'hybrid'})), \
                    mock.patch.object(pc2android, 'hymt3_request', side_effect=fake_request):
                catalog, report = pc2android.prepare_hymt3_catalog(source, args)
            self.assertEqual(len(catalog.units), 1)
            self.assertEqual(catalog.exact_map(), {'日本語': '中文'})
            self.assertEqual(report['stats']['primary_batch_failed'], 1)
            self.assertEqual(report['stats']['primary_single'], 1)
            self.assertEqual(report['stats']['retry'], 1)


if __name__ == '__main__':
    unittest.main()
