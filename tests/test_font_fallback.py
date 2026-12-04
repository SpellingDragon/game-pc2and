"""02.4 glyph coverage detection and self-healing font injection.

A gap in the game's own fonts is the only reason to download anything; a source
that fails or that arrives without the missing glyphs must never leave a partial
font behind, and a total failure must not throw away a finished translation.

02.6's real-path case downloads from the first font source and only runs with
``PC2A_NETWORK_TEST=1``.
"""
import os
import shutil
import sys
import tempfile
import unittest
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / 'skills' / 'pc2android' / 'scripts'
for entry in (ROOT, SCRIPTS):
    if str(entry) not in sys.path:
        sys.path.insert(0, str(entry))

import font_fallback
from tests import fixtures_rpgm

TRANSLATED = '你好遥'
MISSING = [ord('你'), ord('好'), ord('遥')]
INJECTED_FONT = 'pc2a-source-han.otf'
PARTIAL_FONT = 'pc2a-source-han.otf.part'


@unittest.skipUnless(font_fallback.fonttools_available(),
                     'fontTools is required to read and verify a cmap')
class TestFontFallback(unittest.TestCase):

    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix='p2a-font-'))
        self.addCleanup(shutil.rmtree, self.tmp, True)
        self.game = fixtures_rpgm.write_assets(self.tmp / 'game')
        self.game_hash = fixtures_rpgm.hash_tree(self.game)
        self.assets = fixtures_rpgm.write_assets(self.tmp / 'assets')
        self.font = self.tmp / 'cjk.otf'

    def downloader(self, text=TRANSLATED, calls=None):
        def fetch(url, destination):
            if calls is not None:
                calls.append(url)
            return fixtures_rpgm.build_font(self.font, text)
        return fetch

    def test_font_coverage_injected_when_missing(self):
        calls = []
        result = font_fallback.ensure_glyph_coverage(
            self.assets, TRANSLATED, downloader=self.downloader(calls=calls))
        self.assertEqual([font_fallback.FONT_SOURCES[0]], calls)
        self.assertFalse(result['covered'])
        self.assertEqual(MISSING, result['missing'])
        self.assertTrue(result['injected'])
        self.assertIsNone(result['fallback'])
        self.assertEqual(str(self.assets / 'fonts' / INJECTED_FONT), result['font_path'])
        self.assertTrue(Path(result['font_path']).is_file())
        css = (self.assets / 'css' / 'pc2a-font.css').read_text(encoding='utf-8')
        self.assertIn('@font-face', css)
        self.assertIn(f'font-family: "{font_fallback.FONT_FAMILY}"', css)
        self.assertIn(f'"{font_fallback.FONT_FAMILY}", GameFont, sans-serif', css)
        self.assertIn('css/pc2a-font.css', (self.assets / 'index.html').read_text(encoding='utf-8'))
        self.assertEqual(self.game_hash, fixtures_rpgm.hash_tree(self.game))

    def test_font_download_failure_falls_back_to_system_font(self):
        def fetch(url, destination):
            raise RuntimeError('offline')

        result = font_fallback.ensure_glyph_coverage(self.assets, TRANSLATED, downloader=fetch)
        self.assertFalse(result['covered'])
        self.assertFalse(result['injected'])
        self.assertIsNone(result['font_path'])
        self.assertEqual('system', result['fallback'])
        self.assertEqual(MISSING, result['missing'])
        failures = [note for note in result['notes'] if note.startswith('font source failed')]
        self.assertEqual(len(font_fallback.FONT_SOURCES), len(failures))
        self.assertTrue(any('font' in note for note in result['notes']))
        self.assertFalse((self.assets / 'fonts' / INJECTED_FONT).exists())
        self.assertFalse((self.assets / 'fonts' / PARTIAL_FONT).exists())
        self.assertFalse((self.assets / 'css').exists())

    def test_font_skipped_when_covered(self):
        fixtures_rpgm.build_font(self.assets / 'fonts' / 'game.ttf', TRANSLATED)
        calls = []
        result = font_fallback.ensure_glyph_coverage(
            self.assets, TRANSLATED,
            downloader=lambda url, destination: calls.append(url))
        self.assertTrue(result['covered'])
        self.assertEqual([], result['missing'])
        self.assertFalse(result['injected'])
        self.assertIsNone(result['font_path'])
        self.assertIsNone(result['fallback'])
        self.assertEqual([], calls)
        self.assertFalse((self.assets / 'css').exists())

    def test_font_unreadable_game_font_counts_as_no_coverage(self):
        result = font_fallback.ensure_glyph_coverage(
            self.assets, TRANSLATED, downloader=self.downloader())
        self.assertTrue(any('mplus-1p-regular.ttf' in note for note in result['notes']))
        self.assertTrue(result['injected'])

    def test_font_source_without_the_missing_glyphs_is_rejected(self):
        result = font_fallback.ensure_glyph_coverage(
            self.assets, TRANSLATED, downloader=self.downloader(text='你好'))
        self.assertFalse(result['injected'])
        self.assertEqual('system', result['fallback'])
        self.assertTrue(any('does not cover' in note for note in result['notes']))
        self.assertFalse((self.assets / 'fonts' / INJECTED_FONT).exists())
        self.assertFalse((self.assets / 'fonts' / PARTIAL_FONT).exists())

    def test_font_retry_reuses_the_injected_font(self):
        calls = []
        fetch = self.downloader(calls=calls)
        first = font_fallback.ensure_glyph_coverage(self.assets, TRANSLATED, downloader=fetch)
        second = font_fallback.ensure_glyph_coverage(self.assets, TRANSLATED, downloader=fetch)
        self.assertEqual(first['missing'], second['missing'])
        self.assertEqual(first['font_path'], second['font_path'])
        self.assertEqual([font_fallback.FONT_SOURCES[0]], calls)
        self.assertTrue(second['injected'])
        self.assertFalse(second['covered'])
        self.assertEqual(self.game_hash, fixtures_rpgm.hash_tree(self.game))

    def test_font_control_characters_do_not_force_a_download(self):
        fixtures_rpgm.build_font(self.assets / 'fonts' / 'game.ttf', 'ok')
        calls = []
        result = font_fallback.ensure_glyph_coverage(
            self.assets, 'ok\n\t ', downloader=lambda url, destination: calls.append(url))
        self.assertTrue(result['covered'])
        self.assertEqual([], calls)

    @unittest.skipUnless(os.environ.get('PC2A_NETWORK_TEST') == '1',
                         'set PC2A_NETWORK_TEST=1 to download from the real font source')
    def test_font_source_direct_link_is_opentype_and_covers_missing_glyphs(self):
        # 02.6 真实路径，分两步。首段只够验魔数：首源直链 HTTP 200 且开头是 OTF
        # 魔数 ``OTTO``。完整下载走生产路径（不注入下载器），由
        # ensure_glyph_coverage 下载后按 cmap 覆盖复验再注入。
        url = font_fallback.FONT_SOURCES[0]
        self.assertTrue(url.endswith('/NotoSansSC-Regular.otf'))
        with urllib.request.urlopen(urllib.request.Request(url),
                                    timeout=font_fallback.FONT_TIMEOUT_S) as response:
            self.assertEqual(200, response.status)
            self.assertEqual(b'OTTO', response.read(4096)[:4])
        result = font_fallback.ensure_glyph_coverage(self.assets, TRANSLATED)
        self.assertFalse(result['covered'])
        self.assertEqual(MISSING, result['missing'])
        self.assertTrue(result['injected'])
        self.assertIsNone(result['fallback'])
        font_path = self.assets / 'fonts' / INJECTED_FONT
        self.assertEqual(str(font_path), result['font_path'])
        with open(font_path, 'rb') as stream:
            self.assertEqual(b'OTTO', stream.read(4))
        # 完整字体（8 MB 量级），不是只含首段的截断文件。
        self.assertGreater(font_path.stat().st_size, 1 << 20)
        from fontTools.ttLib import TTFont
        with open(font_path, 'rb') as stream:
            with TTFont(stream, lazy=True) as font:
                cmap = font.getBestCmap()
        self.assertTrue(set(MISSING).issubset(cmap))
        self.assertIn('@font-face', (self.assets / 'css' / 'pc2a-font.css').read_text(encoding='utf-8'))
        self.assertFalse((self.assets / 'fonts' / PARTIAL_FONT).exists())
        self.assertEqual(self.game_hash, fixtures_rpgm.hash_tree(self.game))


if __name__ == '__main__':
    unittest.main()
