"""01-defaults 01.5：HYMT3 提示词按目标语言模板化，中文专用校验按语言门控。

提示词层已知语言集是 `{zh-Hans, en}`，CLI 首版只提供 `zh-Hans`；两层各自拒绝
未知语言，未知语言在发出任何网络请求之前就被拦下。`HYMT3_NEGATIVE_TARGET` 等
中文专用校验只在 `zh-Hans` 生效，`en` 只做标记/占位符/行数这类与语言无关的校验，
并在报告里标 experimental。测试名按 closure.tsv 冻结，改名 = 重开叶。
"""
import contextlib
import io
import json
import os
import shutil
import sys
import tempfile
import unittest
import urllib.request
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / 'skills' / 'pc2android' / 'scripts'
for entry in (ROOT, SCRIPTS):
    if str(entry) not in sys.path:
        sys.path.insert(0, str(entry))

from tests.test_studio_options_symptom import pc2android  # noqa: E402

SOURCE = 'こんにちは'
SERVER = 'http://127.0.0.1:18080'
UNKNOWN_LANGUAGES = ('klingon', 'zh', 'zh-Hant', 'zh-hans', 'ZH-HANS', '', None)
# (说明, 原文, 译文, confidence 信号键, zh-Hans 下必出现的 reasons 项)：
# 每一条在 zh-Hans 下被某个中文专用校验拦下，在 en 下通过。
CHINESE_ONLY_CASES = (
    ('否定词', '彼は何も持っていない。', 'He does not have anything.', 'semantic_risk', 'negative_or_obligation'),
    ('义务句', '明日までに返さなければならない。', 'I have to return it by tomorrow.', 'semantic_risk', 'negative_or_obligation'),
    ('反义词', '隠れた。', '看见了。', 'semantic_risk', 'negative_or_obligation'),
    ('假名残留', '彼は行かない。', '彼は行かない。', 'kana_residue', 'kana_residue'),
    ('输出窜入提示语', 'こんにちは', '修正后译文', 'output_sane', 'output_sanity'),
)
# 与语言无关的校验：两种目标语言下都必须拦下。
LANGUAGE_NEUTRAL_CASES = (
    ('占位符丢失', '%sを取得した。', 'Got it.'),
    ('行数不一致', '一行目\n二行目', 'one line'),
)


class _FakeResponse:
    """最小的 urllib 响应替身：记录请求体，回一段固定的模型输出。"""

    def __init__(self, requests, reply):
        self._requests = requests
        self._reply = reply

    def __enter__(self):
        return self

    def __exit__(self, *exc_info):
        return False

    def read(self, size=-1):
        payload = json.dumps({'choices': [{'message': {'content': self._reply}}]}).encode('utf-8')
        return payload if size is None or size < 0 else payload[:size]


def _capture_prompts(reply='Hello'):
    """返回 (patch 上下文, 记录到的请求体列表)。"""
    requests = []

    def fake_urlopen(request, timeout=None):
        requests.append(json.loads(request.data.decode('utf-8')))
        return _FakeResponse(requests, reply)

    return mock.patch.object(urllib.request, 'urlopen', side_effect=fake_urlopen), requests


class TestHymt3LanguageGating(unittest.TestCase):

    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix='p2a-language-'))
        self.addCleanup(shutil.rmtree, self.tmp, True)
        self.home = self.tmp / 'home'
        self.home.mkdir()
        environment = mock.patch.dict(os.environ, {'PC2ANDROID_HOME': str(self.home)})
        environment.start()
        self.addCleanup(environment.stop)
        self.module = pc2android()

    def prompt_sites(self, language):
        """六处提示词里五处的纯文本生成；第六处（术语表标签）要走网络替身，单独验证。"""
        module = self.module
        return {
            'base': module.hymt3_prompt_for_language(SOURCE, language),
            'strict': module.hymt3_prompt_for_language(SOURCE, language, strict=True),
            'structured': module.hymt3_structured_prompt([SOURCE], language),
            'retry': module.hymt3_retry_prompt(SOURCE, '参考', True, language),
            'plain': module.hymt3_plain_prompt(SOURCE, language),
            'repair': module.hymt3_repair_prompt(SOURCE, '当前', '参考', False, '备选', True, language),
        }

    def test_prompts_use_target_language(self):
        module = self.module
        base = module.hymt3_prompt_for_language(SOURCE, 'zh-Hans')
        self.assertIn('简体中文', base)
        self.assertNotIn('English', base)
        self.assertTrue(base.endswith(SOURCE))
        self.assertTrue(module.hymt3_prompt_for_language(SOURCE, 'zh-Hans', strict=True).startswith('请重新'))
        english = module.hymt3_prompt_for_language(SOURCE, 'en')
        self.assertIn('English', english)
        self.assertNotIn('简体中文', english)
        self.assertTrue(english.endswith(SOURCE))
        self.assertEqual(base, module.hymt3_prompt_for_language(SOURCE, 'zh-Hans'))
        self.assertEqual(english, module.hymt3_prompt_for_language(SOURCE, 'en'))
        self.assertEqual({'zh-Hans': '简体中文', 'en': 'English'}, module.HYMT3_LANGUAGE_NAMES)
        for name, prompt in self.prompt_sites('en').items():
            with self.subTest(site=name, language='en'):
                self.assertIn('English', prompt)
                self.assertNotIn('简体中文', prompt)
        for name, prompt in self.prompt_sites('zh-Hans').items():
            with self.subTest(site=name, language='zh-Hans'):
                self.assertIn('简体中文', prompt)
                self.assertNotIn('English', prompt)
        # 第六处：术语表的说话人标签提示词。两处真实出口（单条对话、标签）发出的
        # 请求体都必须带目标语言名。
        for language, name in (('en', 'English'), ('zh-Hans', '简体中文')):
            with self.subTest(exit='chat', language=language):
                patcher, requests = _capture_prompts()
                with patcher:
                    module.hymt3_chat(SERVER, SOURCE, language=language)
                self.assertEqual(1, len(requests))
                self.assertEqual(module.hymt3_prompt_for_language(SOURCE, language),
                                 requests[0]['messages'][0]['content'])
                self.assertIn(name, requests[0]['messages'][0]['content'])
            with self.subTest(exit='glossary', language=language):
                patcher, requests = _capture_prompts(reply='遥')
                with patcher:
                    module.bootstrap_hymt3_glossary(['【ハルカ】こんにちは'], SERVER, language)
                self.assertEqual(1, len(requests))
                self.assertIn(f'翻译成{name}', requests[0]['messages'][0]['content'])
                self.assertIn('【ハルカ】', requests[0]['messages'][0]['content'])

    def test_unknown_target_language_rejected(self):
        module = self.module
        for language in UNKNOWN_LANGUAGES:
            with self.subTest(layer='prompt', language=language):
                with self.assertRaises(ValueError) as caught:
                    module.hymt3_prompt_for_language(SOURCE, language)
                self.assertIn(repr(language), str(caught.exception))
                self.assertIn("supported: ['en', 'zh-Hans']", str(caught.exception))
        for name, build in (
            ('structured', lambda: module.hymt3_structured_prompt([SOURCE], 'klingon')),
            ('retry', lambda: module.hymt3_retry_prompt(SOURCE, '参考', language='klingon')),
            ('plain', lambda: module.hymt3_plain_prompt(SOURCE, 'klingon')),
            ('repair', lambda: module.hymt3_repair_prompt(SOURCE, '当前', '参考', language='klingon')),
            ('chat', lambda: module.hymt3_chat(SERVER, SOURCE, language='klingon')),
            ('glossary', lambda: module.bootstrap_hymt3_glossary(['【ハルカ】'], SERVER, 'klingon')),
        ):
            with self.subTest(layer=name):
                with mock.patch.object(urllib.request, 'urlopen',
                                       side_effect=AssertionError('an unknown language must not reach the network')) as network:
                    with self.assertRaises(ValueError):
                        build()
                    network.assert_not_called()
        # 目录入口同样在入口处拒绝，早于任何模型下载或服务启动。
        chain = mock.patch.object(module.hymt3_settings, 'ensure_model_chain', side_effect=AssertionError('no download'))
        server = mock.patch.object(module, 'start_hymt3_server', side_effect=AssertionError('no server'))
        with chain as chain_mock, server as server_mock, contextlib.redirect_stdout(io.StringIO()):
            with self.assertRaises(ValueError):
                module.prepare_hymt3_catalog(
                    self.tmp, None, rows=[SOURCE], model=self.tmp / 'model.gguf', workers=2,
                    cache=self.tmp / 'cache.json', target_language='klingon', adapter='rpgm')
        chain_mock.assert_not_called()
        server_mock.assert_not_called()
        # CLI 层：choices 首版只有 zh-Hans，未知语言与提示词层已知的 en 都拒绝。
        usage = io.StringIO()
        with contextlib.redirect_stdout(usage), self.assertRaises(SystemExit):
            module.parse_args(['--help'])
        self.assertIn('[--target-language {zh-Hans}]', usage.getvalue())
        for language in ('klingon', 'en', 'zh-Hant', ''):
            with self.subTest(layer='cli', language=language):
                stderr = io.StringIO()
                with contextlib.redirect_stderr(stderr), contextlib.redirect_stdout(io.StringIO()):
                    with self.assertRaises(SystemExit) as caught:
                        module.parse_args(['--source', str(self.tmp), '--name', 'x',
                                           '--application-id', 'com.example.x', '--dry-run',
                                           '--target-language', language])
                self.assertEqual(2, caught.exception.code)
                self.assertIn(repr(language), stderr.getvalue())
        self.assertEqual([], sorted(path.name for path in self.home.iterdir()))

    def test_chinese_only_validators_gated_by_language(self):
        module = self.module
        chinese_only_reasons = {'kana_residue', 'negative_or_obligation', 'output_sanity', 'unchanged', 'no_cjk'}
        for label, source, target, signal, reason in CHINESE_ONLY_CASES:
            with self.subTest(case=label):
                # zh-Hans：该中文专用校验拦下这条译文。
                self.assertEqual(target, module.hymt3_acceptable(source, target, [], 'zh-Hans')[0])
                self.assertFalse(module.hymt3_acceptable(source, target, [], 'zh-Hans')[1])
                chinese = module.hymt3_translation_confidence(source, target, [], language='zh-Hans')
                self.assertIn(reason, chinese['reasons'])
                # output_sane 是“健康”信号，zh-Hans 下为 False；其余是风险信号，为 True。
                self.assertEqual(signal != 'output_sane', chinese['signals'][signal])
                # en：同一条译文通过，中文专用校验一律不生效。
                restored, ok, negative = module.hymt3_acceptable(source, target, [], 'en')
                self.assertEqual(target, restored)
                self.assertTrue(ok)
                self.assertFalse(negative)
                english = module.hymt3_translation_confidence(source, target, [], language='en')
                self.assertTrue(chinese_only_reasons.isdisjoint(english['reasons']))
                self.assertFalse(english['signals']['kana_residue'])
                self.assertFalse(english['signals']['semantic_risk'])
                self.assertTrue(english['signals']['output_sane'])
                self.assertTrue(english['signals']['valid'])
                self.assertGreaterEqual(english['score'], chinese['score'])
        # 与语言无关的校验不随语言放宽。
        for label, source, target in LANGUAGE_NEUTRAL_CASES:
            with self.subTest(case=label):
                for language in ('zh-Hans', 'en'):
                    _, ok, _ = module.hymt3_acceptable(source, target, [], language)
                    self.assertFalse(ok, language)
                    report = module.hymt3_translation_confidence(source, target, [], language=language)
                    self.assertFalse(report['signals']['valid'])
        # 走完整目录流程：en 标 experimental 并记录修复；zh-Hans 不标。
        model = self.tmp / 'model.gguf'
        model.write_bytes(b'ggml')
        for language, experimental in (('en', True), ('zh-Hans', False)):
            with self.subTest(catalog=language):
                module.REMEDIATION.clear()
                chain = mock.patch.object(module.hymt3_settings, 'ensure_model_chain', side_effect=AssertionError('no download'))
                server = mock.patch.object(module, 'start_hymt3_server', side_effect=AssertionError('no server'))
                with chain as chain_mock, server as server_mock, contextlib.redirect_stdout(io.StringIO()):
                    catalog, report = module.prepare_hymt3_catalog(
                        self.tmp, None, rows=[SOURCE, '%sを取得した。'],
                        translator=lambda text: 'Hello' if text == SOURCE else 'Got %s.',
                        model=model, workers=2, cache=self.tmp / f'cache-{language}.json',
                        target_language=language, adapter='rpgm')
                chain_mock.assert_not_called()
                server_mock.assert_not_called()
                self.assertEqual(experimental, report['experimental'])
                self.assertEqual(language, report['target_language'])
                self.assertEqual({'こんにちは': 'Hello', '%sを取得した。': 'Got %s.'}, catalog.exact_map())
                notes = [note for note in module.REMEDIATION if 'experimental' in note]
                self.assertEqual(1 if experimental else 0, len(notes))
                if experimental:
                    self.assertIn(f'hymt3 target language {language} is experimental', notes[0])


if __name__ == '__main__':
    unittest.main()
