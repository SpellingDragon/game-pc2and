"""Malie localization adapter tests (03.1-03.5).

Every positive anchor cross-reads the generated pack with CrySirror's Malie
LIBP reader; every negative anchor names the failure it rejects. The fixture
authors its own pack bytes, so no test passes by reading what the writer wrote.
"""
import json
import subprocess
import sys
import tempfile
import unittest
import unittest.mock
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / 'skills/pc2android/scripts'
CROSSREAD = ROOT / 'tests/crossread/run_crossread_malie.sh'
if str(SCRIPTS) not in sys.path:
    sys.path.insert(0, str(SCRIPTS))

import malie_localization as malie
from tests import fixtures_malie as fixture
from tests import localization_fixtures as fx

REPORT_KEYS = {
    'engine',
    'scripts_total',
    'matched',
    'multiline',
    'unmatched',
    'override_path',
    'original_unchanged',
    'encoding',
}


def crossread(path):
    fx.crossread_gate()
    return subprocess.run(
        ['bash', str(CROSSREAD), str(path)],
        capture_output=True,
        text=True,
        timeout=900,
    )


def read_crossread(path):
    result = crossread(path)
    if result.returncode != 0:
        raise AssertionError(f'crossread rejected {path}: {result.stderr.strip()}')
    return json.loads(result.stdout)


class TestMinimalPath(unittest.TestCase):
    def test_malie_roundtrip(self):
        game_root = fx.build_fixture_game('malie')
        before = fx.hash_tree(game_root)
        catalog = fx.build_catalog('malie')
        report = malie.localize_malie_game(game_root, catalog)
        fx.assert_report_schema(report)
        self.assertTrue(report['original_unchanged'])
        self.assertEqual(before, fx.hash_tree(game_root))
        fx.assert_translated(game_root, report, catalog)
        fx.assert_unmatched_preserved(game_root, report)
        payload = read_crossread(report['override_path'])
        texts = {item['path']: item for item in payload['texts']}
        self.assertEqual(sorted(texts), ['data/script/op.ms'])
        self.assertEqual(texts['data/script/op.ms']['encoding'], 'utf-8')
        self.assertEqual(
            texts['data/script/op.ms']['text'].encode('utf-8'),
            fixture.expected_script('data/script/op.ms'),
        )

    def test_corrupt_pack_rejected(self):
        game_root = fx.build_fixture_game('malie')
        fx.corrupt_original(game_root)
        with self.assertRaises(RuntimeError):
            malie.extract_scripts(game_root)

    def test_malie_rerun_idempotent(self):
        game_root = fx.build_fixture_game('malie')
        catalog = fx.build_catalog('malie')
        first = fx.localize('malie', game_root, catalog)
        payload = Path(first['override_path']).read_bytes()
        second = fx.localize('malie', game_root, catalog)
        self.assertEqual(first, second)
        self.assertEqual(payload, Path(second['override_path']).read_bytes())


class TestExtract(unittest.TestCase):
    def test_malie_extract_preserves_unmatched_bytes(self):
        game_root = fx.build_fixture_game('malie')
        scripts = malie.extract_scripts(game_root)
        self.assertEqual(sorted(scripts), list(fixture.SCRIPT_NAMES))
        self.assertEqual(scripts['data/script/op.ms'], fixture.OP_SCRIPT.encode('utf-8'))
        self.assertEqual(scripts['data/script/extra.ms'], fixture.EXTRA_SCRIPT.encode('utf-8'))

    def test_malie_unmatched_text_preserved(self):
        game_root = fx.build_fixture_game('malie')
        report = fx.localize('malie', game_root, fx.build_catalog('malie', partial=True))
        fx.assert_unmatched_preserved(game_root, report)
        scripts = malie.extract_scripts(game_root)
        self.assertEqual(scripts['data/script/extra.ms'], fixture.EXTRA_SCRIPT.encode('utf-8'))
        payload = read_crossread(report['override_path'])
        self.assertEqual([entry['path'] for entry in payload['entries']], ['data/script/op.ms'])
        text = payload['texts'][0]['text']
        self.assertIn('「今日はいい天気ですね」', text)
        self.assertNotIn(fixture.REJECTED_UNIT[1], text)


class TestApply(unittest.TestCase):
    def test_malie_apply_catalog_roundtrip(self):
        scripts = {'data/script/op.ms': fixture.OP_SCRIPT.encode('utf-8')}
        changed, stats = malie.apply_catalog(scripts, fx.build_catalog('malie'))
        self.assertEqual(sorted(changed), ['data/script/op.ms'])
        self.assertEqual(changed['data/script/op.ms'], fixture.expected_script('data/script/op.ms'))
        self.assertEqual(scripts['data/script/op.ms'], fixture.OP_SCRIPT.encode('utf-8'))
        self.assertEqual(stats['matched_sources'], len(fixture.TRANSLATIONS))
        self.assertEqual(stats['multiline'], 1)

    def test_malie_apply_rejects_bad_catalog(self):
        from localization import LocalizationCatalog

        catalog = LocalizationCatalog.from_exact_map({'こんにちは、世界。': '你好，世界。'}, 'qlie')
        with self.assertRaises(RuntimeError):
            malie.apply_catalog({'data/script/op.ms': fixture.OP_SCRIPT.encode('utf-8')}, catalog)

    def test_malie_non_utf8_script_rejected(self):
        root = Path(tempfile.mkdtemp(prefix='malie-cp932-'))
        (root / fixture.ORIGINAL_ARCHIVE).write_bytes(fixture._pack([
            ('data/script/op.ms', 'こんにちは、世界。'.encode('cp932')),
        ]))
        with self.assertRaises(RuntimeError):
            malie.apply_catalog(malie.extract_scripts(root), fx.build_catalog('malie'))


class TestOverridePack(unittest.TestCase):
    def test_malie_override_pack_crossread(self):
        game_root = fx.build_fixture_game('malie')
        before = fx.hash_tree(game_root)
        payload = fixture.expected_script('data/script/op.ms')
        path = malie.build_override_pack([('data/script/op.ms', payload)], game_root)
        self.assertEqual(path, Path(game_root) / f'{Path(game_root).name}-loc.pack')
        self.assertEqual(before, fx.hash_tree(game_root))
        result = read_crossread(path)
        self.assertEqual(result['format'], 'malie/libp')
        self.assertEqual([entry['path'] for entry in result['entries']], ['data/script/op.ms'])
        self.assertEqual(result['texts'][0]['text'].encode('utf-8'), payload)
        fixture.corrupt_override(path)
        self.assertNotEqual(crossread(path).returncode, 0)


class TestEntry(unittest.TestCase):
    def test_malie_report_schema_complete(self):
        game_root = fx.build_fixture_game('malie')
        report = malie.localize_malie_game(game_root, fx.build_catalog('malie'))
        fx.assert_report_schema(report)
        self.assertEqual(set(report), REPORT_KEYS)
        self.assertEqual(report['engine'], 'malie')
        self.assertEqual(report['scripts_total'], 2)
        self.assertEqual(report['matched'], len(fixture.TRANSLATIONS))
        self.assertEqual(report['multiline'], 1)
        self.assertEqual(report['unmatched'], 1)
        self.assertEqual(report['encoding'], 'utf-8')
        self.assertTrue(report['original_unchanged'])
        self.assertTrue(Path(report['override_path']).is_file())

    def test_malie_original_hash_changed_rejected(self):
        game_root = fx.build_fixture_game('malie')
        fx.corrupt_original(game_root)
        with self.assertRaises((ValueError, RuntimeError)):
            fx.localize('malie', game_root, fx.build_catalog('malie'))

    def test_malie_original_archive_write_rejected(self):
        game_root = fx.build_fixture_game('malie')
        write = malie.build_override_pack

        def tampering(entries, root):
            path = write(entries, root)
            (Path(root) / fixture.ORIGINAL_ARCHIVE).write_bytes(b'tampered')
            return path

        with unittest.mock.patch.object(malie, 'build_override_pack', tampering):
            with self.assertRaises(RuntimeError):
                fx.localize('malie', game_root, fx.build_catalog('malie'))
        self.assertEqual(write, malie.build_override_pack)

    def test_malie_no_match_rejected(self):
        from localization import LocalizationCatalog

        game_root = fx.build_fixture_game('malie')
        catalog = LocalizationCatalog.from_exact_map({'存在しない台詞。': '不存在的台词。'}, 'malie')
        with self.assertRaises(RuntimeError):
            fx.localize('malie', game_root, catalog)


if __name__ == '__main__':
    unittest.main()
