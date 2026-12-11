"""Workbook terminology columns and the two-step pivot pass.

Term columns (``术语原文``/``术语译文``) join the glossary; the pivot language
(config-only, experimental) translates small languages through a hub language
while the retry policy still validates the final text.
"""
import argparse
import json
import shutil
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / 'skills' / 'pc2android' / 'scripts'
for entry in (ROOT, SCRIPTS):
    if str(entry) not in sys.path:
        sys.path.insert(0, str(entry))

import hymt3_settings  # noqa: E402
from tests import fixtures_rpgm  # noqa: E402
from tests.test_studio_options_symptom import pc2android  # noqa: E402

HEADERS = ('原文', '译文', '术语原文', '术语译文')


def write_xlsx4(path, rows):
    namespace = 'http://schemas.openxmlformats.org/spreadsheetml/2006/main'
    shared = list(HEADERS) + [cell for row in rows for cell in row]
    strings = ''.join(f'<si><t>{cell}</t></si>' for cell in shared)

    def cell_xml(reference, index):
        return f'<c r="{reference}" t="s"><v>{index}</v></c>'

    columns = 'ABCD'
    sheet = ['<row r="1">' + ''.join(
        cell_xml(f'{columns[i]}1', i) for i in range(len(HEADERS))) + '</row>']
    for number, row in enumerate(rows, start=2):
        base = len(HEADERS) + (number - 2) * len(HEADERS)
        sheet.append(f'<row r="{number}">' + ''.join(
            cell_xml(f'{columns[i]}{number}', base + i) for i in range(len(row))) + '</row>')
    with zipfile.ZipFile(path, 'w') as archive:
        archive.writestr('[Content_Types].xml', '<?xml version="1.0" encoding="UTF-8"?>'
                         '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
                         '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
                         '<Default Extension="xml" ContentType="application/xml"/>'
                         '<Override PartName="/xl/workbook.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet.main+xml"/>'
                         '<Override PartName="/xl/worksheets/sheet1.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml"/>'
                         '<Override PartName="/xl/sharedStrings.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.sharedStrings+xml"/>'
                         '</Types>')
        archive.writestr('_rels/.rels', '<?xml version="1.0" encoding="UTF-8"?>'
                         '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
                         '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="xl/workbook.xml"/>'
                         '</Relationships>')
        archive.writestr('xl/workbook.xml', f'<?xml version="1.0" encoding="UTF-8"?>'
                         f'<workbook xmlns="{namespace}"><sheets><sheet name="对照" sheetId="1" r:id="rId1"/></sheets></workbook>')
        archive.writestr('xl/_rels/workbook.xml.rels', '<?xml version="1.0" encoding="UTF-8"?>'
                         '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
                         '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/worksheet" Target="worksheets/sheet1.xml"/>'
                         '<Relationship Id="rId2" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/sharedStrings" Target="sharedStrings.xml"/>'
                         '</Relationships>')
        archive.writestr('xl/worksheets/sheet1.xml', f'<?xml version="1.0" encoding="UTF-8"?>'
                         f'<worksheet xmlns="{namespace}"><sheetData>{"".join(sheet)}</sheetData></worksheet>')
        archive.writestr('xl/sharedStrings.xml', f'<?xml version="1.0" encoding="UTF-8"?>'
                         f'<sst xmlns="{namespace}" count="{len(shared)}" uniqueCount="{len(shared)}">{strings}</sst>')
    return path


class TestTermColumns(unittest.TestCase):

    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix='p2a-terms-'))
        self.addCleanup(shutil.rmtree, self.tmp, True)

    def test_load_terms_reads_the_term_columns(self):
        module = pc2android()
        workbook = write_xlsx4(self.tmp / '文本对照.xlsx', [
            ('日本語', '中文', '日本語', '日语'),
            ('ハルカ', '遥', '', ''),
        ])
        self.assertEqual([('日本語', '日语')], module.load_workbook_terms(workbook))

    def test_plan_reports_terms_of_the_chosen_workbook(self):
        game = fixtures_rpgm.write_assets(self.tmp / 'game')
        write_xlsx4(game / '文本对照.xlsx', [('こんにちは', '你好', 'こんにちは', '您好')])
        module = pc2android()
        args = argparse.Namespace(engine='auto', localization_source='auto')
        plan = module.plan_localization(game, args)
        self.assertEqual([('こんにちは', '您好')], plan['terms'])

    def test_explicit_terms_are_enforced_and_keyed_into_the_cache(self):
        module = pc2android()
        args = argparse.Namespace(hymt3_settings={}, target_language='zh-Hans', hymt3_workers=1)
        first, first_report = module.prepare_hymt3_catalog(
            self.tmp, args, rows=['日本語'], translator=lambda text: '日本語です',
            cache=self.tmp / 'first.json', extra_terms=[('日本語', '日语')])
        # Model output is respected verbatim without post-rewrite; explicit terms guide prompts and key the cache.
        self.assertEqual('日本語です', first.exact_map()['日本語'])
        self.assertEqual(1, first_report['terms'])
        prompt = module.hymt3_structured_prompt(['日本語'], 'zh-Hans', [('日本語', '日语')])
        self.assertIn('日本語 → 日语', prompt)
        second, second_report = module.prepare_hymt3_catalog(
            self.tmp, args, rows=['日本語'], translator=lambda text: '日本語です',
            cache=self.tmp / 'second.json', extra_terms=[('日本語', '日本语')])
        self.assertNotEqual(first_report['content_key'], second_report['content_key'])

    def test_pivot_language_is_read_from_the_config(self):
        args = argparse.Namespace()
        settings = {'hymt3': {'pivot_language': 'en'}}
        resolved = hymt3_settings.resolve_settings(args, settings)
        self.assertEqual('en', resolved['pivot_language'])


class TestPivotPass(unittest.TestCase):

    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix='p2a-pivot-'))
        self.addCleanup(shutil.rmtree, self.tmp, True)

    def test_pivot_runs_two_structured_passes(self):
        module = pc2android()
        args = argparse.Namespace(hymt3_settings={'pivot_language': 'en'},
                                  target_language='zh-Hans', hymt3_workers=1)
        prompts = []

        def fake_request(server, prompt, max_tokens=1024, schema=None):
            prompts.append(prompt)
            if 'English' in prompt:
                return json.dumps(['Hello'], ensure_ascii=False)
            return json.dumps(['你好'], ensure_ascii=False)

        with mock.patch.object(module, 'hymt3_request', side_effect=fake_request), \
                mock.patch.object(module.glossary_lib, 'build',
                        return_value=([], {'strategy': 'hybrid'})):
            catalog, report = module.prepare_hymt3_catalog(
                self.tmp, args, rows=['こんにちは'], server='http://fake',
                cache=self.tmp / 'cache.json', target_language='zh-Hans')
        self.assertEqual({'こんにちは': '你好'}, catalog.exact_map())
        self.assertEqual('en', report['pivot'])
        self.assertEqual(2, len(prompts))
        self.assertIn('English', prompts[0])
        self.assertIn('简体中文', prompts[1])

    def test_invalid_pivot_is_rejected(self):
        module = pc2android()
        args = argparse.Namespace(hymt3_settings={'pivot_language': 'klingon'},
                                  target_language='zh-Hans', hymt3_workers=1)
        with self.assertRaises(ValueError) as caught:
            module.prepare_hymt3_catalog(
                self.tmp, args, rows=['こんにちは'], server='http://fake',
                cache=self.tmp / 'cache.json', target_language='zh-Hans')
        self.assertIn('klingon', str(caught.exception))


if __name__ == '__main__':
    unittest.main()
