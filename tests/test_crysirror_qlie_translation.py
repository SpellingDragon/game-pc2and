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


class CrySirrorQlieTranslationTests(unittest.TestCase):
    def setUp(self):
        pc2android.REMEDIATION.clear()

    def tearDown(self):
        pc2android.REMEDIATION.clear()

    def test_workbook_parser_extracts_changed_translations(self):
        with tempfile.TemporaryDirectory() as temporary:
            workbook = Path(temporary) / '文本对照.xlsx'
            write_workbook(workbook, [
                ('日本語', '中文'),
                ('同じ', '同じ'),
                ('原文', '译文'),
                ('別の文', '另一句话'),
            ])
            translations = pc2android.load_qlie_translation_workbook(workbook)
            self.assertEqual(translations, {'日本語': '中文', '別の文': '另一句话'})

    def test_workbook_parser_rejects_conflicting_duplicates(self):
        with tempfile.TemporaryDirectory() as temporary:
            workbook = Path(temporary) / 'translation.xlsx'
            write_workbook(workbook, [('日本語', '中文'), ('日本語', '另一种翻译')])
            with self.assertRaisesRegex(RuntimeError, 'conflict'):
                pc2android.load_qlie_translation_workbook(workbook)

    def test_stage_writes_translation_asset_and_marker(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            source = root / 'source'
            source.mkdir()
            (source / 'GameData').mkdir()
            write_workbook(source / '文本对照.xlsx', [('日本語', '中文')])
            staged = root / 'staged'
            result = pc2android.stage_crysirror_game(source, staged)
            payload = json.loads((staged / 'GameData' / pc2android.QLIE_TRANSLATION_FILE).read_text(encoding='utf-8'))
            self.assertEqual(payload, {'日本語': '中文'})
            self.assertEqual(
                json.loads((staged / pc2android.QLIE_TRANSLATION_FILE).read_text(encoding='utf-8')),
                payload,
            )
            self.assertEqual(result['translations'], 1)
            self.assertIn('tree=', (staged / pc2android.CRYSIRROR_BUILD_MARKER).read_text(encoding='utf-8'))
            self.assertTrue(any('QLIE text translations' in item for item in pc2android.REMEDIATION))

    def test_missing_workbook_leaves_game_unchanged(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            source = root / 'source'
            source.mkdir()
            staged = root / 'staged'
            result = pc2android.stage_crysirror_game(source, staged)
            self.assertEqual(result['translations'], 0)
            self.assertFalse((staged / pc2android.QLIE_TRANSLATION_FILE).exists())


if __name__ == '__main__':
    unittest.main()
