import importlib.util
import json
import tempfile
import unittest
import zipfile
from pathlib import Path
from xml.sax.saxutils import escape


ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / 'skills/pc2android/scripts/pc2android.py'
SPEC = importlib.util.spec_from_file_location('pc2android', SCRIPT)
pc2android = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(pc2android)
import qlie_localization


def write_workbook(path, pairs):
    strings = []
    indexes = {}
    for source, target in pairs:
        for value in (source, target):
            if value not in indexes:
                indexes[value] = len(strings)
                strings.append(value)
    shared = ['<?xml version="1.0" encoding="UTF-8"?>']
    shared.append('<sst xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main" count="{}" uniqueCount="{}">'.format(len(strings) * len(pairs), len(strings)))
    for value in strings:
        shared.append('<si><t xml:space="preserve">{}</t></si>'.format(escape(value)))
    shared.append('</sst>')
    rows = ['<?xml version="1.0" encoding="UTF-8"?>']
    rows.append('<worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main"><sheetData>')
    for index, (source, target) in enumerate(pairs, 1):
        rows.append('<row r="{0}"><c r="A{0}" t="s"><v>{1}</v></c><c r="B{0}" t="s"><v>{2}</v></c></row>'.format(index, indexes[source], indexes[target]))
    rows.append('</sheetData></worksheet>')
    with zipfile.ZipFile(path, 'w') as archive:
        archive.writestr('xl/sharedStrings.xml', ''.join(shared))
        archive.writestr('xl/worksheets/sheet1.xml', ''.join(rows))


def script_bytes(lines):
    return ('\r\n'.join(lines) + '\r\n').encode('cp932')


def write_pack(path, scripts):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(qlie_localization.build_override_pack(sorted(scripts.items())))


class QlieLocalizationTests(unittest.TestCase):
    def setUp(self):
        pc2android.REMEDIATION.clear()

    def tearDown(self):
        pc2android.REMEDIATION.clear()

    def make_game(self, root, lines=None, with_modified=True):
        game = root / 'source'
        game.mkdir()
        write_pack(game / 'GameData/data6.pack', {
            'scenario\\test.s': script_bytes(lines or ['日本語', 'そのまま', '^select,手を出す,出さない']),
        })
        (game / 'game.exe').write_bytes(b'BASE')
        if with_modified:
            (game / 'game_chs_patch.exe').write_bytes(b'MODIFIED' * 256)
        write_workbook(game / '文本对照.xlsx', [
            ('日本語', '中文'),
            ('別の文', '另一句'),
            ('手を出す,出さない', '伸手，不伸手'),
        ])
        return game

    def test_stage_injects_pack_and_uses_original_executable(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            source = self.make_game(root)
            staged = root / 'staged'
            result = pc2android.stage_crysirror_game(source, staged)
            localization = result['localization']
            self.assertEqual(localization['catalog_entries'], 3)
            self.assertEqual(localization['matched_sources'], 2)
            self.assertEqual(localization['changed_scripts'], 1)
            self.assertEqual(localization['pack'], 'GameData/data8.pack')
            self.assertEqual(result['translations'], 2)
            self.assertFalse((staged / 'game_chs_patch.exe').exists())
            self.assertEqual((staged / 'game.exe').read_bytes(), b'BASE')
            marker = (staged / pc2android.CRYSIRROR_BUILD_MARKER).read_text(encoding='utf-8')
            self.assertIn('variant=game.exe', marker)
            scripts = qlie_localization.extract_scripts(staged, staged / 'game.exe')
            text = scripts['scenario\\test.s'].decode('utf-16')
            self.assertIn('中文', text)
            self.assertIn('そのまま', text)
            self.assertIn('^select,伸手,不伸手', text)
            self.assertTrue(any('localized script files' in item for item in pc2android.REMEDIATION))
            self.assertTrue(any('staged original executable' in item for item in pc2android.REMEDIATION))

    def test_stage_without_workbook_keeps_modified_executable(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            source = self.make_game(root)
            (source / '文本对照.xlsx').unlink()
            staged = root / 'staged'
            result = pc2android.stage_crysirror_game(source, staged)
            self.assertIsNone(result['localization'])
            self.assertEqual(result['translations'], 0)
            self.assertEqual((staged / 'game.exe').read_bytes(), b'MODIFIED' * 256)
            self.assertFalse((staged / 'GameData/data8.pack').exists())

    def test_unrelated_catalog_fails_instead_of_shipping_untranslated_scripts(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            source = self.make_game(root)
            write_workbook(source / '文本对照.xlsx', [('全く別の文', '完全不同的句子')])
            with self.assertRaisesRegex(RuntimeError, 'matched no catalog text'):
                pc2android.stage_crysirror_game(source, root / 'staged')
            self.assertEqual(
                sorted(path.name for path in (source / 'GameData').glob('data*.pack')),
                ['data6.pack'],
            )

    def test_override_pack_uses_next_free_slot(self):
        with tempfile.TemporaryDirectory() as temporary:
            game = Path(temporary)
            write_pack(game / 'GameData/data8.pack', {
                'scenario\\test.s': script_bytes(['日本語']),
            })
            write_pack(game / 'GameData/data9.pack', {
                'scenario\\other.s': script_bytes(['別の文']),
            })
            catalog = pc2android.LocalizationCatalog.from_exact_map(
                {'日本語': '中文'}, 'qlie', source_name='workbook.xlsx',
            )
            report = qlie_localization.localize_qlie_game(game, catalog)
            self.assertEqual(report['pack'], 'GameData/data10.pack')
            self.assertTrue((game / report['pack']).is_file())

    def test_select_options_are_split_into_two_commands(self):
        catalog = pc2android.LocalizationCatalog.from_exact_map({
            '日本語': '中文',
            '手を出す,出さない': '伸手，不伸手',
        }, 'qlie')
        changed, stats = qlie_localization.apply_catalog({
            'scenario\\test.s': script_bytes(['日本語', '^select,手を出す,出さない']),
        }, catalog)
        text = changed['scenario\\test.s'].decode('utf-16')
        self.assertTrue(changed['scenario\\test.s'].startswith(b'\xFF\xFE'))
        self.assertEqual(text, '中文\r\n^select,伸手,不伸手\r\n')
        self.assertEqual(stats['matched_sources'], 2)

    def test_pack_round_trip_preserves_entry_names_and_payloads(self):
        with tempfile.TemporaryDirectory() as temporary:
            path = Path(temporary) / 'data8.pack'
            entries = [
                ('scenario\\a.s', b'\xFF\xFE' + '中文'.encode('utf-16-le')),
                ('scenario\\sub\\b.s', b'plain'),
            ]
            path.write_bytes(qlie_localization.build_override_pack(entries))
            qlie_localization._verify_override_pack(path, entries)
            seed, parsed, _ = qlie_localization._parse_pack(path)
            self.assertEqual([entry.name for entry in parsed], [name for name, _ in entries])
            self.assertTrue(all(not entry.encrypted and not entry.compressed for entry in parsed))

    def test_filepack31_is_rejected(self):
        with tempfile.TemporaryDirectory() as temporary:
            path = Path(temporary) / 'data8.pack'
            path.write_bytes(b'\0' * 64 + b'FilePackVer3.1\0\0' + b'\0' * 12)
            with self.assertRaisesRegex(RuntimeError, 'FilePackVer3.1'):
                qlie_localization._parse_pack(path)


if __name__ == '__main__':
    unittest.main()
