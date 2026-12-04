"""00-catalog 适配层测试：按后端目录映射旗标；旧后端无目录时回退且旗标逐字相同。"""
import importlib.util
import json
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
for entry in (ROOT, ROOT / 'skills' / 'pc2android' / 'scripts'):
    if str(entry) not in sys.path:
        sys.path.insert(0, str(entry))

from tests.test_studio_options_symptom import make_rpgm_game, pc2android  # noqa: E402


def load_launch():
    spec = importlib.util.spec_from_file_location('launch_adapter_options', HERE.parent / 'Launch.py')
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class TestAdapterOptions(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        cls.launch = load_launch()
        cls.tmp = Path(tempfile.mkdtemp(prefix='p2a-adapter-'))
        game = cls.tmp / 'game'
        game.mkdir()
        make_rpgm_game(game, workbook='文本对照.xlsx')
        cls.payload = pc2android().studio_inspect(str(game))
        cls.legacy = {'contract': 1, 'engine': 'rmmv', 'name': 'x', 'application_id': 'com.example.x'}

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.tmp, True)

    def test_build_flags_maps_bool_and_choice(self):
        flags = self.launch.build_flags_from_options(self.payload, {
            'dry_run': True, 'localization': 'hymt3', 'target_lang': 'zh-Hans'})
        self.assertEqual(['--dry-run', '--localization-source', 'hymt3'], flags)
        self.assertEqual(['--localization-source', 'none'], self.launch.build_flags_from_options(
            self.payload, {'localization': 'none'}))
        self.assertEqual([], self.launch.build_flags_from_options(self.payload, {}))

    def test_unknown_option_id_rejected(self):
        with self.assertRaises(ValueError) as caught:
            self.launch.build_flags_from_options(self.payload, {'noclue': True})
        self.assertIn('noclue', str(caught.exception))
        with self.assertRaises(ValueError):
            self.launch.build_flags_from_options(self.payload, {'localization': 'klingon'})
        with self.assertRaises(ValueError):
            self.launch.build_flags_from_options(self.payload, {'dry_run': 'yes'})

    def test_legacy_backend_malformed_options_rejected(self):
        for payload in ({**self.legacy, 'options': 'x'}, {**self.legacy, 'options': ['x']}):
            with self.assertRaises(ValueError):
                self.launch.build_flags_from_options(payload, {'dry_run': True})

    def test_launch_falls_back_after_rejected_selection(self):
        with self.assertRaises(ValueError):
            self.launch.build_flags_from_options(self.legacy, {'noclue': True})
        self.assertEqual(['--cheat'], self.launch.build_flags_from_options(self.legacy, {'cheat': True}))

    def test_legacy_payload_flags_identical_to_today(self):
        self.assertEqual([], self.launch.build_flags_from_options(self.legacy, {}))
        self.assertEqual(['--dry-run'], self.launch.build_flags_from_options(self.legacy, {'dry_run': True}))
        self.assertEqual(['--keep-work', '--cheat'], self.launch.build_flags_from_options(
            self.legacy, {'keep_work': True, 'cheat': True}))

    def test_split_studio_options_argument(self):
        flags, selection = self.launch.split_studio_options(['--studio-options', json.dumps({'dry_run': True}), '--keep-work'])
        self.assertEqual({'dry_run': True}, selection)
        self.assertEqual(['--keep-work'], flags)
        flags, selection = self.launch.split_studio_options(['--keep-work'])
        self.assertIsNone(selection)
        self.assertEqual(['--keep-work'], flags)
        with self.assertRaises(RuntimeError):
            self.launch.split_studio_options(['--studio-options', '{not json'])


if __name__ == '__main__':
    unittest.main()
