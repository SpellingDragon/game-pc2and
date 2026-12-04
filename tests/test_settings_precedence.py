"""01-defaults 01.1：配置文件三档优先级（旗标 > 配置 > 自动）与损坏回退。

`PC2ANDROID_HOME` 只在调用时解析，所以每个用例都把 home 指到临时目录，
不读也不写真实的 `~/.pc2android`。测试名按 closure.tsv 冻结，改名 = 重开叶。
"""
import json
import os
import shutil
import sys
import tempfile
import unittest
from argparse import Namespace
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / 'skills' / 'pc2android' / 'scripts'
if str(SCRIPTS) not in sys.path:
    sys.path.insert(0, str(SCRIPTS))

import hymt3_settings  # noqa: E402
import studio_options  # noqa: E402


def no_flags(**overrides):
    """argparse 结果的最小替身：未给值的旗标一律是 sentinel None。"""
    values = dict(hymt3_model=None, hymt3_server=None, hymt3_cache=None, hymt3_workers=None,
                  hymt3_limit=None, hymt3_model_url=None, target_language=None,
                  localization_source=None)
    values.update(overrides)
    return Namespace(**values)


class TestSettingsPrecedence(unittest.TestCase):

    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix='p2a-settings-'))
        self.addCleanup(shutil.rmtree, self.tmp, True)
        self.home = self.tmp / 'home'
        self.home.mkdir()
        hymt3_settings.REMEDIATION.clear()
        self.addCleanup(hymt3_settings.REMEDIATION.clear)

    def write_config(self, payload=None, raw=None):
        path = hymt3_settings.config_path(self.home)
        path.write_text(raw if raw is not None else json.dumps(payload), encoding='utf-8')
        return path

    def test_flag_overrides_config(self):
        self.write_config({'hymt3': {'workers': 8, 'limit': 5, 'target_language': 'en'},
                           'toolchain': {'sdk': '/opt/sdk'}})
        settings = hymt3_settings.load_settings(self.home)
        self.assertEqual(8, settings['hymt3']['workers'])
        self.assertEqual('/opt/sdk', settings['toolchain']['sdk'])
        with mock.patch.dict(os.environ, {'PC2ANDROID_HOME': str(self.home)}):
            resolved = hymt3_settings.resolve_settings(no_flags(hymt3_workers=4), settings)
            automatic = hymt3_settings.resolve_settings(no_flags(), {})
        self.assertEqual(4, resolved['workers'])
        self.assertEqual('en', resolved['target_language'])
        self.assertEqual(5, resolved['limit'])
        self.assertEqual(hymt3_settings.baseline_workers(), automatic['workers'])
        self.assertEqual(studio_options.DEFAULT_TARGET_LANGUAGE, automatic['target_language'])
        self.assertEqual(studio_options.DEFAULT_LOCALIZATION, automatic['localization_source'])
        self.assertEqual(self.home / 'hymt3' / hymt3_settings.HYMT3_MODEL_NAME, automatic['model'])

    def test_config_rejects_wrong_type(self):
        self.write_config({'hymt3': {'workers': 'eight', 'limit': 3, 'model_url': 42,
                                     'cache': '/tmp/cache.json'}})
        settings = hymt3_settings.load_settings(self.home)
        self.assertEqual({'limit': 3, 'cache': '/tmp/cache.json'}, settings['hymt3'])
        recorded = ' | '.join(hymt3_settings.REMEDIATION)
        self.assertIn('hymt3.workers', recorded)
        self.assertIn('hymt3.model_url', recorded)
        with mock.patch.dict(os.environ, {'PC2ANDROID_HOME': str(self.home)}):
            resolved = hymt3_settings.resolve_settings(no_flags(), settings)
        self.assertEqual(hymt3_settings.baseline_workers(), resolved['workers'])
        self.assertIsNone(resolved['model_url'])
        self.assertEqual(Path('/tmp/cache.json'), resolved['cache'])

    def test_corrupt_config_falls_back_to_auto(self):
        self.write_config(raw='{ this is not json')
        settings = hymt3_settings.load_settings(self.home)
        self.assertEqual({}, settings)
        self.assertIn('config.json', ' | '.join(hymt3_settings.REMEDIATION))
        with mock.patch.dict(os.environ, {'PC2ANDROID_HOME': str(self.home)}):
            resolved = hymt3_settings.resolve_settings(no_flags(), settings)
        self.assertEqual(hymt3_settings.baseline_workers(), resolved['workers'])
        self.assertEqual(studio_options.DEFAULT_TARGET_LANGUAGE, resolved['target_language'])
        self.assertEqual(studio_options.DEFAULT_LOCALIZATION, resolved['localization_source'])
        self.assertEqual(self.home / 'hymt3' / hymt3_settings.HYMT3_MODEL_NAME, resolved['model'])
        self.assertIsNone(resolved['server'])
        self.assertIsNone(resolved['cache'])
        self.assertIsNone(resolved['limit'])
        self.assertIsNone(resolved['model_url'])

    def test_missing_config_yields_empty_settings(self):
        self.assertEqual({}, hymt3_settings.load_settings(self.home))
        self.assertEqual([], hymt3_settings.REMEDIATION)

    def test_non_object_config_sections_are_dropped(self):
        self.write_config({'hymt3': 'nope', 'toolchain': ['sdk']})
        self.assertEqual({}, hymt3_settings.load_settings(self.home))
        self.assertIn('hymt3', ' | '.join(hymt3_settings.REMEDIATION))
        self.assertIn('toolchain', ' | '.join(hymt3_settings.REMEDIATION))

    def test_home_is_resolved_at_call_time(self):
        other = self.tmp / 'other'
        other.mkdir()
        (other / hymt3_settings.CONFIG_FILE_NAME).write_text(
            json.dumps({'hymt3': {'workers': 2}}), encoding='utf-8')
        with mock.patch.dict(os.environ, {'PC2ANDROID_HOME': str(self.home)}):
            self.assertEqual({}, hymt3_settings.load_settings())
            self.assertEqual(self.home / 'hymt3' / hymt3_settings.HYMT3_MODEL_NAME,
                             hymt3_settings.default_model_path())
        with mock.patch.dict(os.environ, {'PC2ANDROID_HOME': str(other)}):
            self.assertEqual(2, hymt3_settings.load_settings()['hymt3']['workers'])
            self.assertEqual(other / 'hymt3' / hymt3_settings.HYMT3_MODEL_NAME,
                             hymt3_settings.default_model_path())

    def test_repeated_resolution_is_stable(self):
        self.write_config({'hymt3': {'workers': 6, 'server': 'http://127.0.0.1:18080'}})
        settings = hymt3_settings.load_settings(self.home)
        with mock.patch.dict(os.environ, {'PC2ANDROID_HOME': str(self.home)}):
            first = hymt3_settings.resolve_settings(no_flags(), settings)
            second = hymt3_settings.resolve_settings(no_flags(), settings)
        self.assertEqual(first, second)
        self.assertEqual(6, first['workers'])
        self.assertEqual('http://127.0.0.1:18080', first['server'])

    def test_config_localization_source_is_honoured(self):
        # hymt3.localization_source is a real config key, as --help promises.
        self.write_config({'hymt3': {'localization_source': 'hymt3'}})
        settings = hymt3_settings.load_settings(self.home)
        self.assertEqual('hymt3', settings['hymt3']['localization_source'])
        self.assertEqual(
            'hymt3', hymt3_settings.resolve_settings(no_flags(), settings)['localization_source'])
        # A flag still wins over the config.
        self.assertEqual(
            'none', hymt3_settings.resolve_settings(
                no_flags(localization_source='none'), settings)['localization_source'])
        # A value outside the accepted set and an unknown key are dropped by name.
        self.write_config({'hymt3': {'localization_source': 'klingon', 'wokers': 8}})
        settings = hymt3_settings.load_settings(self.home)
        self.assertEqual({}, settings)
        recorded = '\n'.join(hymt3_settings.REMEDIATION)
        self.assertIn('hymt3.localization_source: expected one of', recorded)
        self.assertIn('hymt3.wokers: unknown key', recorded)
        self.assertEqual(
            'auto', hymt3_settings.resolve_settings(no_flags(), settings)['localization_source'])


if __name__ == '__main__':
    unittest.main()
