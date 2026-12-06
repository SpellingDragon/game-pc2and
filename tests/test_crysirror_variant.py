import importlib.util
import tempfile
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / 'skills/pc2android/scripts/pc2android.py'
SPEC = importlib.util.spec_from_file_location('pc2android', SCRIPT)
pc2android = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(pc2android)


class CrySirrorVariantTests(unittest.TestCase):
    def setUp(self):
        pc2android.REMEDIATION.clear()

    def tearDown(self):
        pc2android.REMEDIATION.clear()

    def test_prefers_simplified_chinese_modified_executable(self):
        with tempfile.TemporaryDirectory() as temporary:
            source = Path(temporary)
            (source / 'Game.exe').write_bytes(b'original')
            (source / 'Game_chs_gpt3.5.exe').write_bytes(b'translated')
            (source / 'UnInstall.exe').write_bytes(b'tool' * 100)
            (source / 'エンジン設定.exe').write_bytes(b'tool' * 100)
            selected, base, reason = pc2android.select_crysirror_executable(source)
            self.assertEqual(selected.name, 'Game_chs_gpt3.5.exe')
            self.assertEqual(base.name, 'Game.exe')
            self.assertIn('chs', reason)
            self.assertIn('gpt', reason)

    def test_prefers_modified_executable_even_when_smaller(self):
        with tempfile.TemporaryDirectory() as temporary:
            source = Path(temporary)
            (source / 'Game.exe').write_bytes(b'original' * 100)
            (source / 'Game_mod.exe').write_bytes(b'mod')
            selected, base, _ = pc2android.select_crysirror_executable(source)
            self.assertEqual(selected.name, 'Game_mod.exe')
            self.assertEqual(base.name, 'Game.exe')

    def test_falls_back_to_largest_main_executable(self):
        with tempfile.TemporaryDirectory() as temporary:
            source = Path(temporary)
            (source / 'Game.exe').write_bytes(b'original')
            (source / 'Game2.exe').write_bytes(b'original' * 100)
            (source / 'Setup.exe').write_bytes(b'tool' * 1000)
            selected, base, _ = pc2android.select_crysirror_executable(source)
            self.assertEqual(selected.name, 'Game2.exe')
            self.assertEqual(base.name, 'Game2.exe')

    def test_ascii_markers_require_token_boundaries(self):
        with tempfile.TemporaryDirectory() as temporary:
            source = Path(temporary)
            (source / 'Game.exe').write_bytes(b'original' * 100)
            (source / 'Disc.exe').write_bytes(b'mod')
            selected, base, _ = pc2android.select_crysirror_executable(source)
            self.assertEqual(selected.name, 'Game.exe')
            self.assertEqual(base.name, 'Game.exe')

    def test_stage_overlays_modified_executable_and_bundles_saves(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            source = root / 'source'
            source.mkdir()
            (source / 'Game.exe').write_bytes(b'original')
            (source / 'Game_chs.exe').write_bytes(b'translated')
            saves = source / 'SaveData'
            saves.mkdir()
            (saves / 'systemdata.dat').write_bytes(b'system')
            (saves / 'save01.dat').write_bytes(b'progress')
            staged = root / 'staged'
            result = pc2android.stage_crysirror_game(source, staged)
            self.assertEqual((staged / 'Game.exe').read_bytes(), b'translated')
            self.assertEqual((source / 'Game.exe').read_bytes(), b'original')
            self.assertEqual((staged / 'SaveData/systemdata.dat').read_bytes(), b'system')
            self.assertEqual((staged / 'SaveData/save01.dat').read_bytes(), b'progress')
            self.assertEqual(result['selected'], 'Game_chs.exe')
            self.assertEqual(result['save_directory'], 'SaveData')
            self.assertEqual(result['save_files'], 2)
            marker = (staged / pc2android.CRYSIRROR_BUILD_MARKER).read_text(encoding='utf-8')
            self.assertIn('variant=Game_chs.exe', marker)
            self.assertIn('saves=SaveData:2', marker)
            self.assertIn('tree=', marker)
            self.assertTrue(any('selected modified executable' in item for item in pc2android.REMEDIATION))
            self.assertTrue(any('first-launch save defaults' in item for item in pc2android.REMEDIATION))

    def test_host_template_streams_apk_assets_and_migrates_saves(self):
        host = ROOT / 'skills/pc2android/templates/crysirror-host/app/src/main/java/org/crysirror/player/MainActivity.java'
        text = host.read_text(encoding='utf-8')
        # Game bytes stay in the installing APK; no extracted second tree.
        self.assertIn('getPackageCodePath()', text)
        self.assertIn('asset_apk', text)
        self.assertIn('assets/game.zip', text)
        self.assertIn('deleteTree(legacy)', text)
        self.assertNotIn('copyAssetTree("game"', text)
        # Save seeds are small separate assets; saves are user-visible.
        self.assertIn('seedBundledSaves()', text)
        self.assertIn('save-seed/', text)
        self.assertIn('externalRoot()', text)
        self.assertIn('saves/bundled', text)
        self.assertIn('new String[]{"SaveData", "save", "saves"}', text)
        self.assertIn('copyAssetTree(path, saves)', text)
        self.assertIn('MotionEvent.ACTION_SCROLL', text)
        self.assertIn('MotionEvent.AXIS_VSCROLL', text)
        self.assertIn('1L << 47', text)
        self.assertIn('1L << 48', text)
        self.assertIn('KeyEvent.KEYCODE_PAGE_UP', text)
        self.assertIn('KeyEvent.KEYCODE_PAGE_DOWN', text)

    def test_game_asset_zip_is_stored_and_deterministic(self):
        import zipfile
        with tempfile.TemporaryDirectory() as temporary:
            staged = Path(temporary) / 'staged'
            (staged / 'GameData').mkdir(parents=True)
            (staged / 'GameData' / 'data1.pack').write_bytes(b'pack')
            (staged / 'Game.exe').write_bytes(b'exe')
            first = Path(temporary) / 'first.zip'
            second = Path(temporary) / 'second.zip'
            pc2android.write_game_asset_zip(staged, first)
            pc2android.write_game_asset_zip(staged, second)
            self.assertEqual(first.read_bytes(), second.read_bytes())
            with zipfile.ZipFile(first) as archive:
                self.assertEqual(
                    sorted(archive.namelist()),
                    ['Game.exe', 'GameData/data1.pack'])
                for info in archive.infolist():
                    self.assertEqual(info.compress_type, zipfile.ZIP_STORED)
                self.assertEqual(archive.read('GameData/data1.pack'), b'pack')


if __name__ == '__main__':
    unittest.main()
