import importlib.util
import shutil
import sys
import tempfile
import types
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / 'skills/pc2android/scripts'
if str(SCRIPTS) not in sys.path:
    sys.path.insert(0, str(SCRIPTS))
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from tests import localization_fixtures as fx

SPEC = importlib.util.spec_from_file_location('pc2android', SCRIPTS / 'pc2android.py')
pc2android = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(pc2android)


class TestLocalizationFixtures(unittest.TestCase):
    def test_roundtrip_contract_holds(self):
        game_root = fx.build_fixture_game('krkr')
        catalog = fx.build_catalog('krkr')
        before = fx.hash_tree(game_root)
        report = fx.localize('krkr', game_root, catalog)
        fx.assert_report_schema(report)
        fx.assert_translated(game_root, report, catalog)
        fx.assert_unmatched_preserved(game_root, report)
        self.assertEqual(before, fx.hash_tree(game_root))
        self.assertTrue((game_root / report['override_path']).is_file())
        self.assertEqual(report['scripts_total'], 4)
        self.assertEqual((report['matched'], report['multiline'], report['unmatched']), (3, 1, 3))

    def test_partial_catalog_leaves_other_sources_untouched(self):
        game_root = fx.build_fixture_game('krkr')
        catalog = fx.build_catalog('krkr', partial=True)
        report = fx.localize('krkr', game_root, catalog)
        fixture = sys.modules['fixtures_krkr']
        original = fixture.read_scripts(game_root / fixture.ORIGINAL_ARCHIVE)
        override = fixture.read_scripts(game_root / report['override_path'])
        texts = {**original, **override}
        translated = ''.join(texts.values())
        self.assertIn('你好，世界。', translated)
        self.assertIn('おはよう', translated)
        self.assertIn('これは未訳の行です', translated)
        self.assertNotIn('早上好', translated)
        self.assertEqual(sorted(override), ['scenario\\dialogue.ks'])
        self.assertEqual((report['matched'], report['multiline'], report['unmatched']), (1, 0, 7))

    def test_unknown_engine_fixture_rejected(self):
        with self.assertRaises(ValueError):
            fx.build_fixture_game('tyrano')
        with self.assertRaises(ValueError):
            fx.localize('tyrano', '/tmp/game', None)

    def test_corrupt_override_accepts_directory_artifact(self):
        game_root = fx.build_fixture_game('reallive')
        report = fx.localize('reallive', game_root, fx.build_catalog('reallive'))
        override = Path(report['override_path'])
        self.addCleanup(shutil.rmtree, override, True)
        self.assertTrue(override.is_dir(), 'RealLive writes a directory override')
        self.assertEqual(fx.run_crossread('reallive', override), 0)
        fx.corrupt_override(override)
        self.assertNotEqual(fx.run_crossread('reallive', override), 0)

    def test_stage_crysirror_dispatches_non_qlie_engine(self):
        import krkr_localization
        from tests.test_krkr_table import SAMPLE, make_xp3

        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            source = root / 'source'
            source.mkdir()
            make_xp3(source / 'data.xp3', [
                ('scenario/sample.ks', SAMPLE, True),
                ('data.bin', b'raw-entry', False),
            ])
            fx.write_workbook(source / '文本对照.xlsx', [
                ('菜奈美', '菜奈美（译）'),
                ('こんにちは、元気ですか？', '你好，近来可好？'),
                ('はい', '是'),
            ])
            before = fx.hash_tree(source)
            args = types.SimpleNamespace(localization_source='workbook', localization_engine='krkr')
            staged = root / 'staged'
            result = pc2android.stage_crysirror_game(source, staged, args)
            localization = result['localization']
            self.assertEqual(before, fx.hash_tree(source))
            self.assertEqual(localization['archives'], 1)
            self.assertEqual(localization['scripts'], 1)
            self.assertEqual(localization['replaced'], 3)
            self.assertEqual(result['translations'], 3)
            archive = krkr_localization.Xp3Archive(staged / 'data.xp3')
            rewritten = next(
                archive.read(entry).decode('utf-8')
                for entry in archive.entries if entry.name == 'scenario/sample.ks'
            )
            self.assertIn('你好，近来可好？', rewritten)
            self.assertIn('菜奈美（译）', rewritten)
            self.assertIn('タイトル', rewritten)
            self.assertTrue((staged / 'pc2android-build.txt').is_file())

    def test_reallive_override_installed_into_staged_root(self):
        from tests import fixtures_reallive as reallive_fixture

        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            source = root / 'source'
            source.mkdir()
            reallive_fixture.build(source)
            fx.write_workbook(
                source / '文本对照.xlsx', list(reallive_fixture.CATALOG_FULL.items()))
            original_archive = (
                source / reallive_fixture.ORIGINAL_ARCHIVE).read_bytes()
            source_tree = {
                path.relative_to(source).as_posix(): path.read_bytes()
                for path in source.rglob('*') if path.is_file()
            }
            args = types.SimpleNamespace(
                localization_source='workbook', localization_engine='reallive')
            staged = root / 'staged'
            pc2android.REMEDIATION.clear()
            result = pc2android.stage_crysirror_game(source, staged, args)
            localization = result['localization']
            self.assertEqual(
                set(localization),
                {'engine', 'scripts_total', 'matched', 'multiline', 'unmatched',
                 'override_path', 'original_unchanged', 'encoding'},
            )
            override = Path(localization['override_path'])
            self.assertFalse(
                override.is_relative_to(staged),
                'the adapter artifact stays outside the staged root')
            scene_names = sorted(path.name for path in override.glob('SEEN*.TXT'))
            self.assertTrue(scene_names, 'the adapter produced no loose scene')
            for name in scene_names:
                installed = staged / name
                self.assertTrue(installed.is_file(), f'{name} was not installed')
                self.assertEqual(installed.read_bytes(), (override / name).read_bytes())
            manifest = override / 'override-manifest.json'
            self.assertTrue((staged / manifest.name).is_file())
            self.assertEqual(
                (staged / manifest.name).read_bytes(), manifest.read_bytes())
            # Installation only adds the override products: the original
            # archive inside the staged copy and the whole source tree stay
            # byte-identical.
            self.assertEqual(
                (staged / reallive_fixture.ORIGINAL_ARCHIVE).read_bytes(),
                original_archive,
            )
            self.assertEqual(
                {path.relative_to(source).as_posix(): path.read_bytes()
                 for path in source.rglob('*') if path.is_file()},
                source_tree,
            )
            self.assertEqual(result['translations'], localization['matched'])
            self.assertTrue(any(
                'installed' in item and 'staged game root' in item
                for item in pc2android.REMEDIATION))
            self.assertFalse(any('injected' in item for item in pc2android.REMEDIATION))

    def test_reallive_install_conflict_is_fatal(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            override = root / 'game.reallive-override'
            override.mkdir()
            (override / 'SEEN0001.TXT').write_bytes(b'scene')
            (override / 'override-manifest.json').write_text('{}', encoding='ascii')
            game = root / 'game'
            game.mkdir()
            (game / 'SEEN0001.TXT').write_bytes(b'original')
            with self.assertRaisesRegex(RuntimeError, 'install conflict'):
                pc2android.install_reallive_override(game, override)
            self.assertEqual((game / 'SEEN0001.TXT').read_bytes(), b'original')

    def test_reallive_install_rejects_foreign_files(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            override = root / 'game.reallive-override'
            override.mkdir()
            (override / 'notes.txt').write_text('not a product', encoding='ascii')
            game = root / 'game'
            game.mkdir()
            with self.assertRaisesRegex(RuntimeError, 'unexpected file'):
                pc2android.install_reallive_override(game, override)
            self.assertEqual(sorted(path.name for path in game.iterdir()), [])


if __name__ == '__main__':
    unittest.main()
