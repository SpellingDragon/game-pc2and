import copy
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / 'skills/pc2android/scripts'
if str(SCRIPTS) not in sys.path:
    sys.path.insert(0, str(SCRIPTS))

import localization_core


def report():
    return {
        'engine': 'krkr',
        'scripts_total': 2,
        'matched': 1,
        'multiline': 0,
        'unmatched': 1,
        'override_path': '/tmp/game-loc.xp3',
        'original_unchanged': True,
        'encoding': 'utf-8-bom',
    }


class TestLocalizationCore(unittest.TestCase):
    def test_report_schema_complete(self):
        sample = report()
        self.assertIsNone(localization_core.validate_report(sample))
        self.assertEqual(
            set(localization_core.REPORT_KEYS),
            {'engine', 'scripts_total', 'matched', 'multiline', 'unmatched',
             'override_path', 'original_unchanged', 'encoding'},
        )
        localization_core.validate_report({**sample, 'extra': 'ignored'})

    def test_report_missing_key_rejected(self):
        for key in localization_core.REPORT_KEYS:
            sample = report()
            del sample[key]
            with self.subTest(key=key):
                with self.assertRaises(KeyError) as caught:
                    localization_core.validate_report(sample)
                self.assertIn(key, str(caught.exception))
        # The dedicated check must report every missing key at once: a bare
        # dict lookup would only ever name the first one it touches.
        double = report()
        del double['engine']
        del double['encoding']
        with self.assertRaises(KeyError) as caught:
            localization_core.validate_report(double)
        self.assertIn('engine', str(caught.exception))
        self.assertIn('encoding', str(caught.exception))
        broken = report()
        broken['original_unchanged'] = False
        with self.assertRaises(ValueError):
            localization_core.validate_report(broken)

    def test_report_relative_override_rejected(self):
        sample = report()
        sample['override_path'] = 'game-loc.xp3'
        with self.assertRaises(ValueError) as caught:
            localization_core.validate_report(sample)
        self.assertIn('absolute', str(caught.exception))

    def test_core_rerun_idempotent(self):
        sample = report()
        snapshot = copy.deepcopy(sample)
        for _ in range(3):
            self.assertIsNone(localization_core.validate_report(sample))
            self.assertEqual(sample, snapshot)


if __name__ == '__main__':
    unittest.main()
