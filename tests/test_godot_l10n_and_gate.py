"""Godot localization and gate anchor tests (leaves 05.2 and 05.3).

Leaf 05.2 positive anchor: test_godot_extract_apply_and_studio_options
Leaf 05.2 negative anchor: test_godot_l10n_rejects_missing_project_config
Leaf 05.2 consumer anchor: localization_adapters.adapter_for
Leaf 05.3 positive anchor: test_godot_l10n_resource_derivation_and_unified_gate
Leaf 05.3 negative anchor: test_godot_gate_rejects_missing_evidence

The fixtures are self-authored Godot 4 GDScript, Godot 3 GDScript and Godot 4
C# projects in the real text formats (.tscn/.gd/.cs/.csv/.po plus project.godot
and a generated TTF fixture), plus PCK v1/v2, embedded PCK, .stex/.ctex and APK
layouts. The production modules run without mocking their own logic; every check
re-reads the written bytes or hashes the original tree.
"""
import argparse
import ast
import hashlib
import json
import math
import os
import shutil
import struct
import subprocess
import sys
import tempfile
import types
import unittest
import wave
import zipfile
import zlib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / 'skills' / 'pc2android' / 'scripts'
if str(SCRIPTS) not in sys.path:
    sys.path.insert(0, str(SCRIPTS))

import godot_backend as godot  # noqa: E402
import godot_localization  # noqa: E402
import localization_adapters  # noqa: E402
import localization_table  # noqa: E402
import pc2android  # noqa: E402
import render_evidence  # noqa: E402
import studio_options  # noqa: E402

SCENE_TEXT = '''[gd_scene load_steps=2 format=3]

[ext_resource type="Script" path="res://main.gd" id="1"]

[node name="Main" type="Control"]
text = "开始冒险"
title = "冒険の始まり"
dialog_text = "对话内容"
placeholder_text = "名前を入力"
tooltip_text = "点击这里"
hint_tooltip = "ヒント"
window_title = "ウィンドウ"
'''

GDSCRIPT_TEXT = r'''extends Control

var dialogue = "こんにちは"

func _ready():
	# "コメント内の文字列は対象外"
	print(tr("Start Game"))
	print(tr("メニュー"))
	print(tr("Line\nTwo \"quoted\""))
	print(tr("res://icon.png"))
	print(tr("12345"))
	print(tr("   "))
	var empty = ""
	print("既存のセリフ")
'''

CSHARP_TEXT = r'''using Godot;

public partial class Main : Node
{
    private string dialogue = "こんにちは、世界";

    public override void _Ready()
    {
        GD.Print(Tr("Start Game"));
        GD.Print(Tr(@"Line\nTwo ""quoted"""));
        var path = "user://save.dat";
        // Tr("コメント")
        var text = "既存のセリフ";
    }
}
'''

CSV_TEXT = 'keys,en\nはじめから,New Game\n'

PO_TEXT = r'''msgid ""
msgstr ""
"Language: ja\n"

msgid "既存の原文"
msgstr "Existing"

msgid "Escaped \"quote\"\nline"
msgstr "x"
'''

FIXED_TARGETS = {
    'こんにちは': '你好',
    'Start Game': '开始游戏',
    'Menu': '菜单',
    'メニュー': '菜单',
    'Line\nTwo "quoted"': '译文"引号"\n换行',
    'Line\\nTwo "quoted"': '字面换行"引号"',
    'Escaped "quote"\nline': '转义"引号"\n行',
}

EXPECTED_SOURCES = {
    'v4': (
        'こんにちは', 'Start Game', 'メニュー', 'Line\nTwo "quoted"', '既存のセリフ',
        '开始冒险', '冒険の始まり', '对话内容', '名前を入力', '点击这里', 'ヒント',
        'ウィンドウ', 'はじめから', 'New Game', '既存の原文', 'Escaped "quote"\nline',
    ),
    'v3': (
        'こんにちは', 'Start Game', 'メニュー', 'Line\nTwo "quoted"', '既存のセリフ',
        '开始冒险', '冒険の始まり', '对话内容', '名前を入力', '点击这里', 'ヒント',
        'ウィンドウ', 'はじめから', 'New Game', '既存の原文', 'Escaped "quote"\nline',
    ),
    'cs': (
        'こんにちは、世界', 'Start Game', 'Line\\nTwo "quoted"', '既存のセリフ',
        '开始冒险', '冒険の始まり', '对话内容', '名前を入力', '点击这里', 'ヒント',
        'ウィンドウ', 'はじめから', 'New Game', '既存の原文', 'Escaped "quote"\nline',
    ),
}


def tree_digest(root):
    root = Path(root)
    digest = hashlib.sha256()
    for path in sorted(item for item in root.rglob('*') if item.is_file()):
        digest.update(path.relative_to(root).as_posix().encode('utf-8'))
        digest.update(b'\0')
        digest.update(hashlib.sha256(path.read_bytes()).digest())
    return digest.hexdigest()


def parse_po(text):
    entries = []
    msgid = None
    for line in text.splitlines():
        if line.startswith('msgid '):
            msgid = ast.literal_eval(line[len('msgid '):])
        elif line.startswith('msgstr '):
            msgstr = ast.literal_eval(line[len('msgstr '):])
            if msgid:
                entries.append((msgid, msgstr))
            msgid = None
    return entries


def build_png_bytes(width, height):
    rows = []
    for y in range(height):
        row = bytearray()
        for x in range(width):
            row.extend(((x * 37 + 20) % 256, (y * 53 + 60) % 256,
                        ((x + y) * 29 + 90) % 256))
        rows.append(b'\x00' + bytes(row))
    raw = b''.join(rows)

    def chunk(tag, payload):
        body = tag + payload
        return (struct.pack('>I', len(payload)) + body
                + struct.pack('>I', zlib.crc32(body) & 0xFFFFFFFF))

    return (b'\x89PNG\r\n\x1a\n'
            + chunk(b'IHDR', struct.pack('>IIBBBBB', width, height, 8, 2, 0, 0, 0))
            + chunk(b'IDAT', zlib.compress(raw, 6))
            + chunk(b'IEND', b''))


def write_png_file(path, width, height):
    Path(path).write_bytes(build_png_bytes(width, height))
    return Path(path)


def write_wav_file(path, frames=400, rate=8000):
    with wave.open(str(path), 'wb') as handle:
        handle.setnchannels(1)
        handle.setsampwidth(2)
        handle.setframerate(rate)
        samples = b''.join(
            struct.pack('<h', int(8000 * math.sin(2 * math.pi * 440 * i / rate)))
            for i in range(frames))
        handle.writeframes(samples)
    return Path(path)


def build_stex_bytes(png_bytes, width, height):
    return (b'GDST'
            + struct.pack('<HHHH', width, width, height, height)
            + struct.pack('<II', 0, (1 << 20) | (1 << 22))
            + struct.pack('<II', 1, len(png_bytes))
            + png_bytes)


def build_ctex_bytes(png_bytes, width, height):
    return (b'GST2' + struct.pack('<I', 1)
            + struct.pack('<II', width, height)
            + struct.pack('<I', 0x0D000000)
            + struct.pack('<I', 0xFFFFFFFF)
            + b'\x00' * 12
            + struct.pack('<I', 1)
            + struct.pack('<HH', width, height)
            + struct.pack('<II', 0, 4)
            + struct.pack('<I', len(png_bytes))
            + png_bytes)


def build_raw_ctex_bytes(rgb_bytes, width, height, image_format=4):
    return (b'GST2' + struct.pack('<I', 1)
            + struct.pack('<II', width, height)
            + struct.pack('<I', 0)
            + struct.pack('<I', 0xFFFFFFFF)
            + b'\x00' * 12
            + struct.pack('<I', 0)
            + struct.pack('<HH', width, height)
            + struct.pack('<II', 1, image_format)
            + rgb_bytes)


def write_apk_zip(path, entries):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(path, 'w', compression=zipfile.ZIP_STORED) as archive:
        for name, data in entries:
            info = zipfile.ZipInfo(name, date_time=(2025, 1, 1, 0, 0, 0))
            archive.writestr(info, data)
    return path


def godot_apk_license_entries():
    return [
        (f'assets/licenses/{notice}', b'license')
        for notice in (
            'GODOT-SOURCE.txt', 'GORE-MIT.txt', 'GDRE-MIT.txt',
            'GODOT-MIT.txt', 'GODOT-COPYRIGHT.txt',
        )
    ]


def godot_apk_native_entries():
    return [
        ('lib/arm64-v8a/libgodot_android.so', b'godot'),
        ('lib/arm64-v8a/libc++_shared.so', b'c++'),
    ]


def build_pck_v1(entries, major=3, minor=5, patch=2):
    out = (struct.pack('<4sIIII', b'GDPC', 1, major, minor, patch)
           + b'\x00' * 64 + struct.pack('<I', len(entries)))
    directory_len = sum(4 + len(name.encode('utf-8')) + 16 + 16
                        for name, _ in entries)
    cursor = len(out) + directory_len
    table = []
    for name, data in entries:
        raw = name.encode('utf-8')
        table.append((raw, data, cursor))
        cursor += len(data)
    body = bytearray(out)
    for raw, data, offset in table:
        body += (struct.pack('<I', len(raw)) + raw
                 + struct.pack('<QQ', offset, len(data)) + b'\x00' * 16)
    for _raw, data, _offset in table:
        body += data
    return bytes(body)


def build_pck_v2(entries, major=4, minor=2, patch=0, flags=2):
    header = bytearray(struct.pack('<4sIIII', b'GDPC', 2, major, minor, patch))
    header += struct.pack('<I', flags)
    header += struct.pack('<Q', 0)
    header += b'\x00' * 64 + struct.pack('<I', len(entries))

    def padded(name):
        raw = name.encode('utf-8')
        pad = (4 - len(raw) % 4) % 4
        return raw + b'\x00' * pad

    paths = [padded(name) for name, _ in entries]
    directory_len = sum(4 + len(path) + 8 + 8 + 16 + 4 for path in paths)
    file_base = len(header) + directory_len
    header[24:32] = struct.pack('<Q', file_base)
    body = bytearray(header)
    cursor = 0
    for (name, data), path in zip(entries, paths):
        body += struct.pack('<I', len(path)) + path
        body += struct.pack('<QQ', cursor, len(data))
        body += hashlib.md5(data).digest() + struct.pack('<I', 0)
        cursor += len(data)
    for _name, data in entries:
        body += data
    return bytes(body)


def wrap_embedded_pck(pck_bytes, prefix=b'MZ' + b'\x00' * 128):
    return (prefix + pck_bytes + struct.pack('<Q', len(pck_bytes)) + b'GDPC')


def local_godot_toolchain():
    home = Path(os.environ.get('PC2A_GODOT_HOME')
                or (Path.home() / '.pc2android' / 'godot'))
    editors = home / 'editors'
    binary = None
    for candidate in sorted(editors.rglob('Godot.app/Contents/MacOS/Godot')):
        if candidate.is_file():
            binary = candidate
    if binary is None:
        for candidate in sorted(editors.rglob('Godot')):
            if candidate.is_file() and candidate.name == 'Godot':
                binary = candidate
                break
    templates = home / 'export_templates' / '4.7.2.stable'
    return home, binary, templates




class TestGodotL10nAndGate(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.root = Path(self.temporary.name).resolve()

    def tearDown(self):
        self.temporary.cleanup()

    def make_project(self, name, *, config_version, feature_array, feature_version,
                     feature_marker, csharp=False):
        project = self.root / name
        (project / 'locale').mkdir(parents=True)
        features = (
            f'{feature_array}("{feature_version}", "C#", "{feature_marker}")'
            if csharp else
            f'{feature_array}("{feature_version}", "{feature_marker}")'
        )
        lines = [
            f'config_version={config_version}',
            '',
            '[application]',
            f'config/name="{name}"',
            'run/main_scene="res://main.tscn"',
            f'config/features={features}',
        ]
        if csharp:
            lines.extend(['', '[dotnet]', 'project/assembly_name="Fixture"'])
        lines.append('')
        (project / 'project.godot').write_text('\n'.join(lines), encoding='utf-8')
        scene = SCENE_TEXT if not csharp else SCENE_TEXT.replace('main.gd', 'Main.cs')
        if config_version == 4:
            scene = scene.replace('format=3', 'format=2')
        (project / 'main.tscn').write_text(scene, encoding='utf-8')
        if csharp:
            (project / 'Main.cs').write_text(CSHARP_TEXT, encoding='utf-8')
            (project / 'Fixture.csproj').write_text(
                '<Project Sdk="Godot.NET.Sdk/4.7.2">\n</Project>\n', encoding='utf-8')
        else:
            (project / 'main.gd').write_text(GDSCRIPT_TEXT, encoding='utf-8')
        (project / 'locale' / 'strings.csv').write_text(CSV_TEXT, encoding='utf-8')
        (project / 'locale' / 'extra.po').write_text(PO_TEXT, encoding='utf-8')
        return project

    @staticmethod
    def translation_map(units):
        mapping = {}
        for index, (_, source) in enumerate(units):
            if source in mapping:
                continue
            mapping[source] = FIXED_TARGETS.get(source, f'译文{index}')
        return mapping

    @staticmethod
    def build_font(path, text):
        from fontTools.fontBuilder import FontBuilder
        from fontTools.pens.ttGlyphPen import TTGlyphPen

        builder = FontBuilder(1000, isTTF=True)
        chars = sorted({character for character in text if not character.isspace()})
        names = ['.notdef'] + [f'uni{ord(character):04X}' for character in chars]
        builder.setupGlyphOrder(names)
        builder.setupCharacterMap(
            {ord(character): f'uni{ord(character):04X}' for character in chars})
        builder.setupGlyf({name: TTGlyphPen(None).glyph() for name in names})
        builder.setupHorizontalMetrics({name: (500, 0) for name in names})
        builder.setupHorizontalHeader(ascent=800, descent=-200)
        builder.setupNameTable({'familyName': 'P2A Godot Fixture', 'styleName': 'Regular'})
        builder.setupOS2()
        builder.setupPost()
        builder.save(str(path))
        return path

    def test_godot_extract_apply_and_studio_options(self):
        fixtures = {
            'v4': self.make_project(
                'godot4', config_version=5, feature_array='PackedStringArray',
                feature_version='4.7', feature_marker='GL Compatibility'),
            'v3': self.make_project(
                'godot3', config_version=4, feature_array='PoolStringArray',
                feature_version='3.5', feature_marker='GLES2'),
            'cs': self.make_project(
                'godot4cs', config_version=5, feature_array='PackedStringArray',
                feature_version='4.7', feature_marker='GL Compatibility', csharp=True),
        }
        units_by_name = {}
        mappings = {}
        all_targets = []
        for name, directory in fixtures.items():
            units = godot_localization.extract_units(directory)
            self.assertEqual(units, godot_localization.extract_units(directory), name)
            units_by_name[name] = units
            mappings[name] = self.translation_map(units)
            all_targets.extend(mappings[name].values())
        fixture_font = self.root / 'fixture-font.ttf'
        self.build_font(fixture_font, ''.join(all_targets))
        for directory in fixtures.values():
            (directory / 'fonts').mkdir()
            shutil.copy2(fixture_font, directory / 'fonts' / 'zh_fixture.ttf')

        before_by_name = {}
        for name, directory in fixtures.items():
            units = units_by_name[name]
            before_by_name[name] = tree_digest(directory)
            self.assertTrue(units, name)
            keys = [key for key, _ in units]
            self.assertEqual(len(keys), len(set(keys)), name)
            for key, source in units:
                self.assertRegex(key, r'^godot:[^#]+#\d+$', name)
                self.assertTrue(source, name)
            sources = {source for _, source in units}
            for expected in EXPECTED_SOURCES[name]:
                self.assertIn(expected, sources, name)
            for excluded in ('res://icon.png', 'user://save.dat', '12345', '   ', '',
                             'コメント内の文字列は対象外', 'コメント'):
                self.assertNotIn(excluded, sources, name)
            fingerprint = godot_localization.project_fingerprint(directory)
            self.assertRegex(fingerprint, r'^godot:[0-9a-f]{64}$')
            self.assertEqual(fingerprint, godot_localization.project_fingerprint(directory))
            self.assertEqual(before_by_name[name], tree_digest(directory), name)

        adapter = localization_adapters.adapter_for('godot')
        self.assertIsNotNone(adapter)
        self.assertEqual('godot', adapter.name)
        self.assertIs(True, adapter.can_extract)
        self.assertIs(True, studio_options.translation_capable({'engine': 'godot'}))
        options = studio_options.build_options({'engine': 'godot'})
        by_id = {option['id']: option for option in options}
        self.assertIn('localization', by_id)
        self.assertIn('target_lang', by_id)
        self.assertNotIn('cheat', by_id)
        self.assertEqual(
            ['auto', 'none', 'hymt3'],
            [choice['value'] for choice in by_id['localization']['choices']])
        self.assertEqual({'localization': 'hymt3'}, by_id['target_lang']['requires'])

        plan = pc2android.plan_localization(
            fixtures['v4'],
            argparse.Namespace(engine='godot', localization_source='hymt3'))
        self.assertEqual('hymt3', plan['route'])
        self.assertEqual('godot', plan['adapter'].name)
        self.assertEqual(
            [key for key, _ in units_by_name['v4']],
            [entry.key for entry in plan['table'].entries])

        for name, directory in fixtures.items():
            units = units_by_name[name]
            mapping = mappings[name]
            unique_count = len(dict.fromkeys(source for _, source in units))
            staged = self.root / f'staged-{name}'
            shutil.copytree(directory, staged)
            table = adapter.extract(staged)
            for entry in table.entries:
                entry.target = mapping[entry.source]
            report = adapter.apply(staged, table)
            self.assertEqual(len(units), report['matched'], name)
            self.assertEqual(unique_count, report['rows'], name)
            self.assertEqual(0, report['drift'], name)
            self.assertEqual(0, report['unknown_keys'], name)
            self.assertTrue(report['registered'], name)
            self.assertTrue(report['changed'], name)
            po_path = staged / 'pc2a_l10n.po'
            self.assertTrue(po_path.is_file(), name)
            po_text = po_path.read_text(encoding='utf-8')
            self.assertIn('"Language: zh_CN\\n"', po_text, name)
            self.assertIn('"Content-Type: text/plain; charset=UTF-8\\n"', po_text, name)
            expected_rows = []
            seen = set()
            for _, source in units:
                if source in seen:
                    continue
                seen.add(source)
                expected_rows.append((source, mapping[source]))
            self.assertEqual(expected_rows, parse_po(po_text), name)

            project_text = (staged / 'project.godot').read_text(encoding='utf-8')
            self.assertIn('[internationalization]', project_text, name)
            self.assertIn('locale/test="zh_CN"', project_text, name)
            self.assertIn('Pc2aL10nBoot="*res://pc2a_l10n_boot.gd"', project_text, name)
            self.assertEqual(1, project_text.count('Pc2aL10nBoot='), name)
            if name == 'v3':
                self.assertIn(
                    'locale/translations=PoolStringArray("res://pc2a_l10n.po")',
                    project_text, name)
                self.assertNotIn('PackedStringArray("res://pc2a_l10n.po")', project_text, name)
            else:
                self.assertIn(
                    'locale/translations=PackedStringArray("res://pc2a_l10n.po")',
                    project_text, name)
                self.assertNotIn('PoolStringArray', project_text, name)
            boot = (staged / 'pc2a_l10n_boot.gd').read_text(encoding='utf-8')
            self.assertIn('TranslationServer.set_locale("zh_CN")', boot, name)
            self.assertIn('res://pc2a_l10n.po', boot, name)
            self.assertEqual(units, godot_localization.extract_units(staged), name)

            tracked = (staged / 'pc2a_l10n.po', staged / 'pc2a_l10n_boot.gd',
                       staged / 'project.godot')
            first_bytes = {path.name: path.read_bytes() for path in tracked}
            second = adapter.apply(staged, table)
            self.assertEqual(report['matched'], second['matched'], name)
            self.assertEqual(unique_count, second['rows'], name)
            self.assertFalse(second['changed'], name)
            for path in tracked:
                self.assertEqual(first_bytes[path.name], path.read_bytes(), name)

            font_report = adapter.post_apply(staged, table)
            self.assertIsNotNone(font_report, name)
            self.assertTrue(font_report['registered'], name)
            self.assertTrue(font_report['covered'], name)
            self.assertTrue((staged / 'pc2a_zh_font.ttf').is_file(), name)
            project_after_font = (staged / 'project.godot').read_text(encoding='utf-8')
            self.assertIn('[gui]', project_after_font, name)
            if name == 'v3':
                self.assertIn(
                    'theme/custom_font="res://pc2a_zh_font.tres"',
                    project_after_font, name)
                tres = staged / 'pc2a_zh_font.tres'
                self.assertTrue(tres.is_file(), name)
                self.assertIn('DynamicFont', tres.read_text(encoding='utf-8'), name)
                self.assertNotIn(
                    'theme/custom_font="res://pc2a_zh_font.ttf"',
                    project_after_font, name)
            else:
                self.assertIn(
                    'theme/custom_font="res://pc2a_zh_font.ttf"',
                    project_after_font, name)
            font_second = adapter.post_apply(staged, table)
            self.assertFalse(font_second['changed'], name)
            self.assertEqual(
                project_after_font, (staged / 'project.godot').read_text(encoding='utf-8'),
                name)
            self.assertEqual(units, godot_localization.extract_units(staged), name)
            self.assertEqual(before_by_name[name], tree_digest(directory), name)

        mismatch = self.root / 'staged-mismatch'
        shutil.copytree(fixtures['v4'], mismatch)
        base_table = adapter.extract(mismatch)
        first = base_table.entries[0]
        first.target = '有效译文'
        drifted = localization_table.TableEntry(
            base_table.entries[1].key, base_table.entries[1].source + 'X', '漂移译文')
        unknown = localization_table.TableEntry('godot:missing.gd#0', '不存在', '未知译文')
        mismatch_report = adapter.apply(mismatch, localization_table.LocalizationTable(
            engine='godot', entries=[first, drifted, unknown]))
        self.assertEqual(1, mismatch_report['matched'])
        self.assertEqual(1, mismatch_report['drift'])
        self.assertEqual(1, mismatch_report['unknown_keys'])
        self.assertEqual(1, mismatch_report['rows'])
        self.assertEqual(
            [(first.source, '有效译文')],
            parse_po((mismatch / 'pc2a_l10n.po').read_text(encoding='utf-8')))

        missing_font = self.root / 'staged-missing-font'
        shutil.copytree(fixtures['v4'], missing_font)
        shutil.rmtree(missing_font / 'fonts')

        def offline_download(url, destination):
            raise OSError('offline test font download')

        with self.assertRaises(godot_localization.GodotLocalizationError) as caught:
            godot_localization.ensure_zh_font(
                missing_font, '你好世界', config_version=5,
                search_system=False, downloader=offline_download)
        self.assertIn('font', str(caught.exception).lower())
        self.assertFalse(
            any(path.name.startswith('pc2a_zh_font') for path in missing_font.iterdir()))

        cs_compat = self.root / 'staged-cs-compat'
        shutil.copytree(fixtures['cs'], cs_compat)
        godot.apply_android_compatibility(cs_compat, '4.7.2')
        compat_text = (cs_compat / 'project.godot').read_text(encoding='utf-8')
        self.assertIn(
            'config/features=PackedStringArray("4.7", "C#", "GL Compatibility")',
            compat_text)
        self.assertIn('Pc2aTouchOverlay="*res://pc2a_touch_overlay.gd"', compat_text)

        cs_feature_only = self.root / 'staged-v4-feature-only'
        shutil.copytree(fixtures['v4'], cs_feature_only)
        feature_config = cs_feature_only / 'project.godot'
        feature_config.write_text(
            feature_config.read_text(encoding='utf-8').replace(
                'PackedStringArray("4.7", "GL Compatibility")',
                'PackedStringArray("4.7", "C#", "GL Compatibility")'),
            encoding='utf-8')
        godot.apply_android_compatibility(cs_feature_only, '4.7.2')
        self.assertIn(
            'PackedStringArray("4.7", "C#", "GL Compatibility")',
            feature_config.read_text(encoding='utf-8'))

        v3_cs = self.root / 'staged-v3-csharp'
        shutil.copytree(fixtures['v3'], v3_cs)
        (v3_cs / 'Main.cs').write_text(CSHARP_TEXT, encoding='utf-8')
        (v3_cs / 'Fixture.csproj').write_text('<Project/>\n', encoding='utf-8')
        godot.apply_android_compatibility(v3_cs, '3.5.2')
        self.assertIn(
            'config/features=PoolStringArray("3.5", "C#", "GLES2")',
            (v3_cs / 'project.godot').read_text(encoding='utf-8'))

        self.assertEqual('GLES2', godot.renderer_scope('3.5.2'))
        self.assertEqual('GL Compatibility', godot.renderer_scope('4.7.2'))
        report_scope, stdout_scope = godot.pipeline_scope_texts('3.5.2', 'Godot 3 GDScript')
        self.assertIn('GLES2', report_scope)
        self.assertIn('GLES2', stdout_scope)
        self.assertNotIn('GL Compatibility', report_scope)
        self.assertNotIn('GL Compatibility', stdout_scope)
        v4_report_scope, v4_stdout_scope = godot.pipeline_scope_texts(
            '4.7.2', 'Godot 4 GDScript')
        self.assertIn('GL Compatibility', v4_report_scope)
        self.assertIn('GL Compatibility', v4_stdout_scope)
        self.assertNotIn('GLES2', v4_report_scope)

        module_path = SCRIPTS / 'godot_localization.py'
        module_text = module_path.read_text(encoding='utf-8')
        tree = ast.parse(module_text)
        imported = set()
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                imported.update(alias.name for alias in node.names)
            elif isinstance(node, ast.ImportFrom):
                if node.module:
                    imported.add(node.module)
                imported.update(alias.name for alias in node.names)
        self.assertIn('font_fallback', imported)
        self.assertFalse(
            any(name == 'pc2android' or name.startswith('pc2android.') for name in imported))
        self.assertNotIn('import pc2android', module_text)
        self.assertNotIn('from pc2android', module_text)

    def test_godot_backend_localize_project_routes(self):
        source = self.make_project(
            'backend-v4', config_version=5, feature_array='PackedStringArray',
            feature_version='4.7', feature_marker='GL Compatibility')
        units = godot_localization.extract_units(source)
        mapping = self.translation_map(units)
        unique_rows = len(dict.fromkeys(text for _, text in units))
        font_path = self.root / 'backend-font.ttf'
        self.build_font(font_path, ''.join(mapping.values()))
        (source / 'fonts').mkdir()
        shutil.copy2(font_path, source / 'fonts' / 'zh_fixture.ttf')
        before = tree_digest(source)

        calls = []

        def translator(project, rows, args, **kwargs):
            calls.append((Path(project), list(rows), dict(kwargs)))
            return {
                'translations': mapping, 'cache': None, 'workers': 1,
                'target_language': 'zh-Hans', 'model': None,
                'report': {'entries': len(rows)},
            }

        backend = godot.GodotBackend(
            godot.GodotDependencies(translate_rows=translator),
            toolchain_home=self.root / 'toolchain')

        staged_hymt3 = self.root / 'staged-hymt3'
        shutil.copytree(source, staged_hymt3)
        args = types.SimpleNamespace(
            engine='godot', localization_source='hymt3', target_language='zh-Hans')
        summary = backend.localize_project(staged_hymt3, args, source)
        self.assertEqual('hymt3', summary['route'])
        self.assertEqual(1, len(calls))
        self.assertEqual(staged_hymt3.resolve(), calls[0][0].resolve())
        self.assertEqual('godot', calls[0][2].get('adapter_name'))
        self.assertEqual(
            list(dict.fromkeys(text for _, text in units)), calls[0][1])
        self.assertEqual(unique_rows, summary['apply']['rows'])
        self.assertTrue((staged_hymt3 / 'pc2a_l10n.po').is_file())
        self.assertTrue((staged_hymt3 / 'pc2a_zh_font.ttf').is_file())
        self.assertIn(
            'theme/custom_font="res://pc2a_zh_font.ttf"',
            (staged_hymt3 / 'project.godot').read_text(encoding='utf-8'))

        staged_tsv = self.root / 'staged-tsv'
        shutil.copytree(source, staged_tsv)
        entries = [
            localization_table.TableEntry(key, text, mapping[text])
            for key, text in units
        ]
        tsv_path = self.root / 'godot-table.tsv'
        localization_table.write_table(
            tsv_path,
            localization_table.LocalizationTable(engine='godot', entries=entries))
        summary_tsv = backend.localize_project(
            staged_tsv,
            types.SimpleNamespace(engine='godot', localization_source=str(tsv_path)),
            source)
        self.assertEqual('workbook', summary_tsv['route'])
        self.assertEqual(unique_rows, summary_tsv['apply']['rows'])
        po_entries = parse_po((staged_tsv / 'pc2a_l10n.po').read_text(encoding='utf-8'))
        self.assertEqual(unique_rows, len(po_entries))
        self.assertTrue(all(target == mapping[source_text] for source_text, target in po_entries))

        staged_auto = self.root / 'staged-auto'
        shutil.copytree(source, staged_auto)
        auto_project = (staged_auto / 'project.godot').read_bytes()
        summary_auto = backend.localize_project(
            staged_auto,
            types.SimpleNamespace(engine='godot', localization_source='auto'),
            source)
        self.assertIsNone(summary_auto)
        self.assertEqual(auto_project, (staged_auto / 'project.godot').read_bytes())
        self.assertFalse((staged_auto / 'pc2a_l10n.po').exists())
        self.assertEqual(before, tree_digest(source))

    def test_godot_l10n_rejects_missing_project_config(self):
        empty = self.root / 'empty'
        empty.mkdir()
        partial = self.root / 'partial'
        partial.mkdir()
        (partial / 'main.gd').write_text('extends Node\n', encoding='utf-8')
        absent = self.root / 'absent'
        adapter = localization_adapters.adapter_for('godot')
        self.assertIsNotNone(adapter)
        table = localization_table.LocalizationTable(engine='godot', entries=[])
        for directory in (empty, partial, absent):
            before = tree_digest(directory) if directory.is_dir() else None
            with self.assertRaises(godot_localization.GodotLocalizationError) as caught:
                godot_localization.extract_units(directory)
            self.assertIn('project.godot', str(caught.exception))
            with self.assertRaises(godot_localization.GodotLocalizationError):
                godot_localization.project_fingerprint(directory)
            with self.assertRaises(godot_localization.GodotLocalizationError):
                godot_localization.apply_table(directory, table)
            with self.assertRaises(godot_localization.GodotLocalizationError):
                adapter.extract(directory)
            with self.assertRaises(godot_localization.GodotLocalizationError):
                adapter.apply(directory, table)
            with self.assertRaises(godot_localization.GodotLocalizationError):
                godot_localization.ensure_zh_font(directory, '你好')
            if before is not None:
                self.assertEqual(before, tree_digest(directory))
        self.assertEqual(['main.gd'], sorted(path.name for path in partial.iterdir()))
        self.assertEqual([], sorted(path.name for path in empty.iterdir()))

    def make_resource_project(self, name, *, config_version, feature_array,
                              feature_version, feature_marker, csharp=False,
                              audio_name='theme.ogg'):
        project = self.root / name
        (project / 'art').mkdir(parents=True)
        (project / 'audio').mkdir()
        (project / 'fonts').mkdir()
        features = (
            f'{feature_array}("{feature_version}", "C#", "{feature_marker}")'
            if csharp else
            f'{feature_array}("{feature_version}", "{feature_marker}")'
        )
        lines = [
            f'config_version={config_version}',
            '',
            '[application]',
            f'config/name="{name}"',
            'run/main_scene="res://main.tscn"',
            f'config/features={features}',
            'config/icon="res://art/title.png"',
            'boot_splash/image="res://art/title.png"',
        ]
        if csharp:
            lines.extend(['', '[dotnet]', 'project/assembly_name="Fixture"'])
        lines.append('')
        (project / 'project.godot').write_text('\n'.join(lines), encoding='utf-8')
        scene_format = 2 if config_version == 4 else 3
        (project / 'main.tscn').write_text(
            f'[gd_scene load_steps=2 format={scene_format}]\n\n'
            '[ext_resource type="Texture2D" path="res://art/title.png" id="1"]\n\n'
            '[node name="Main" type="Control"]\n'
            'texture = ExtResource("1")\n'
            'text = "开始冒险"\n',
            encoding='utf-8')
        if csharp:
            (project / 'Main.cs').write_text(CSHARP_TEXT, encoding='utf-8')
            (project / 'Fixture.csproj').write_text(
                '<Project Sdk="Godot.NET.Sdk/4.7.2">\n</Project>\n',
                encoding='utf-8')
        else:
            (project / 'main.gd').write_text(GDSCRIPT_TEXT, encoding='utf-8')
        write_png_file(project / 'art' / 'title.png', 24, 16)
        if audio_name.endswith('.wav'):
            write_wav_file(project / 'audio' / audio_name)
        else:
            (project / 'audio' / audio_name).write_bytes(b'OggS' + b'\x00' * 32)
        return project

    def write_side_table(self, directory, units, mapping):
        directory = Path(directory)
        directory.mkdir(parents=True, exist_ok=True)
        entries = [
            localization_table.TableEntry(key, source, mapping[source])
            for key, source in units
        ]
        localization_table.write_table(
            directory / 'godot-l10n.tsv',
            localization_table.LocalizationTable(engine='godot', entries=entries))
        return directory

    def run_unified_closure(self, name, source, mode, backend):
        root = self.root
        out_dir = root / f'evidence-{name}-{mode}'
        artifact_v1 = root / f'{name}-{mode}-v1.apk'
        artifact_v1.write_bytes(f'artifact-{name}-{mode}-v1'.encode('utf-8'))
        sha1 = hashlib.sha256(artifact_v1.read_bytes()).hexdigest()
        assets = render_evidence.expected_assets('godot', source)
        self.assertEqual(assets['status'], 'available')
        title_spec = assets['assets']['title-background']
        if mode == 'synthetic':
            kwargs = dict(allow_synthetic_frames=True,
                          notes=f'{name}-{mode}-synthetic')
        else:
            capture = root / f'capture-{name}-{mode}'
            capture.mkdir(parents=True, exist_ok=True)
            title_frame = capture / 'title-capture.png'
            title_frame.write_bytes(title_spec['bytes'])
            play_frame = write_png_file(capture / 'play-capture.png', 19, 12)
            kwargs = dict(
                frames=[('title', title_frame), ('play-scene', play_frame)],
                audio='non-silent', engine_gaps=0,
                observations={
                    'translation': [{
                        'step': 'translate-title', 'state': 'passed',
                        'counts': {'matched': 1, 'missed': 0,
                                   'missing_glyphs': 0},
                    }],
                },
                notes=f'{name}-{mode}-captured')
        written = backend.write_unified_evidence(
            source=source, artifact=artifact_v1, out_dir=out_dir,
            installed_sha=sha1, **kwargs)
        self.assertEqual(written['verdict'], 'pass', written['blockers'])
        self.assertEqual(written['blockers'], [])
        self.assertEqual(written['artifact_sha'], sha1)
        self.assertEqual(written['installed_sha'], sha1)
        frames_tsv = out_dir / 'delivery-frames-godot.tsv'
        resources_tsv = out_dir / 'delivery-resources-godot.tsv'
        runtime_tsv = out_dir / 'runtime-evidence.tsv'
        for path in (frames_tsv, resources_tsv, runtime_tsv):
            self.assertTrue(path.is_file(), path)
        runtime_text = runtime_tsv.read_text(encoding='utf-8')
        self.assertIn('godot\t', runtime_text)
        if mode == 'synthetic':
            self.assertIn('synthetic_fixture', runtime_text)
        resources_text = resources_tsv.read_text(encoding='utf-8')
        self.assertIn('# inventory_source=derived', resources_text)
        self.assertEqual(
            render_evidence.verify_frames_manifest(
                frames_tsv, 'godot', artifact_sha=sha1), [])
        self.assertEqual(
            render_evidence.verify_resource_manifest(
                resources_tsv, 'godot', artifact_sha=sha1,
                game_dir=source), [])
        self.assertEqual(
            pc2android.evaluate_render_evidence_bound(
                runtime_tsv, 'godot', out_dir), [])
        self.assertEqual(
            pc2android.evaluate_resource_evidence_bound(
                runtime_tsv, 'godot', out_dir, game_dir=source), [])
        self.assertEqual(
            backend.verify_unified_evidence(
                out_dir, artifact_sha=sha1, source=source), [])

        artifact_v2 = root / f'{name}-{mode}-v2.apk'
        artifact_v2.write_bytes(f'artifact-{name}-{mode}-v2'.encode('utf-8'))
        sha2 = hashlib.sha256(artifact_v2.read_bytes()).hexdigest()
        self.assertNotEqual(sha1, sha2)
        rebound = backend.write_unified_evidence(
            source=source, artifact=artifact_v2, out_dir=out_dir,
            installed_sha=sha2, **kwargs)
        self.assertEqual(rebound['verdict'], 'pass', rebound['blockers'])
        self.assertEqual(rebound['artifact_sha'], sha2)
        self.assertEqual(
            backend.verify_unified_evidence(
                out_dir, artifact_sha=sha2, source=source), [])
        self.assertEqual(
            pc2android.evaluate_render_evidence_bound(
                runtime_tsv, 'godot', out_dir), [])
        self.assertEqual(
            pc2android.evaluate_resource_evidence_bound(
                runtime_tsv, 'godot', out_dir, game_dir=source), [])
        self.assertIn(f'# artifact_sha={sha2}',
                      frames_tsv.read_text(encoding='utf-8'))
        self.assertIn(f'# artifact_sha={sha2}',
                      resources_tsv.read_text(encoding='utf-8'))
        rows_after = [
            line.split('\t') for line in runtime_tsv.read_text(
                encoding='utf-8').splitlines()
            if line.strip() and not line.startswith('engine\t')
        ]
        self.assertEqual(len(rows_after), 1)
        self.assertEqual(rows_after[0][2], sha2)
        self.assertEqual(rows_after[0][3], sha2)
        self.assertTrue(any(
            'frame-evidence-sha-mismatch' in error
            for error in render_evidence.verify_frames_manifest(
                frames_tsv, 'godot', artifact_sha=sha1)))
        self.assertTrue(any(
            'resource-sha-mismatch' in error
            for error in render_evidence.verify_resource_manifest(
                resources_tsv, 'godot', artifact_sha=sha1,
                game_dir=source)))
        self.assertTrue(any(
            error.startswith('runtime-artifact-sha-mismatch:godot')
            for error in backend.verify_unified_evidence(
                out_dir, artifact_sha=sha1, source=source)))
        old_manifest = root / f'old-runtime-{name}-{mode}.tsv'
        old_manifest.write_text(
            'engine\tsource_sha\tartifact_sha\tinstalled_sha\taudio\t'
            'engine_gaps\tverdict\tnotes\n'
            f'godot\t{"a" * 64}\t{sha1}\t{sha1}\tnon-silent\t0\tpass\told\n',
            encoding='utf-8')
        self.assertTrue(pc2android.evaluate_render_evidence_bound(
            old_manifest, 'godot', out_dir))
        self.assertTrue(pc2android.evaluate_resource_evidence_bound(
            old_manifest, 'godot', out_dir, game_dir=source))
        snapshots = {
            path.name: path.read_bytes()
            for path in (frames_tsv, resources_tsv, runtime_tsv)
        }
        third = backend.write_unified_evidence(
            source=source, artifact=artifact_v2, out_dir=out_dir,
            installed_sha=sha2, **kwargs)
        self.assertEqual(third['verdict'], 'pass')
        for path in (frames_tsv, resources_tsv, runtime_tsv):
            self.assertEqual(path.read_bytes(), snapshots[path.name],
                             f'idempotent rewrite drifted: {path}')
        return written

    def make_source_dir_pipeline_backend(self, tag, *, version='4.7',
                                         apk_entries=None):
        base = self.root / f'pipe-{tag}'
        home = base / 'toolchain'
        editor = home / 'godot' / 'editors' / version / 'Godot'
        editor.parent.mkdir(parents=True, exist_ok=True)
        editor.write_text('stub', encoding='utf-8')
        editor.chmod(0o755)
        templates = godot.managed_template_dir(home, version)
        templates.mkdir(parents=True, exist_ok=True)
        (templates / 'version.txt').write_text(
            f'{version}.stable', encoding='utf-8')
        for name in ('android_release.apk', 'android_debug.apk',
                     'android_source.zip'):
            (templates / name).write_bytes(b'stub')
        keystore = home / 'godot' / 'debug.keystore'
        keystore.parent.mkdir(parents=True, exist_ok=True)
        keystore.write_bytes(b'stub-keystore')

        sdk = base / 'sdk'
        build_tools = sdk / f'build-tools/{godot.BUILD_TOOLS}'
        build_tools.mkdir(parents=True, exist_ok=True)
        for name in ('apksigner', 'zipalign', 'aapt2'):
            tool = build_tools / name
            tool.write_text('stub', encoding='utf-8')
            tool.chmod(0o755)
        platform_dir = sdk / f'platforms/android-{godot.ANDROID_PLATFORM}'
        platform_dir.mkdir(parents=True, exist_ok=True)
        (platform_dir / 'android.jar').write_bytes(b'stub')
        adb = sdk / 'platform-tools' / 'adb'
        adb.parent.mkdir(parents=True, exist_ok=True)
        adb.write_text('stub', encoding='utf-8')
        adb.chmod(0o755)

        java_home = base / 'jdk'
        (java_home / 'bin').mkdir(parents=True, exist_ok=True)
        for name in ('java', 'keytool'):
            tool = java_home / 'bin' / name
            tool.write_text('stub', encoding='utf-8')
            tool.chmod(0o755)

        entries = apk_entries if apk_entries is not None else (
            godot_apk_native_entries()
            + [('assets/.godot/exported/1/main.scn', b'scene')]
            + godot_apk_license_entries()
        )

        def run_external(command, env=None, cwd=None, capture=False):
            parts = [str(part) for part in command]
            binary = Path(parts[0]).name
            if binary == 'Godot' and '--version' in parts:
                return f'{version}.stable.official.test\n'
            if binary == 'keytool' and '-list' in parts:
                return 'androiddebugkey, Nov 28, 2026, PrivateKeyEntry\n'
            if binary == 'Godot' and '--script' in parts:
                return 'editor settings saved\n'
            if binary == 'Godot' and ('--import' in parts or '--quit' in parts):
                return 'import complete\n'
            if binary == 'Godot' and ('--export-release' in parts
                                      or '--export' in parts):
                write_apk_zip(parts[-1], entries)
                return 'export complete\n'
            if binary == 'zipalign' and '-f' in parts:
                shutil.copy2(parts[-2], parts[-1])
                return 'align complete\n'
            if binary == 'apksigner' and 'sign' in parts:
                output = Path(parts[parts.index('--out') + 1])
                shutil.copy2(parts[-1], output)
                return 'signed\n'
            raise AssertionError(f'unexpected external command: {parts}')

        def verify_apk(_args, apk):
            with zipfile.ZipFile(apk) as archive:
                self.assertIsNone(archive.testzip())

        def unexpected(*_args, **_kwargs):
            raise AssertionError('offline test attempted network/toolchain call')

        dependencies = godot.GodotDependencies(
            run_command=run_external,
            download_file=unexpected,
            extract_archive=unexpected,
            fetch_text=unexpected,
            sha256=lambda path: hashlib.sha256(Path(path).read_bytes()).hexdigest(),
            verify_apk=verify_apk,
            record_remediation=lambda _msg: None,
            ensure_toolchain=unexpected,
        )
        return godot.GodotBackend(dependencies, toolchain_home=home), sdk, java_home

    def test_godot_l10n_resource_derivation_and_unified_gate(self):
        home, godot_binary, templates = local_godot_toolchain()
        has_local_godot = (
            home.is_dir()
            and godot_binary is not None
            and godot_binary.is_file()
            and templates.is_dir()
        )
        if not has_local_godot and os.environ.get('PC2A_GODOT_REAL_EXPORT_REQUIRED'):
            self.fail(f'local Godot toolchain missing under {home}')
        backend = godot.GodotBackend(toolchain_home=self.root / 'tools')
        if has_local_godot:
            version_run = subprocess.run(
                [str(godot_binary), '--version'],
                capture_output=True, text=True, timeout=120)
            self.assertEqual(version_run.returncode, 0, version_run.stderr)
            self.assertIn('4.7.2', version_run.stdout)

            real_project = self.make_resource_project(
                'real-godot4', config_version=5,
                feature_array='PackedStringArray', feature_version='4.7',
                feature_marker='GL Compatibility', audio_name='theme.wav')
            self.build_font(real_project / 'fonts' / 'ui.ttf', '你好ABCabc')
            (real_project / 'export_presets.cfg').write_text(
                '[preset.0]\n\n'
                'name="Linux"\n'
                'platform="Linux"\n'
                'runnable=true\n'
                'advanced_options=false\n'
                'dedicated_server=false\n'
                'custom_features=""\n'
                'export_filter="all_resources"\n'
                'include_filter="*.png,*.ttf,*.wav"\n'
                'exclude_filter=""\n'
                'export_path=""\n'
                'encryption_include_filters=""\n'
                'encryption_exclude_filters=""\n'
                'encrypt_pck=false\n'
                'encrypt_directory=false\n'
                'script_export_mode=2\n\n'
                '[preset.0.options]\n\n'
                'custom_template/debug=""\n'
                'custom_template/release=""\n'
                'binary_format/embed_pck=false\n'
                'texture_format/s3tc_bptc=true\n'
                'texture_format/etc2_astc=false\n'
                'binary_format/architecture="x86_64"\n',
                encoding='utf-8')
            env = dict(os.environ, GODOT_SILENCE_ROOT_WARNING='1')
            import_run = subprocess.run(
                [str(godot_binary), '--headless', '--path', str(real_project), '--import'],
                capture_output=True, text=True, timeout=300, env=env)
            self.assertEqual(import_run.returncode, 0,
                             import_run.stdout + import_run.stderr)
            real_pck = self.root / 'real-godot4.pck'
            export_run = subprocess.run(
                [str(godot_binary), '--headless', '--path', str(real_project),
                 '--export-pack', 'Linux', str(real_pck)],
                capture_output=True, text=True, timeout=300, env=env)
            self.assertEqual(export_run.returncode, 0,
                             export_run.stdout + export_run.stderr)
            self.assertTrue(real_pck.is_file() and real_pck.stat().st_size > 0)
            real_digest = hashlib.sha256(real_pck.read_bytes()).hexdigest()
            real_resources = render_evidence.derive_expected_resources('godot', real_pck)
            self.assertEqual(real_resources['status'], 'available')
            self.assertEqual(real_resources['inventory_source'], 'derived')
            real_counts = real_resources['inventory']
            self.assertGreater(real_counts['image']['count'], 0)
            self.assertGreater(real_counts['audio']['count'], 0)
            self.assertGreater(real_counts['font']['count'], 0)
            real_names = [entry['name'] for entry in real_resources['resources']]
            self.assertTrue(any(name.endswith('.ctex') for name in real_names))
            self.assertTrue(any(
                name.endswith(('.sample', '.ogg', '.wav')) for name in real_names))
            self.assertTrue(any(
                name.endswith(('.fontdata', '.ttf', '.otf')) for name in real_names))
            real_assets = render_evidence.expected_assets('godot', real_pck)
            self.assertEqual(real_assets['status'], 'available')
            real_title = real_assets['assets']['title-background']
            self.assertEqual(real_title['step'], 'title')
            self.assertEqual(real_title['name'], 'art/title.png')
            self.assertEqual(real_title['kind'], 'png')
            decoded_title = render_evidence.decode_image(real_title['bytes'])
            self.assertEqual(decoded_title['size'], (24, 16))
            self.assertEqual(
                hashlib.sha256(real_pck.read_bytes()).hexdigest(), real_digest)
            real_artifact = self.root / 'RealProbe-Godot.apk'
            real_artifact.write_bytes(b'godot-4.7.2-real-export-artifact')
            real_sha = hashlib.sha256(real_artifact.read_bytes()).hexdigest()
            real_out = self.root / 'evidence-real-godot4'
            real_written = backend.write_unified_evidence(
                source=real_pck, artifact=real_artifact, out_dir=real_out,
                installed_sha=real_sha, allow_synthetic_frames=True,
                notes='real-godot-4.7.2-export')
            self.assertEqual(real_written['verdict'], 'pass',
                             real_written['blockers'])
            self.assertEqual(
                backend.verify_unified_evidence(
                    real_out, artifact_sha=real_sha, source=real_pck), [])
            self.assertEqual(
                pc2android.evaluate_render_evidence_bound(
                    real_out / 'runtime-evidence.tsv', 'godot', real_out), [])
            self.assertEqual(
                pc2android.evaluate_resource_evidence_bound(
                    real_out / 'runtime-evidence.tsv', 'godot', real_out,
                    game_dir=real_pck), [])
            self.assertIn('real-godot-4.7.2-export',
                          (real_out / 'runtime-evidence.tsv').read_text(encoding='utf-8'))
            self.assertEqual(
                hashlib.sha256(real_pck.read_bytes()).hexdigest(), real_digest)

        project_v3 = self.make_resource_project(
            'godot3-src', config_version=4, feature_array='PoolStringArray',
            feature_version='3.5', feature_marker='GLES2')
        project_cs = self.make_resource_project(
            'godot4cs-src', config_version=5, feature_array='PackedStringArray',
            feature_version='4.7', feature_marker='GL Compatibility',
            csharp=True, audio_name='theme.wav')
        projects = {'godot3': project_v3, 'godot4cs': project_cs}
        units_by_name = {}
        mappings = {}
        for name, project in projects.items():
            units = godot_localization.extract_units(project)
            self.assertTrue(units, name)
            mapping = self.translation_map(units)
            units_by_name[name] = units
            mappings[name] = mapping
            self.build_font(project / 'fonts' / 'ui.ttf', ''.join(mapping.values()))

        png_v3 = (project_v3 / 'art' / 'title.png').read_bytes()
        proj_text_v3 = (project_v3 / 'project.godot').read_text(
            encoding='utf-8').replace('res://art/title.png',
                                      'res://art/title.stex')
        scene_text_v3 = (project_v3 / 'main.tscn').read_text(
            encoding='utf-8').replace('res://art/title.png',
                                      'res://art/title.stex')
        pck_v3_bytes = build_pck_v1([
            ('project.godot', proj_text_v3.encode('utf-8')),
            ('main.tscn', scene_text_v3.encode('utf-8')),
            ('main.gd', (project_v3 / 'main.gd').read_bytes()),
            ('art/title.stex', build_stex_bytes(png_v3, 24, 16)),
            ('audio/theme.ogg', (project_v3 / 'audio' / 'theme.ogg').read_bytes()),
            ('fonts/ui.ttf', (project_v3 / 'fonts' / 'ui.ttf').read_bytes()),
        ])
        pck_v3 = self.root / 'godot3.pck'
        pck_v3.write_bytes(pck_v3_bytes)
        png_cs = (project_cs / 'art' / 'title.png').read_bytes()
        proj_text_cs = (project_cs / 'project.godot').read_text(
            encoding='utf-8').replace('res://art/title.png',
                                      'res://art/title.ctex')
        scene_text_cs = (project_cs / 'main.tscn').read_text(
            encoding='utf-8').replace('res://art/title.png',
                                      'res://art/title.ctex')
        pck_cs_entries = [
            ('project.godot', proj_text_cs.encode('utf-8')),
            ('main.tscn', scene_text_cs.encode('utf-8')),
            ('Main.cs', (project_cs / 'Main.cs').read_bytes()),
            ('Fixture.csproj', (project_cs / 'Fixture.csproj').read_bytes()),
            ('art/title.ctex', build_ctex_bytes(png_cs, 24, 16)),
            ('audio/theme.sample',
             (project_cs / 'audio' / 'theme.wav').read_bytes()),
            ('fonts/ui.fontdata',
             (project_cs / 'fonts' / 'ui.ttf').read_bytes()),
        ]
        pck_cs = self.root / 'godot4cs.pck'
        pck_cs.write_bytes(build_pck_v2(pck_cs_entries))
        pck_cs_flags0 = self.root / 'godot4cs-flags0.pck'
        pck_cs_flags0.write_bytes(build_pck_v2(pck_cs_entries, flags=0))
        pck_digests = {
            path: hashlib.sha256(path.read_bytes()).hexdigest()
            for path in (pck_v3, pck_cs, pck_cs_flags0)
        }

        v3_derived = render_evidence.derive_expected_resources('godot', pck_v3)
        self.assertEqual(v3_derived['status'], 'available')
        self.assertEqual(v3_derived['inventory_source'], 'derived')
        self.assertEqual(v3_derived['key_resources'].get('title-background'),
                         'art/title.stex')
        v3_names = [entry['name'] for entry in v3_derived['resources']]
        self.assertEqual(sorted(v3_names),
                         ['art/title.stex', 'audio/theme.ogg', 'fonts/ui.ttf'])
        self.assertEqual(
            {entry['kind'] for entry in v3_derived['resources']},
            {'image', 'audio', 'font'})
        v3_assets = render_evidence.expected_assets('godot', pck_v3)
        v3_title = v3_assets['assets']['title-background']
        self.assertEqual(v3_title['name'], 'art/title.stex')
        self.assertEqual(v3_title['kind'], 'png')
        self.assertEqual(v3_title['bytes'], png_v3)
        self.assertEqual(v3_title['size'], (24, 16))

        cs_derived = render_evidence.derive_expected_resources('godot', pck_cs)
        self.assertEqual(cs_derived['status'], 'available')
        self.assertEqual(cs_derived['inventory_source'], 'derived')
        self.assertEqual(cs_derived['key_resources'].get('title-background'),
                         'art/title.ctex')
        cs_names = [entry['name'] for entry in cs_derived['resources']]
        self.assertEqual(sorted(cs_names),
                         ['art/title.ctex', 'audio/theme.sample',
                          'fonts/ui.fontdata'])
        cs_formats = {entry['name']: entry['format']
                      for entry in cs_derived['resources']}
        self.assertEqual(cs_formats['art/title.ctex'], 'ctex')
        self.assertEqual(cs_formats['audio/theme.sample'], 'sample')
        self.assertEqual(cs_formats['fonts/ui.fontdata'], 'fontdata')
        self.assertIn('is_csharp=True', cs_derived['boundaries'][0]['detail'])
        cs_assets = render_evidence.expected_assets('godot', pck_cs)
        cs_title = cs_assets['assets']['title-background']
        self.assertEqual(cs_title['name'], 'art/title.ctex')
        self.assertEqual(cs_title['kind'], 'png')
        self.assertEqual(cs_title['bytes'], png_cs)
        flags0_derived = render_evidence.derive_expected_resources(
            'godot', pck_cs_flags0)
        self.assertEqual(
            sorted(entry['name'] for entry in flags0_derived['resources']),
            sorted(cs_names))

        pck_dir = self.root / 'pck-dir-fixture'
        pck_dir.mkdir()
        (pck_dir / 'godot3.pck').write_bytes(pck_v3_bytes)
        dir_derived = render_evidence.derive_expected_resources('godot', pck_dir)
        self.assertEqual(dir_derived['status'], 'available')
        self.assertEqual(dir_derived['inventory_source'], 'derived')
        dir_assets = render_evidence.expected_assets('godot', pck_dir)
        self.assertEqual(dir_assets['assets']['title-background']['name'],
                         'art/title.stex')
        for suffix, pck_path, pck_bytes in (
                ('v3', pck_v3, pck_v3_bytes),
                ('cs', pck_cs, pck_cs.read_bytes())):
            exe_path = self.root / f'godot-{suffix}.exe'
            exe_path.write_bytes(wrap_embedded_pck(pck_bytes))
            embedded_derived = render_evidence.derive_expected_resources(
                'godot', exe_path)
            self.assertEqual(embedded_derived['status'], 'available')
            embedded_assets = render_evidence.expected_assets('godot', exe_path)
            self.assertEqual(
                embedded_assets['assets']['title-background']['name'],
                'art/title.stex' if suffix == 'v3' else 'art/title.ctex')

        adapter = localization_adapters.adapter_for('godot')
        fixture_digests = {}
        for name, project in projects.items():
            units = units_by_name[name]
            mapping = mappings[name]
            fixture_digests[name] = tree_digest(project)
            staged_direct = self.root / f'staged-direct-{name}'
            shutil.copytree(project, staged_direct)
            table = adapter.extract(staged_direct)
            self.assertEqual(len(units), len(table.entries), name)
            for entry in table.entries:
                entry.target = mapping[entry.source]
            report = adapter.apply(staged_direct, table)
            self.assertTrue(report['registered'], name)
            self.assertEqual(report['matched'], len(units), name)
            self.assertTrue((staged_direct / 'pc2a_l10n.po').is_file(), name)
            font_report = adapter.post_apply(staged_direct, table)
            self.assertIsNotNone(font_report, name)
            self.assertTrue(font_report['covered'], name)
            self.assertTrue(font_report['registered'], name)
            self.assertEqual(tree_digest(project), fixture_digests[name], name)

            side_dir = self.root / f'side-{name}'
            side_dir.mkdir()
            (side_dir / 'game.pck').write_bytes(
                pck_v3_bytes if name == 'godot3' else pck_cs.read_bytes())
            self.write_side_table(side_dir, units, mapping)
            staged_side = self.root / f'staged-side-{name}'
            shutil.copytree(project, staged_side)
            summary = backend.localize_project(
                staged_side,
                types.SimpleNamespace(engine='godot',
                                      localization_source='auto'),
                side_dir)
            self.assertIsNotNone(summary, name)
            self.assertEqual(summary['route'], 'workbook', name)
            self.assertEqual(summary['apply']['matched'], len(units), name)
            self.assertTrue(summary['apply']['registered'], name)
            self.assertTrue((staged_side / 'pc2a_l10n.po').is_file(), name)
            self.assertTrue(summary['font']['covered'], name)
            self.assertTrue((staged_side / 'pc2a_zh_font.ttf').is_file(), name)
            self.assertEqual(tree_digest(project), fixture_digests[name], name)

        for name, project in projects.items():
            assets = render_evidence.expected_assets('godot', project)
            self.assertEqual(assets['status'], 'available', name)
            title = assets['assets']['title-background']
            self.assertEqual(title['name'], 'art/title.png', name)
            derived = render_evidence.derive_expected_resources('godot', project)
            self.assertEqual(derived['status'], 'available', name)
            self.assertEqual(derived['inventory_source'], 'derived', name)
            counts = derived['inventory']
            self.assertGreater(counts['image']['count'], 0, name)
            self.assertGreater(counts['audio']['count'], 0, name)
            self.assertGreater(counts['font']['count'], 0, name)
            self.assertEqual(derived['key_resources'].get('title-background'),
                             'art/title.png', name)
            self.assertEqual(tree_digest(project), fixture_digests[name], name)

        for name, source, mode in (
                ('godot3', pck_v3, 'synthetic'),
                ('godot3', project_v3, 'captured'),
                ('godot4cs', pck_cs, 'synthetic'),
                ('godot4cs', project_cs, 'captured')):
            self.run_unified_closure(name, source, mode, backend)

        for name, project in projects.items():
            self.assertEqual(tree_digest(project), fixture_digests[name], name)
        for path, digest in pck_digests.items():
            self.assertEqual(
                hashlib.sha256(path.read_bytes()).hexdigest(), digest, path)

        # N1 regression: Godot 4 .ctex with DATA_FORMAT_IMAGE = 0 (raw RGB
        # pixels directly at stream + 16 with no 4-byte length prefix).
        raw_w, raw_h = 6, 4
        raw_rgb = bytearray()
        for y in range(raw_h):
            for x in range(raw_w):
                raw_rgb.extend(((x * 41 + 15) % 256,
                                (y * 57 + 40) % 256,
                                ((x + y) * 33 + 80) % 256))
        raw_ctex = build_raw_ctex_bytes(bytes(raw_rgb), raw_w, raw_h)
        pck_raw_ctex = self.root / 'godot4-raw-ctex.pck'
        pck_raw_ctex.write_bytes(build_pck_v2([
            ('project.godot', proj_text_cs.encode('utf-8')),
            ('main.tscn', scene_text_cs.encode('utf-8')),
            ('art/title.ctex', raw_ctex),
            ('audio/theme.wav',
             (project_cs / 'audio' / 'theme.wav').read_bytes()),
            ('fonts/ui.ttf',
             (project_cs / 'fonts' / 'ui.ttf').read_bytes()),
        ]))
        raw_assets = render_evidence.expected_assets('godot', pck_raw_ctex)
        self.assertEqual(raw_assets['status'], 'available')
        raw_title = raw_assets['assets']['title-background']
        self.assertEqual(raw_title['name'], 'art/title.ctex')
        self.assertEqual(raw_title['kind'], 'png')
        self.assertEqual(raw_title['size'], (raw_w, raw_h))
        self.assertTrue(raw_title['bytes'].startswith(render_evidence.PNG_MAGIC))

        # N5 regression: same basename frames from distinct directories stay
        # distinct on disk and do not overwrite each other.
        dir_a = self.root / 'frames-same-name-a'
        dir_b = self.root / 'frames-same-name-b'
        dir_a.mkdir()
        dir_b.mkdir()
        same_title = dir_a / 'frame.png'
        same_title.write_bytes(
            render_evidence.expected_assets(
                'godot', project_cs)['assets']['title-background']['bytes'])
        same_play = write_png_file(dir_b / 'frame.png', 19, 12)
        self.assertNotEqual(same_title.read_bytes(), same_play.read_bytes())
        n5_apk = self.root / 'n5-same-name.apk'
        n5_apk.write_bytes(b'n5-same-name-artifact')
        n5_sha = hashlib.sha256(n5_apk.read_bytes()).hexdigest()
        n5_ev = self.root / 'evidence-n5-same-name'
        n5_observations = {
            'translation': [{
                'step': 'translate-title', 'state': 'passed',
                'counts': {'matched': 1, 'missed': 0, 'missing_glyphs': 0},
            }],
        }
        n5_written = backend.write_unified_evidence(
            source=project_cs, artifact=n5_apk, out_dir=n5_ev,
            installed_sha=n5_sha,
            frames=[('title', same_title), ('play-scene', same_play)],
            observations=n5_observations,
            audio='non-silent', engine_gaps=0)
        self.assertEqual(n5_written['verdict'], 'pass', n5_written['blockers'])
        self.assertEqual(
            backend.verify_unified_evidence(
                n5_ev, artifact_sha=n5_sha, source=project_cs), [])
        n5_frame_rows = [
            line.split('\t')
            for line in (n5_ev / 'delivery-frames-godot.tsv').read_text(
                encoding='utf-8').splitlines()
            if line.strip() and not line.startswith('#')
            and not line.startswith('engine\t')
        ]
        self.assertEqual(len(n5_frame_rows), 2)
        title_dest = n5_ev / n5_frame_rows[0][2]
        play_dest = n5_ev / n5_frame_rows[1][2]
        self.assertNotEqual(title_dest.name, play_dest.name)
        self.assertEqual(title_dest.read_bytes(), same_title.read_bytes())
        self.assertEqual(play_dest.read_bytes(), same_play.read_bytes())
        n5_snaps = {
            name: (n5_ev / name).read_bytes()
            for name in ('delivery-frames-godot.tsv',
                         'delivery-resources-godot.tsv',
                         'runtime-evidence.tsv')
        }
        n5_repeat = backend.write_unified_evidence(
            source=project_cs, artifact=n5_apk, out_dir=n5_ev,
            installed_sha=n5_sha,
            frames=[('title', same_title), ('play-scene', same_play)],
            observations=n5_observations,
            audio='non-silent', engine_gaps=0)
        self.assertEqual(n5_repeat['verdict'], 'pass')
        for name, expected_bytes in n5_snaps.items():
            self.assertEqual((n5_ev / name).read_bytes(), expected_bytes)

        # B2 positive regression: Godot 3 APK layout accepted for major=3 and
        # major=None.
        apk_v3 = write_apk_zip(
            self.root / 'godot3-valid.apk',
            godot_apk_native_entries()
            + [
                ('assets/project.binary', b'ECFG\x00\x00\x00\x00'),
                ('assets/.import/title.png-1234.stex', b'GDST'),
            ]
            + godot_apk_license_entries(),
        )
        self.assertGreater(
            godot.GodotBackend._verify_apk_contents(apk_v3, major=3), 0)
        self.assertGreater(
            godot.GodotBackend._verify_apk_contents(apk_v3), 0)

        # B1 positive regression: GodotBackend.run on a Godot 4 source_dir
        # succeeds with no evidence args (no TSV created) and with standalone
        # evidence_dir outside artifacts (APK + 3 TSVs + pipeline-report.json).
        b1_project = self.make_resource_project(
            'b1-source-dir', config_version=5,
            feature_array='PackedStringArray', feature_version='4.7',
            feature_marker='GL Compatibility', audio_name='theme.wav')
        self.build_font(b1_project / 'fonts' / 'ui.ttf', '你好ABCabc')
        b1_digest = tree_digest(b1_project)
        pipe_backend, pipe_sdk, pipe_java = self.make_source_dir_pipeline_backend(
            'b1-pos', version='4.7')
        out_default = self.root / 'b1-out-default'
        args_default = types.SimpleNamespace(
            source=b1_project,
            name='SourceDemo',
            application_id='com.example.sourcedemo',
            out=out_default,
            sdk=pipe_sdk,
            java_home=pipe_java,
            keep_work=False,
            localization_source='none',
        )
        report_default = pipe_backend.run(args_default)
        default_apk = out_default / 'SourceDemo-Godot.apk'
        default_report_path = (
            out_default / 'SourceDemo-Godot-recovery' / 'pipeline-report.json')
        self.assertTrue(default_apk.is_file())
        self.assertTrue(default_report_path.is_file())
        self.assertEqual(
            json.loads(default_report_path.read_text(encoding='utf-8'))['apk'],
            str(default_apk))
        self.assertNotIn('unified_evidence', report_default)
        self.assertEqual(list(out_default.rglob('*.tsv')), [])

        out_ev = self.root / 'b1-out-ev'
        standalone_ev = self.root / 'b1-standalone-evidence'
        b1_capture = self.root / 'b1-capture'
        b1_capture.mkdir()
        b1_title = b1_capture / 'title.png'
        b1_title.write_bytes(
            render_evidence.expected_assets(
                'godot', b1_project)['assets']['title-background']['bytes'])
        b1_play = write_png_file(b1_capture / 'play.png', 19, 12)
        args_ev = types.SimpleNamespace(
            source=b1_project,
            name='SourceDemoEv',
            application_id='com.example.sourcedemoev',
            out=out_ev,
            sdk=pipe_sdk,
            java_home=pipe_java,
            keep_work=False,
            localization_source='none',
            evidence_dir=standalone_ev,
            installed_sha=report_default['sha256'],
            frames=[('title', b1_title), ('play-scene', b1_play)],
            observations=n5_observations,
            audio='non-silent',
            engine_gaps=0,
        )
        report_ev = pipe_backend.run(args_ev)
        ev_apk = out_ev / 'SourceDemoEv-Godot.apk'
        ev_report_path = (
            out_ev / 'SourceDemoEv-Godot-recovery' / 'pipeline-report.json')
        self.assertTrue(ev_apk.is_file())
        self.assertTrue(ev_report_path.is_file())
        self.assertEqual(report_ev['unified_evidence']['verdict'], 'pass')
        for name in ('delivery-frames-godot.tsv',
                     'delivery-resources-godot.tsv',
                     'runtime-evidence.tsv'):
            self.assertTrue((standalone_ev / name).is_file(), name)
        self.assertEqual(
            pipe_backend.verify_unified_evidence(
                standalone_ev, artifact_sha=report_ev['sha256'],
                source=b1_project), [])
        self.assertEqual(tree_digest(b1_project), b1_digest)

    def test_godot_gate_rejects_missing_evidence(self):
        fixture = self.make_resource_project(
            'gate-v4cs', config_version=5,
            feature_array='PackedStringArray', feature_version='4.7',
            feature_marker='GL Compatibility', csharp=True,
            audio_name='theme.wav')
        self.build_font(fixture / 'fonts' / 'ui.ttf', '你好ABCabc')
        backend = godot.GodotBackend(toolchain_home=self.root / 'tools')
        artifact = self.root / 'gate.apk'
        artifact.write_bytes(b'gate-artifact')
        sha = hashlib.sha256(artifact.read_bytes()).hexdigest()
        ev_dir = self.root / 'evidence'
        written = backend.write_unified_evidence(
            source=fixture, artifact=artifact, out_dir=ev_dir,
            installed_sha=sha, allow_synthetic_frames=True)
        self.assertEqual(written['verdict'], 'pass', written['blockers'])
        manifest = ev_dir / 'runtime-evidence.tsv'
        frames_tsv = ev_dir / 'delivery-frames-godot.tsv'
        resources_tsv = ev_dir / 'delivery-resources-godot.tsv'
        self.assertEqual(
            backend.verify_unified_evidence(
                ev_dir, artifact_sha=sha, source=fixture), [])
        self.assertEqual(
            pc2android.evaluate_render_evidence_bound(
                manifest, 'godot', ev_dir), [])
        self.assertEqual(
            pc2android.evaluate_resource_evidence_bound(
                manifest, 'godot', ev_dir, game_dir=fixture), [])
        saved_frames = frames_tsv.read_text(encoding='utf-8')
        saved_resources = resources_tsv.read_text(encoding='utf-8')
        saved_runtime = manifest.read_text(encoding='utf-8')

        frames_tsv.unlink()
        frame_errs = pc2android.evaluate_render_evidence_bound(
            manifest, 'godot', ev_dir)
        self.assertIn('missing-frame-evidence:godot', frame_errs)
        self.assertTrue(backend.verify_unified_evidence(
            ev_dir, artifact_sha=sha, source=fixture))
        frames_tsv.write_text(saved_frames, encoding='utf-8')

        resources_tsv.unlink()
        resource_errs = pc2android.evaluate_resource_evidence_bound(
            manifest, 'godot', ev_dir, game_dir=fixture)
        self.assertIn('missing-resource-evidence:godot', resource_errs)
        self.assertIn(
            'missing-resource-evidence:godot',
            pc2android.evaluate_render_evidence_bound(manifest, 'godot', ev_dir))
        self.assertTrue(backend.verify_unified_evidence(
            ev_dir, artifact_sha=sha, source=fixture))
        resources_tsv.write_text(saved_resources, encoding='utf-8')

        manifest.unlink()
        missing_runtime = pc2android.evaluate_render_evidence_bound(
            manifest, 'godot', ev_dir)
        self.assertIn('missing-runtime-evidence:godot', missing_runtime)
        self.assertIn(
            'missing-runtime-evidence:godot',
            pc2android.evaluate_resource_evidence_bound(
                manifest, 'godot', ev_dir))
        self.assertIn(
            'missing-runtime-evidence:godot',
            backend.verify_unified_evidence(ev_dir, artifact_sha=sha, source=fixture))
        manifest.write_text(saved_runtime, encoding='utf-8')

        resources_tsv.write_text(
            saved_resources.replace('# inventory_source=derived',
                                    '# inventory_source=unavailable'),
            encoding='utf-8')
        tampered = render_evidence.verify_resource_manifest(
            resources_tsv, 'godot', artifact_sha=sha, game_dir=fixture)
        self.assertIn(
            'resource-inventory-mismatch:godot:inventory_source=unavailable'
            '(expected-derived)', tampered)
        self.assertTrue(pc2android.evaluate_resource_evidence_bound(
            manifest, 'godot', ev_dir, game_dir=fixture))
        self.assertTrue(pc2android.evaluate_render_evidence_bound(
            manifest, 'godot', ev_dir))
        self.assertTrue(any(
            'inventory_source=unavailable(expected-derived)' in error
            for error in render_evidence.verify_resource_manifest(
                resources_tsv, 'godot', artifact_sha=sha)))
        resources_tsv.write_text(saved_resources, encoding='utf-8')

        frames_tsv.write_text(
            saved_frames.replace(f'# artifact_sha={sha}',
                                 f"# artifact_sha={'f' * 64}"),
            encoding='utf-8')
        self.assertTrue(any(
            'frame-evidence-sha-mismatch' in error
            for error in render_evidence.verify_frames_manifest(
                frames_tsv, 'godot', artifact_sha=sha)))
        self.assertTrue(pc2android.evaluate_render_evidence_bound(
            manifest, 'godot', ev_dir))
        frames_tsv.write_text(saved_frames, encoding='utf-8')

        resources_tsv.write_text(
            saved_resources.replace(f'# artifact_sha={sha}',
                                    f"# artifact_sha={'e' * 64}"),
            encoding='utf-8')
        self.assertTrue(any(
            'resource-sha-mismatch' in error
            for error in render_evidence.verify_resource_manifest(
                resources_tsv, 'godot', artifact_sha=sha)))
        self.assertTrue(pc2android.evaluate_resource_evidence_bound(
            manifest, 'godot', ev_dir))
        resources_tsv.write_text(saved_resources, encoding='utf-8')

        mismatch_dir = self.root / 'evidence-sha-mismatch'
        mismatch = backend.write_unified_evidence(
            source=fixture, artifact=artifact, out_dir=mismatch_dir,
            installed_sha='9' * 64, allow_synthetic_frames=True)
        self.assertEqual(mismatch['verdict'], 'fail')
        self.assertTrue(any(
            blocker.startswith('sha-mismatch:godot:')
            for blocker in mismatch['blockers']))
        mismatch_rows = [
            line.split('\t') for line in (
                mismatch_dir / 'runtime-evidence.tsv').read_text(
                    encoding='utf-8').splitlines()
            if line.strip() and not line.startswith('engine\t')
        ]
        self.assertEqual(mismatch_rows[0][3], '9' * 64)
        self.assertEqual(mismatch_rows[0][6], 'fail')
        mismatch_errs = backend.verify_unified_evidence(
            mismatch_dir, artifact_sha=sha, source=fixture)
        self.assertTrue(any(
            error.startswith('sha-mismatch:godot:')
            for error in mismatch_errs))

        no_frames_dir = self.root / 'evidence-no-frames'
        with self.assertRaises(godot.GodotBackendError):
            backend.write_unified_evidence(
                source=fixture, artifact=artifact, out_dir=no_frames_dir,
                installed_sha=sha)
        self.assertFalse((no_frames_dir / 'delivery-frames-godot.tsv').exists())
        self.assertFalse((no_frames_dir / 'runtime-evidence.tsv').exists())
        capture = self.root / 'capture'
        capture.mkdir()
        title_capture = capture / 'title.png'
        title_capture.write_bytes(
            render_evidence.expected_assets(
                'godot', fixture)['assets']['title-background']['bytes'])
        play_capture = write_png_file(capture / 'play.png', 18, 12)
        no_sha_dir = self.root / 'evidence-no-sha'
        with self.assertRaises(godot.GodotBackendError):
            backend.write_unified_evidence(
                source=fixture, artifact=artifact, out_dir=no_sha_dir,
                frames=[('title', title_capture), ('play-scene', play_capture)])
        self.assertFalse((no_sha_dir / 'runtime-evidence.tsv').exists())
        empty_sha_dir = self.root / 'evidence-empty-sha'
        with self.assertRaises(godot.GodotBackendError):
            backend.write_unified_evidence(
                source=fixture, artifact=artifact, out_dir=empty_sha_dir,
                installed_sha='', allow_synthetic_frames=True)
        self.assertFalse((empty_sha_dir / 'runtime-evidence.tsv').exists())

        black = capture / 'black.png'
        black.write_bytes(
            render_evidence._encode_png_rgb(16, 16, b'\x00' * (16 * 16 * 3)))
        black_dir = self.root / 'evidence-black'
        black_result = backend.write_unified_evidence(
            source=fixture, artifact=artifact, out_dir=black_dir,
            installed_sha=sha,
            frames=[('title', black), ('play-scene', play_capture)],
            audio='non-silent', engine_gaps=0)
        self.assertEqual(black_result['verdict'], 'fail')
        self.assertTrue(black_result['blockers'])
        black_rows = [
            line.split('\t') for line in (
                black_dir / 'runtime-evidence.tsv').read_text(
                    encoding='utf-8').splitlines()
            if line.strip() and not line.startswith('engine\t')
        ]
        self.assertEqual(black_rows[0][6], 'fail')
        self.assertTrue(backend.verify_unified_evidence(
            black_dir, artifact_sha=sha, source=fixture))
        with self.assertRaises(godot.GodotBackendError):
            backend.write_unified_evidence(
                source=fixture, artifact=artifact,
                out_dir=self.root / 'evidence-force-pass',
                installed_sha=sha,
                frames=[('title', black), ('play-scene', play_capture)],
                audio='non-silent', engine_gaps=0, verdict='pass')

        empty = self.root / 'empty-godot'
        empty.mkdir()
        with self.assertRaises(render_evidence.RenderEvidenceError):
            render_evidence.derive_expected_resources('godot', empty)
        with self.assertRaises(render_evidence.RenderEvidenceError):
            render_evidence.expected_assets('godot', empty)
        with self.assertRaises(render_evidence.RenderEvidenceError):
            render_evidence.derive_expected_resources('godot')
        with self.assertRaises(render_evidence.RenderEvidenceError):
            render_evidence.expected_assets('godot')
        partial = self.root / 'partial-godot'
        partial.mkdir()
        (partial / 'Main.cs').write_text('class Main {}', encoding='utf-8')
        with self.assertRaises(render_evidence.RenderEvidenceError):
            render_evidence.derive_expected_resources('godot', partial)
        with self.assertRaises(render_evidence.RenderEvidenceError):
            render_evidence.expected_assets('godot', partial)
        bad_pck = self.root / 'bad.pck'
        bad_pck.write_bytes(b'NOTGDPC' + b'\x00' * 64)
        with self.assertRaises(render_evidence.RenderEvidenceError):
            render_evidence.derive_expected_resources('godot', bad_pck)
        with self.assertRaises(render_evidence.RenderEvidenceError):
            render_evidence.expected_assets('godot', bad_pck)
        corrupt_dir = self.root / 'corrupt-dir'
        corrupt_dir.mkdir()
        (corrupt_dir / 'game.pck').write_bytes(b'NOTGDPC' + b'\x00' * 32)
        with self.assertRaises(render_evidence.RenderEvidenceError):
            render_evidence.derive_expected_resources('godot', corrupt_dir)
        proj_text = (fixture / 'project.godot').read_text(encoding='utf-8')
        png_bytes = (fixture / 'art' / 'title.png').read_bytes()
        valid_pck = build_pck_v2([
            ('project.godot', proj_text.encode('utf-8')),
            ('art/title.png', png_bytes),
            ('audio/theme.wav', (fixture / 'audio' / 'theme.wav').read_bytes()),
            ('fonts/ui.ttf', (fixture / 'fonts' / 'ui.ttf').read_bytes()),
        ])
        truncated = self.root / 'truncated.pck'
        truncated.write_bytes(valid_pck[:len(valid_pck) // 2])
        with self.assertRaises(render_evidence.RenderEvidenceError):
            render_evidence.derive_expected_resources('godot', truncated)
        tiny = self.root / 'tiny.pck'
        tiny.write_bytes(b'GDPC' + b'\x00' * 20)
        with self.assertRaises(render_evidence.RenderEvidenceError):
            render_evidence.expected_assets('godot', tiny)
        no_cfg = self.root / 'nocfg.pck'
        no_cfg.write_bytes(build_pck_v2([('art/title.png', png_bytes)]))
        with self.assertRaises(render_evidence.RenderEvidenceError):
            render_evidence.derive_expected_resources('godot', no_cfg)
        zero_media = self.root / 'zero-media.pck'
        zero_media.write_bytes(build_pck_v2([
            ('project.godot', proj_text.encode('utf-8')),
        ]))
        with self.assertRaises(render_evidence.RenderEvidenceError):
            render_evidence.derive_expected_resources('godot', zero_media)
        corrupt_exe = self.root / 'corrupt.exe'
        corrupt_exe.write_bytes(
            b'MZ' + b'\x00' * 100 + b'GDPC' + struct.pack('<Q', 999999)
            + b'GDPC')
        with self.assertRaises(render_evidence.RenderEvidenceError):
            render_evidence.derive_expected_resources('godot', corrupt_exe)

        # B3 negative regression: truncated 4-byte ECFG project.binary raises
        # RenderEvidenceError / GodotBackendError instead of leaking struct.error.
        pck_ecfg = self.root / 'truncated-ecfg.pck'
        pck_ecfg.write_bytes(build_pck_v2([
            ('project.binary', b'ECFG'),
            ('art/title.png', png_bytes),
            ('audio/theme.wav',
             (fixture / 'audio' / 'theme.wav').read_bytes()),
            ('fonts/ui.ttf', (fixture / 'fonts' / 'ui.ttf').read_bytes()),
        ]))
        with self.assertRaises(render_evidence.RenderEvidenceError):
            render_evidence.derive_expected_resources('godot', pck_ecfg)
        with self.assertRaises(godot.GodotBackendError):
            backend.write_unified_evidence(
                source=pck_ecfg, artifact=artifact,
                out_dir=self.root / 'evidence-ecfg',
                installed_sha=sha, allow_synthetic_frames=True)

        # B2 negative regression: Godot 3 APK layout rejected under major=4,
        # and license-only APK rejected under both major=3 and major=None.
        apk_v3_neg = write_apk_zip(
            self.root / 'godot3-neg.apk',
            godot_apk_native_entries()
            + [
                ('assets/project.binary', b'ECFG\x00\x00\x00\x00'),
                ('assets/.import/title.png-1234.stex', b'GDST'),
            ]
            + godot_apk_license_entries(),
        )
        with self.assertRaises(godot.GodotBackendError):
            godot.GodotBackend._verify_apk_contents(apk_v3_neg, major=4)
        apk_no_res = write_apk_zip(
            self.root / 'godot-no-resources.apk',
            godot_apk_native_entries() + godot_apk_license_entries(),
        )
        with self.assertRaises(godot.GodotBackendError):
            godot.GodotBackend._verify_apk_contents(apk_no_res, major=3)
        with self.assertRaises(godot.GodotBackendError):
            godot.GodotBackend._verify_apk_contents(apk_no_res)

        # N3 negative regression: tampering source_sha (row[1]) in
        # runtime-evidence.tsv triggers source-sha-mismatch.
        runtime_lines = saved_runtime.splitlines()
        header_line, data_line = runtime_lines[0], runtime_lines[1]
        data_cols = data_line.split('\t')
        real_source_sha = data_cols[1]
        other_sha = '0' * 64 if real_source_sha != '0' * 64 else 'f' * 64
        for tampered_src_sha in ('not-a-sha', other_sha):
            tampered_cols = list(data_cols)
            tampered_cols[1] = tampered_src_sha
            manifest.write_text(
                header_line + '\n' + '\t'.join(tampered_cols) + '\n',
                encoding='utf-8')
            src_errs = backend.verify_unified_evidence(
                ev_dir, artifact_sha=sha, source=fixture)
            self.assertTrue(
                any('source-sha-mismatch' in err for err in src_errs),
                f'expected source-sha-mismatch for {tampered_src_sha!r}, '
                f'got {src_errs}')
        manifest.write_text(saved_runtime, encoding='utf-8')

        # N1a regression: offline verify without source/game_dir flags malformed source_sha.
        malformed_cols = list(data_cols)
        malformed_cols[1] = 'NOT-A-VALID-SHA'
        manifest.write_text(
            header_line + '\n' + '\t'.join(malformed_cols) + '\n',
            encoding='utf-8')
        offline_errs = backend.verify_unified_evidence(ev_dir, artifact_sha=sha)
        self.assertTrue(offline_errs)
        self.assertIn('malformed-runtime-evidence:godot:source_sha', offline_errs)

        # N1b regression: passing game_dir without source detects source_sha mismatch.
        mismatch_hex = 'f' * 64 if real_source_sha != 'f' * 64 else '0' * 64
        mismatch_cols = list(data_cols)
        mismatch_cols[1] = mismatch_hex
        manifest.write_text(
            header_line + '\n' + '\t'.join(mismatch_cols) + '\n',
            encoding='utf-8')
        game_dir_errs = backend.verify_unified_evidence(
            ev_dir, game_dir=fixture, artifact_sha=sha)
        self.assertTrue(
            any('source-sha-mismatch:godot:' in err for err in game_dir_errs),
            f'expected source-sha-mismatch:godot: for game_dir verify, got {game_dir_errs}')
        manifest.write_text(saved_runtime, encoding='utf-8')

        # N2 regression: failing validation in write_unified_evidence leaves no empty out_dir.
        missing_audio_dir = self.root / 'evidence-bogus-audio'
        self.assertFalse(missing_audio_dir.exists())
        with self.assertRaises(godot.GodotBackendError):
            backend.write_unified_evidence(
                source=fixture, artifact=artifact, out_dir=missing_audio_dir,
                installed_sha=sha, audio='bogus-audio',
                allow_synthetic_frames=True)
        self.assertFalse(missing_audio_dir.exists())
        missing_source_dir = self.root / 'evidence-invalid-source'
        self.assertFalse(missing_source_dir.exists())
        with self.assertRaises(godot.GodotBackendError):
            backend.write_unified_evidence(
                source=pck_ecfg, artifact=artifact, out_dir=missing_source_dir,
                installed_sha=sha, allow_synthetic_frames=True)
        self.assertFalse(missing_source_dir.exists())

        # B1 negative regression: source_dir with evidence_dir only (missing
        # frames and installed_sha) raises GodotBackendError and writes no TSV.
        b1_neg_project = self.make_resource_project(
            'b1-neg-source-dir', config_version=5,
            feature_array='PackedStringArray', feature_version='4.7',
            feature_marker='GL Compatibility', audio_name='theme.wav')
        self.build_font(b1_neg_project / 'fonts' / 'ui.ttf', '你好ABCabc')
        neg_backend, neg_sdk, neg_java = self.make_source_dir_pipeline_backend(
            'b1-neg', version='4.7')
        b1_neg_ev = self.root / 'b1-neg-evidence'
        b1_neg_args = types.SimpleNamespace(
            source=b1_neg_project,
            name='SourceNeg',
            application_id='com.example.sourceneg',
            out=self.root / 'b1-neg-out',
            sdk=neg_sdk,
            java_home=neg_java,
            keep_work=False,
            localization_source='none',
            evidence_dir=b1_neg_ev,
        )
        with self.assertRaises(godot.GodotBackendError):
            neg_backend.run(b1_neg_args)
        for name in ('delivery-frames-godot.tsv',
                     'delivery-resources-godot.tsv',
                     'runtime-evidence.tsv'):
            self.assertFalse((b1_neg_ev / name).exists(), name)


if __name__ == '__main__':
    unittest.main()
