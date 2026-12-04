"""症状直译锚（一级 design D6/D8，R33）：用户原话 S1–S6 各一行。

用户视角端到端：导入游戏后看到什么选项、什么都不指定时发生什么、开启翻译是否
全自动、RPG Maker 游戏是否被翻译、旧后端是否仍能工作、README 是否说明了 Windows
图形界面。本文件首日红（tests/assert_studio_symptom_red.py 证红），实现完成后绿；
回滚本变更必红。测试名按 D6 冻结，改名 = 重开叶。
"""
import hashlib
import importlib.util
import json
import os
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

import qlie_localization  # noqa: E402

SYMPTOM_TESTS = (
    'test_user_sees_only_applicable_options',
    'test_no_option_means_recommended_default',
    'test_enabled_translation_runs_automatically',
    'test_rpgm_game_gets_translated_end_to_end',
    'test_legacy_backend_without_options_still_works',
    'test_readme_documents_windows_gui',
)


def load_module(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def pc2android():
    return load_module('pc2android', SCRIPTS / 'pc2android.py')


def write_xlsx(path, rows, headers=('原文', '译文')):
    ns = 'http://schemas.openxmlformats.org/spreadsheetml/2006/main'
    shared = [headers[0], headers[1]] + [cell for row in rows for cell in row]
    strings = ''.join(f'<si><t>{cell}</t></si>' for cell in shared)
    def cell_xml(ref, idx):
        return f'<c r="{ref}" t="s"><v>{idx}</v></c>'
    sheet = ['<row r="1">', cell_xml('A1', 0), cell_xml('B1', 1), '</row>']
    for number, row in enumerate(rows, start=2):
        base = 2 + (number - 2) * 2
        sheet.append(f'<row r="{number}">{cell_xml(f"A{number}", base)}{cell_xml(f"B{number}", base + 1)}</row>')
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
                         f'<workbook xmlns="{ns}" xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships">'
                         '<sheets><sheet name="对照" sheetId="1" r:id="rId1"/></sheets></workbook>')
        archive.writestr('xl/_rels/workbook.xml.rels', '<?xml version="1.0" encoding="UTF-8"?>'
                         '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
                         '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/worksheet" Target="worksheets/sheet1.xml"/>'
                         '<Relationship Id="rId2" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/sharedStrings" Target="sharedStrings.xml"/>'
                         '</Relationships>')
        archive.writestr('xl/worksheets/sheet1.xml', f'<?xml version="1.0" encoding="UTF-8"?>'
                         f'<worksheet xmlns="{ns}"><sheetData>{"".join(sheet)}</sheetData></worksheet>')
        archive.writestr('xl/sharedStrings.xml', f'<?xml version="1.0" encoding="UTF-8"?>'
                         f'<sst xmlns="{ns}" count="{len(shared)}" uniqueCount="{len(shared)}">{strings}</sst>')
    return path


def make_rpgm_game(root, workbook=None):
    www = root / 'www'
    (www / 'js').mkdir(parents=True)
    (www / 'data').mkdir()
    (www / 'fonts').mkdir()
    (www / 'js' / 'rpg_core.js').write_text('// rpg_core\n', encoding='utf-8')
    (www / 'fonts' / 'mplus-1p-regular.ttf').write_bytes(b'\x00\x00\x00\x00')
    (www / 'data' / 'Actors.json').write_text(
        json.dumps([{'id': 1, 'name': 'ハルカ', 'profile': '', 'nickname': ''}], ensure_ascii=False),
        encoding='utf-8')
    (www / 'data' / 'Map001.json').write_text(json.dumps({'id': 1, 'events': [{
        'id': 1, 'name': 'EV001', 'x': 1, 'y': 1, 'pages': [{'list': [
            {'code': 101, 'indent': 0, 'parameters': ['', 0, 0, 2]},
            {'code': 401, 'indent': 0, 'parameters': ['こんにちは']},
            {'code': 0, 'indent': 0, 'parameters': []},
        ]}]}]}, ensure_ascii=False), encoding='utf-8')
    if workbook:
        write_xlsx(root / workbook, [('こんにちは', '你好'), ('ハルカ', '遥')])
    return www


def script_bytes(lines):
    return ('\r\n'.join(lines) + '\r\n').encode('cp932')


def make_qlie_game(root, workbook=None, lines=None):
    (root / 'GameData').mkdir(parents=True)
    scripts = {'scenario\\sample.s': script_bytes(
        lines or ['こんにちは', 'ハルカ', '^select,手を出す,出さない'])}
    (root / 'GameData' / 'data1.pack').write_bytes(
        qlie_localization.build_override_pack(sorted(scripts.items())))
    if workbook:
        write_xlsx(root / workbook, [('こんにちは', '你好')])
    return root


def hash_tree(root):
    digest = hashlib.sha256()
    for path in sorted(p for p in Path(root).rglob('*') if p.is_file()):
        digest.update(str(path.relative_to(root)).encode('utf-8'))
        digest.update(path.read_bytes())
    return digest.hexdigest()


def parse(mod, argv):
    return mod.parse_args(argv + ['--dry-run'])


class TestSymptom(unittest.TestCase):

    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix='p2a-symptom-'))
        self.addCleanup(shutil.rmtree, self.tmp, True)

    def test_user_sees_only_applicable_options(self):
        mod = pc2android()
        studio_options = load_module('studio_options', SCRIPTS / 'studio_options.py')
        rpgm = self.tmp / 'rpgm'
        rpgm.mkdir()
        make_rpgm_game(rpgm, workbook='文本对照.xlsx')
        qlie = self.tmp / 'qlie'
        qlie.mkdir()
        make_qlie_game(qlie, workbook='文本对照.xlsx')
        rpgm_payload = mod.studio_inspect(str(rpgm))
        qlie_payload = mod.studio_inspect(str(qlie))
        self.assertEqual(1, rpgm_payload['contract'])
        rpgm_ids = [option['id'] for option in rpgm_payload['options']]
        qlie_ids = [option['id'] for option in qlie_payload['options']]
        self.assertIn('cheat', rpgm_ids)
        self.assertIn('localization', rpgm_ids)
        self.assertIn('localization', qlie_ids)
        self.assertNotIn('cheat', qlie_ids)
        rebuilt = [option['id'] for option in studio_options.build_options({
            'engine': rpgm_payload['engine'], 'workbook': rpgm_payload['workbook']})]
        self.assertEqual(rpgm_ids, rebuilt)
        bare = self.tmp / 'bare'
        bare.mkdir()
        make_rpgm_game(bare)
        bare_payload = mod.studio_inspect(str(bare))
        bare_ids = [option['id'] for option in bare_payload['options']]
        self.assertIn('localization', bare_ids)
        self.assertIsNone(bare_payload['workbook'])
        localization = next(option for option in bare_payload['options'] if option['id'] == 'localization')
        self.assertIn('hymt3', [choice['value'] for choice in localization['choices']])

    def test_no_option_means_recommended_default(self):
        mod = pc2android()
        import hymt3_settings
        with_workbook = self.tmp / 'with'
        with_workbook.mkdir()
        make_rpgm_game(with_workbook, workbook='文本对照.xlsx')
        without = self.tmp / 'without'
        without.mkdir()
        make_rpgm_game(without)
        args = mod.parse_args(['--source', str(with_workbook), '--name', 'x', '--application-id', 'com.example.x',
                               '--dry-run'])
        self.assertEqual('auto', args.localization_source)
        with mock.patch.object(hymt3_settings, 'ensure_model_chain', side_effect=AssertionError('no download')):
            plan_with = mod.plan_localization(with_workbook, args)
            args_without = mod.parse_args(['--source', str(without), '--name', 'x', '--application-id', 'com.example.x',
                                           '--dry-run'])
            plan_without = mod.plan_localization(without, args_without)
        self.assertEqual('workbook', plan_with['route'])
        self.assertEqual('none', plan_without['route'])

    def test_enabled_translation_runs_automatically(self):
        mod = pc2android()
        import hymt3_settings
        home = self.tmp / 'home'
        home.mkdir()
        game = self.tmp / 'qlie'
        game.mkdir()
        make_qlie_game(game, workbook='文本对照.xlsx')
        model = self.tmp / 'model.gguf'
        model.write_bytes(b'ggml')
        args = parse(mod, ['--source', str(game), '--name', 'x', '--application-id', 'com.example.x',
                           '--localization-source', 'hymt3'])
        with mock.patch.dict(os.environ, {'PC2ANDROID_HOME': str(home)}):
            result = mod.run_hymt3_translation(
                game, ['こんにちは'], args,
                translator=lambda text: '你好',
                downloader=lambda *a, **k: model,
                probe=lambda workers: float(workers),
            )
        self.assertEqual('zh-Hans', result['target_language'])
        self.assertEqual(str(model), str(result['model']))
        self.assertGreater(result['workers'], 0)
        self.assertEqual({'こんにちは': '你好'}, result['translations'])
        self.assertTrue(Path(result['cache']).is_file())
        self.assertEqual(result['workers'], hymt3_settings.autotune_workers(
            lambda workers: float(workers), result['workers']))

    def test_rpgm_game_gets_translated_end_to_end(self):
        mod = pc2android()
        rpgm_localization = load_module('rpgm_localization', SCRIPTS / 'rpgm_localization.py')
        font_fallback = load_module('font_fallback', SCRIPTS / 'font_fallback.py')
        from localization import LocalizationCatalog
        game = self.tmp / 'game'
        game.mkdir()
        make_rpgm_game(game, workbook='文本对照.xlsx')
        before = hash_tree(game)
        assets = self.tmp / 'assets'
        shutil.copytree(game / 'www', assets)
        codes_before = [c['code'] for c in json.loads((assets / 'data' / 'Map001.json').read_text(encoding='utf-8'))['events'][0]['pages'][0]['list']]
        report = rpgm_localization.apply_translations(
            assets, LocalizationCatalog.from_exact_map({'こんにちは': '你好', 'ハルカ': '遥'}, 'rpgm'))
        map_text = json.loads((assets / 'data' / 'Map001.json').read_text(encoding='utf-8'))
        self.assertEqual('你好', map_text['events'][0]['pages'][0]['list'][1]['parameters'][0])
        self.assertEqual('遥', json.loads((assets / 'data' / 'Actors.json').read_text(encoding='utf-8'))[0]['name'])
        self.assertEqual(codes_before, [c['code'] for c in map_text['events'][0]['pages'][0]['list']])
        self.assertGreaterEqual(report['matched'], 2)
        assets2 = self.tmp / 'assets2'
        shutil.copytree(game / 'www', assets2)
        args = parse(mod, ['--source', str(game), '--name', 'x', '--application-id', 'com.example.x',
                           '--localization-source', 'workbook'])
        mod.localize_webview_assets(assets2, args)
        self.assertEqual('你好', json.loads((assets2 / 'data' / 'Map001.json').read_text(encoding='utf-8'))
                         ['events'][0]['pages'][0]['list'][1]['parameters'][0])
        font = self.tmp / 'cjk.otf'
        font_fallback.ensure_glyph_coverage(assets2, '你好遥', downloader=lambda *a, **k: self._build_font(font, '你好遥'))
        self.assertEqual(before, hash_tree(game))

    @staticmethod
    def _build_font(path, text):
        from fontTools.fontBuilder import FontBuilder
        from fontTools.pens.ttGlyphPen import TTGlyphPen
        builder = FontBuilder(1000, isTTF=True)
        names = ['.notdef'] + [f'uni{ord(ch):04X}' for ch in sorted(set(text))]
        builder.setupGlyphOrder(names)
        builder.setupCharacterMap({ord(ch): f'uni{ord(ch):04X}' for ch in sorted(set(text))})
        builder.setupGlyf({name: TTGlyphPen(None).glyph() for name in names})
        builder.setupHorizontalMetrics({name: (500, 0) for name in names})
        builder.setupHorizontalHeader(ascent=800, descent=-200)
        builder.setupNameTable({'familyName': 'P2A Test', 'styleName': 'Regular'})
        builder.setupOS2()
        builder.setupPost()
        builder.save(str(path))
        return path

    def test_legacy_backend_without_options_still_works(self):
        launch = load_module('launch_adapter', ROOT / 'desktop' / 'Launch.py')
        payload = {'contract': 1, 'engine': 'rmmv', 'name': 'x', 'application_id': 'com.example.x'}
        self.assertEqual(['--dry-run'], launch.build_flags_from_options(
            payload, {'keep_work': False, 'dry_run': True, 'cheat': False}))
        self.assertEqual(sorted(['--keep-work', '--cheat']), sorted(launch.build_flags_from_options(
            payload, {'keep_work': True, 'dry_run': False, 'cheat': True})))

    def test_readme_documents_windows_gui(self):
        for name, section in (('README.zh-CN.md', 'Windows 图形界面'), ('README.md', 'Windows desktop app')):
            text = (ROOT / name).read_text(encoding='utf-8')
            self.assertIn(section, text, name)
            self.assertIn('config.json', text, name)
            self.assertRegex(text, r'RPG Maker[^\n]*(翻译|translat)', name)
        self.assertTrue((ROOT / 'docs' / 'images' / 'studio-windows.png').is_file())


if __name__ == '__main__':
    unittest.main()
