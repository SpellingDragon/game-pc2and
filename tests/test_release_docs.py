"""03-docs release anchors: changelog elements, promo image source, version references.

Documentation is a release artifact here: the CHANGELOG entry must carry its four
elements, the promo PNG must stay reproducible from its checked-in HTML source
(a missing source turns this suite red), the CHANGELOG is the single backend
version source, SKILL carries no independent version, and the desktop version
stays consistent with its README. Everything is read from the working tree — no
network, no build.
"""
import re
import struct
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / 'skills' / 'pc2android' / 'scripts'
for entry in (ROOT, SCRIPTS):
    if str(entry) not in sys.path:
        sys.path.insert(0, str(entry))

CHANGELOG = ROOT / 'skills' / 'pc2android' / 'CHANGELOG.md'
SKILL = ROOT / 'skills' / 'pc2android' / 'SKILL.md'
DESKTOP_VERSION = ROOT / 'desktop' / 'VERSION'
DESKTOP_README = ROOT / 'desktop' / 'README.md'
PROMO_HTML = ROOT / 'docs' / 'images' / 'src' / 'studio-windows.html'
PROMO_PNG = ROOT / 'docs' / 'images' / 'studio-windows.png'

CHANGELOG_SECTION = '2.6.0'
CHANGELOG_ELEMENTS = ('内容', '影响范围', '触发条件', '自查方法')
PROMO_MIN_BYTES = 10000
PROMO_SIZE = (1600, 1220)


def changelog_section(text, version):
    match = re.search(rf'^## {re.escape(version)}[^\n]*\n(.*?)(?=^## |\Z)', text, re.M | re.S)
    return match.group(1) if match else None


def png_size(path):
    with open(path, 'rb') as handle:
        header = handle.read(24)
    if len(header) < 24 or header[:8] != b'\x89PNG\r\n\x1a\n' or header[12:16] != b'IHDR':
        raise AssertionError(f'{path} is not a PNG file')
    return struct.unpack('>II', header[16:24])


class TestReleaseDocs(unittest.TestCase):

    def test_changelog_has_four_elements(self):
        text = CHANGELOG.read_text(encoding='utf-8')
        section = changelog_section(text, CHANGELOG_SECTION)
        self.assertIsNotNone(section, f'CHANGELOG has no {CHANGELOG_SECTION} entry')
        for element in CHANGELOG_ELEMENTS:
            self.assertIn(element, section, f'{CHANGELOG_SECTION} entry misses {element}')
        self.assertIn('失败日志关键字', section)

    def test_promo_source_missing_fails(self):
        self.assertTrue(PROMO_HTML.is_file(), f'promo source missing: {PROMO_HTML}')
        self.assertTrue(PROMO_PNG.is_file(), f'promo image missing: {PROMO_PNG}')
        self.assertGreater(PROMO_PNG.stat().st_size, PROMO_MIN_BYTES)
        self.assertEqual(PROMO_SIZE, png_size(PROMO_PNG))
        source = PROMO_HTML.read_text(encoding='utf-8')
        self.assertIn('--window-size=1600,1220', source)
        self.assertIn('--screenshot=', source)

    def test_desktop_version_matches_readme(self):
        version = DESKTOP_VERSION.read_text(encoding='utf-8').strip()
        self.assertRegex(version, r'^\d+\.\d+\.\d+')
        readme = DESKTOP_README.read_text(encoding='utf-8')
        self.assertIn(version, readme)
        self.assertIn('加法', readme)
        self.assertIn('config.json', readme)

    def test_skill_documents_config_and_cli(self):
        text = SKILL.read_text(encoding='utf-8')
        for needle in ('config.json', '--export-workbook', '--target-language',
                       'auto|none|workbook|hymt3'):
            self.assertIn(needle, text)
        self.assertNotRegex(text, r'^\s*version:', 'SKILL.md must not carry an independent version')
        changelog_version = re.search(r'^## (\d+\.\d+\.\d+)', CHANGELOG.read_text(encoding='utf-8'), re.M)
        self.assertIsNotNone(changelog_version, 'CHANGELOG has no version entry')
        import studio_options
        self.assertEqual(changelog_version.group(1), studio_options.backend_version(SCRIPTS))


if __name__ == '__main__':
    unittest.main()
