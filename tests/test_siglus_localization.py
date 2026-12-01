"""Siglus localization adapter tests (engine-localization-adapters, 04).

Three anchors are frozen by the domain design:

* positive: ``TestMinimalPath.test_siglus_roundtrip``
* negative: ``test_corrupt_pck_rejected`` / ``test_siglus_unmatched_text_preserved``
  / ``test_siglus_original_hash_changed_rejected``
* consumer: ``pc2android.py`` -> ``localization_dispatch.localize_game`` -> this module

The cross-read tests hand the generated pack to the CrySirror Rust reader, so
the writer and the reader are independent implementations of the same format.
"""
import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / 'skills' / 'pc2android' / 'scripts'
if str(SCRIPTS) not in sys.path:
    sys.path.insert(0, str(SCRIPTS))

from tests import fixtures_siglus as fixtures  # noqa: E402
import localization  # noqa: E402
import siglus_localization as siglus  # noqa: E402

CROSSREAD = ROOT / 'tests' / 'crossread' / 'run_crossread_siglus.sh'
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


def run_crossread(path):
    from tests import localization_fixtures as _lfx
    _lfx.crossread_gate()
    return subprocess.run(
        ['bash', str(CROSSREAD), str(path)],
        capture_output=True,
        text=True,
        timeout=900,
    )


def crossread_scenes(test, path):
    completed = run_crossread(path)
    if completed.returncode != 0:
        test.fail(f'crossread rejected {path}: {completed.stderr.strip()}')
    report = json.loads(completed.stdout)
    test.assertEqual(report['reader'], 'crysirror-siglus-vm')
    return {scene['name']: scene['strings'] for scene in report['scenes']}


class SiglusFixtureCase(unittest.TestCase):
    def setUp(self):
        self.game = Path(fixtures.build_game())
        self.addCleanup(shutil.rmtree, self.game, True)
        self.scene_pack = self.game / siglus.SCENE_PACK_NAME


class TestMinimalPath(SiglusFixtureCase):
    def test_siglus_roundtrip(self):
        before = fixtures.hash_tree(self.game)
        catalog = fixtures.build_catalog()

        report = siglus.localize_siglus_game(self.game, catalog)

        self.assertEqual(set(report), REPORT_KEYS)
        self.assertEqual(report['engine'], 'siglus')
        self.assertEqual(report['encoding'], 'utf-16le')
        self.assertTrue(report['original_unchanged'])
        self.assertEqual(report['scripts_total'], 2)
        self.assertEqual(report['matched'], 3)
        self.assertEqual(report['multiline'], 1)
        self.assertEqual(report['unmatched'], 2)
        self.assertEqual(before, fixtures.hash_tree(self.game))

        override = Path(report['override_path'])
        self.assertTrue(override.is_file())
        self.assertEqual(override.parent, self.scene_pack.parent)

        scenes = fixtures.read_scene_strings(override)
        self.assertEqual(scenes['entry'], ('你好', '\\n制御コード行\\n', 'そのまま', '複数行の原文'))
        self.assertEqual(scenes['sub'], ('第二个场景', '替换目标', '置換されない行'))

        rust = crossread_scenes(self, override)
        self.assertEqual(
            rust,
            {name: list(strings) for name, strings in scenes.items()},
        )
        self.assertIn('你好', rust['entry'])

        # Label tables that sit after the string table move with the text, but
        # their contents must survive verbatim.
        original = {name: script.chunk for name, script in siglus.extract_scripts(self.game).items()}
        written = siglus.read_pack(override)
        for scene_no in range(written.scene_count):
            name = written.names.get(scene_no)
            self.assertEqual(
                fixtures.scene_list_regions(written.chunk(scene_no)),
                fixtures.scene_list_regions(original[name]),
                f'label tables changed in scene {name}',
            )
        self.assertTrue(fixtures.scene_list_regions(original['sub'])['label'])

    def test_corrupt_pck_rejected(self):
        fixtures.corrupt_original(self.game)
        with self.assertRaises((ValueError, RuntimeError)):
            siglus.localize_siglus_game(self.game, fixtures.build_catalog())

    def test_siglus_rerun_idempotent(self):
        catalog = fixtures.build_catalog()
        first = siglus.localize_siglus_game(self.game, catalog)
        first_bytes = Path(first['override_path']).read_bytes()
        second = siglus.localize_siglus_game(self.game, catalog)
        self.assertEqual(first, second)
        self.assertEqual(first_bytes, Path(second['override_path']).read_bytes())


class TestExtract(SiglusFixtureCase):
    def test_siglus_extract_preserves_unmatched_bytes(self):
        scripts = siglus.extract_scripts(self.game)
        self.assertEqual(list(scripts), ['entry', 'sub'])
        self.assertEqual(scripts['entry'].index, 0)
        self.assertEqual(scripts['entry'].strings, fixtures.SCENE_TEXT[0][1])

        empty = localization.LocalizationCatalog.from_exact_map({}, 'siglus')
        entries, stats = siglus.apply_catalog(scripts, empty)
        self.assertEqual(stats['changed_scenes'], 0)
        override = siglus.build_override_pack(entries, self.game)
        self.assertEqual(override.read_bytes(), self.scene_pack.read_bytes())

    def test_siglus_unmatched_text_preserved(self):
        report = siglus.localize_siglus_game(self.game, fixtures.build_catalog(partial=True))
        scenes = fixtures.read_scene_strings(Path(report['override_path']))
        self.assertEqual(scenes['entry'][0], '你好')
        self.assertEqual(scenes['entry'][1:], ('\\n制御コード行\\n', 'そのまま', '複数行の原文'))
        self.assertEqual(scenes['sub'], fixtures.SCENE_TEXT[1][1])
        every = [text for strings in scenes.values() for text in strings]
        self.assertNotIn('第一行\n第二行', every)
        self.assertNotIn('不存在的原文', every)

    def test_siglus_missing_executable_key_rejected(self):
        data = bytearray(self.scene_pack.read_bytes())
        # PackScnHeader field 21 is scn_data_exe_angou_mod (i32, file-absolute).
        offset = len(siglus.PACK_SIGNATURE) + 21 * 4
        data[offset:offset + 4] = (1).to_bytes(4, 'little', signed=True)
        self.scene_pack.write_bytes(bytes(data))
        with self.assertRaises(RuntimeError) as caught:
            siglus.extract_scripts(self.game)
        self.assertIn('key.toml', str(caught.exception))


class TestApply(SiglusFixtureCase):
    def test_siglus_apply_catalog_roundtrip(self):
        scripts = siglus.extract_scripts(self.game)
        entries, stats = siglus.apply_catalog(scripts, fixtures.build_catalog())
        self.assertEqual(stats['matched_sources'], 3)
        self.assertEqual(stats['usable_sources'], 4)
        self.assertEqual(stats['multiline_sources'], 1)
        self.assertEqual(stats['changed_scenes'], 2)

        override = siglus.build_override_pack(entries, self.game)
        scenes = fixtures.read_scene_strings(override)
        self.assertEqual(scenes['entry'][0], '你好')
        self.assertEqual(scenes['sub'][0], '第二个场景')
        self.assertEqual(scenes['sub'][1], '替换目标')

    def test_siglus_apply_rejects_bad_catalog(self):
        scripts = siglus.extract_scripts(self.game)
        foreign = localization.LocalizationCatalog.from_exact_map({'こんにちは': '你好'}, 'qlie')
        with self.assertRaisesRegex(RuntimeError, 'received a qlie catalog'):
            siglus.apply_catalog(scripts, foreign)
        with self.assertRaises(AttributeError):
            siglus.apply_catalog(scripts, object())


class TestOverridePack(SiglusFixtureCase):
    def test_siglus_override_pack_crossread(self):
        scripts = siglus.extract_scripts(self.game)
        entries, _ = siglus.apply_catalog(scripts, fixtures.build_catalog())
        override = siglus.build_override_pack(entries, self.game)

        rust = crossread_scenes(self, override)
        self.assertEqual(sorted(rust), ['entry', 'sub'])
        self.assertEqual(rust['entry'][0], '你好')
        self.assertEqual(rust['sub'], ['第二个场景', '替换目标', '置換されない行'])

    def test_corrupt_override_rejected_by_crossread(self):
        scripts = siglus.extract_scripts(self.game)
        entries, _ = siglus.apply_catalog(scripts, fixtures.build_catalog())
        override = siglus.build_override_pack(entries, self.game)
        fixtures.corrupt_override(override)
        completed = run_crossread(override)
        self.assertNotEqual(completed.returncode, 0, 'crossread accepted a corrupted pack')
        self.assertIn('invalid header size', completed.stderr)


class TestEntry(SiglusFixtureCase):
    def test_siglus_override_write_verified(self):
        # A write that loses a translated string must fail the run, not ship.
        with mock.patch.object(siglus, '_encode_chunk', lambda payload, pack: pack.stored(0)):
            with self.assertRaises(RuntimeError) as caught:
                siglus.localize_siglus_game(self.game, fixtures.build_catalog())
        self.assertIn('changed on write', str(caught.exception))

    def test_siglus_report_schema_complete(self):
        report = siglus.localize_siglus_game(self.game, fixtures.build_catalog())
        self.assertEqual(set(report), REPORT_KEYS)
        self.assertIsInstance(report['scripts_total'], int)
        self.assertIsInstance(report['matched'], int)
        self.assertIsInstance(report['multiline'], int)
        self.assertIsInstance(report['unmatched'], int)
        self.assertIsInstance(report['override_path'], str)
        self.assertIs(report['original_unchanged'], True)
        self.assertEqual(report['encoding'], 'utf-16le')

    def test_siglus_scripts_total_counts_text_scenes(self):
        # D6: scripts_total counts the scenes that carry text units. A scene
        # with an empty string table still has to travel into the override
        # pack, but it is not a text-bearing script.
        with tempfile.TemporaryDirectory() as temporary:
            game = Path(temporary) / 'game'
            fixtures.build(game, fixtures.SCENE_TEXT + (('empty', ()),))
            self.assertEqual(
                sorted(siglus.extract_scripts(game)), ['empty', 'entry', 'sub'])
            report = siglus.localize_siglus_game(game, fixtures.build_catalog())
            self.assertEqual(report['scripts_total'], 2)
            override = Path(report['override_path'])
            scenes = fixtures.read_scene_strings(override)
            self.assertEqual(sorted(scenes), ['empty', 'entry', 'sub'])
            self.assertEqual(scenes['empty'], ())
            rust = crossread_scenes(self, override)
            self.assertEqual(rust['entry'][0], '你好')
            self.assertEqual(rust['empty'], [])

    def test_siglus_original_hash_changed_rejected(self):
        catalog = fixtures.build_catalog()
        real_build = siglus.build_override_pack
        scene_pack = self.scene_pack

        def tamper(game_root):
            # Parse-preserving tamper: only the digest can notice it.
            target = Path(game_root) / siglus.SCENE_PACK_NAME
            target.write_bytes(target.read_bytes() + b'\x00')

        def tampering_build(entries, game_root, pack=None):
            tamper(game_root)
            return real_build(entries, game_root, pack=pack)

        with mock.patch.object(siglus, 'build_override_pack', tampering_build):
            with self.assertRaises(RuntimeError) as caught:
                siglus.localize_siglus_game(self.game, catalog)

        self.assertIn('original game archives', str(caught.exception))
        self.assertTrue(scene_pack.is_file())
        # The tamper kept the container parseable: only the digest guard can see it.
        self.assertTrue(siglus.extract_scripts(self.game))


if __name__ == '__main__':
    unittest.main()
