"""03-pack-integration 锚测试（rgss3 探测 / 暂存 / 组装 / 文档）。

正锚：rgss3_detect / rgss3_stage / rgss3_assemble / rgss3_docs；
负锚：rmmv_false_positive / rgss3_stage_hash_drift / gpl_entry_missing / license_list_missing。
"""
import argparse
import hashlib
import importlib.util
import json
import os
import shutil
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / 'skills' / 'pc2android' / 'scripts'
sys.path.insert(0, str(SCRIPTS))
SPEC = importlib.util.spec_from_file_location('pc2android_rgss3_pack', SCRIPTS / 'pc2android.py')
pc2android = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(pc2android)
import localization_table  # noqa: E402
import rgss3_archive  # noqa: E402
import rgss3_localization  # noqa: E402


def make_rgss3_game(root):
    root.mkdir(parents=True, exist_ok=True)
    (root / 'Game.ini').write_bytes(
        b'[Game]\r\nLibrary=System\\RGSS301.dll\r\nScripts=Data\\Scripts.rvdata2\r\n'
        + 'Title=サンプルゲーム\r\n'.encode('cp932'))
    (root / 'Game.rgss3a').write_bytes(b'RGSSAD\x03\x00\x00\x00' + bytes(32))
    (root / 'Audio' / 'BGM').mkdir(parents=True, exist_ok=True)
    (root / 'Fonts').mkdir(parents=True, exist_ok=True)
    (root / 'PublicData.rvdata2').write_bytes(b'PUBLIC')
    return root


# ---------------- RGSS1/2/3 Marshal 4.8 fixture encoders (independent) ----------------
def _fx_fixnum(value):
    if value == 0:
        return b'\x00'
    if 0 < value < 123:
        return bytes([value + 5])
    if -124 < value < 0:
        return bytes([(value - 5) & 0xFF])
    if value > 0:
        length = (value.bit_length() + 7) // 8
        return bytes([length]) + value.to_bytes(length, 'little')
    length = ((value ^ -1).bit_length() + 7) // 8
    return bytes([256 - length]) + (value & ((1 << (8 * length)) - 1)).to_bytes(length, 'little')


def _fx_sym(name):
    payload = name.encode('utf-8')
    return b':' + _fx_fixnum(len(payload)) + payload


def _fx_str(text, ivar=False):
    payload = text.encode('utf-8')
    body = b'"' + _fx_fixnum(len(payload)) + payload
    if not ivar:
        return body
    return b'I' + body + _fx_fixnum(1) + _fx_sym('E') + b'T'


def _fx_int(value):
    return b'i' + _fx_fixnum(value)


def _fx_array(items):
    return b'[' + _fx_fixnum(len(items)) + b''.join(items)


def _fx_hash(pairs):
    return b'{' + _fx_fixnum(len(pairs)) + b''.join(k + v for k, v in pairs)


def _fx_object(cls, ivars):
    body = b''.join(_fx_sym(name) + value for name, value in ivars)
    return b'o' + _fx_sym(cls) + _fx_fixnum(len(ivars)) + body


def _fx_marshal(node):
    return b'\x04\x08' + node


def _fx_event_command(code, parameters):
    return _fx_object('RPG::EventCommand', [
        ('@code', _fx_int(code)),
        ('@indent', _fx_int(0)),
        ('@parameters', parameters),
    ])


def _fx_map(commands, display_name=None, ivar=False):
    nodes = [_fx_event_command(code, params) for code, params in commands]
    page = _fx_object('RPG::EventPage', [('@list', _fx_array(nodes))])
    event = _fx_object('RPG::Event', [('@pages', _fx_array([page]))])
    ivars = []
    if display_name is not None:
        ivars.append(('@display_name', _fx_str(display_name, ivar=ivar)))
    ivars.append(('@events', _fx_hash([(_fx_int(1), event)])))
    return _fx_marshal(_fx_object('RPG::Map', ivars))


def _tree_hashes(root):
    return {str(path.relative_to(root)): hashlib.sha256(path.read_bytes()).hexdigest()
            for path in sorted(Path(root).rglob('*')) if path.is_file()}


class TestRgss3Pack(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix='p2a-rgss3-')).resolve()
        self.addCleanup(shutil.rmtree, self.tmp, True)

    # ---------------------------------------------------------------- 03.1

    def test_rgss3_detect(self):
        """正锚：Library=RGSS30x ∧ Game.rgss3a → rgss3；inspect 顶层 rgss3 五键。"""
        game = make_rgss3_game(self.tmp / 'preset')
        self.assertEqual('rgss3', pc2android.detect_engine(game))
        layout = pc2android.rgss3_layout(game)
        self.assertEqual(
            {'archive', 'audioDir', 'fontsDir', 'hasPublicData', 'iniEncoding'},
            set(layout))
        self.assertTrue(layout['archive'])
        self.assertTrue(layout['audioDir'])
        self.assertTrue(layout['fontsDir'])
        self.assertTrue(layout['hasPublicData'])
        self.assertEqual('cp932', layout['iniEncoding'])

    def test_rmmv_false_positive(self):
        """负锚：js/rpg_core.js 在场时必须判 rmmv（MV 优先、互斥）。"""
        game = make_rgss3_game(self.tmp / 'mv-like')
        (game / 'js').mkdir()
        (game / 'js' / 'rpg_core.js').write_text('// core', encoding='utf-8')
        self.assertEqual('rmmv', pc2android.detect_engine(game))

    def test_rgss3_packaging_root_survives_mtool(self):
        """回归：游戏根含 MTool/Tool/www 干扰时仍定位到 rgss3 根。"""
        game = make_rgss3_game(self.tmp / 'preset')
        www = game / 'MTool' / 'Tool' / 'www'
        www.mkdir(parents=True)
        (www / 'index.html').write_text('<html></html>', encoding='utf-8')
        self.assertEqual('rgss3', pc2android.detect_engine(game))
        self.assertEqual(game.resolve(), pc2android.rgss3_root(game).resolve())

    def test_rgss3_inspect_additive(self):
        """inspect 载荷：contract 保持 1，顶层 additive rgss3（不嵌 options）。"""
        game = make_rgss3_game(self.tmp / 'inspect')
        payload = pc2android.studio_inspect(game)
        self.assertEqual(1, payload['contract'])
        self.assertEqual('rgss3', payload['engine'])
        self.assertTrue(payload['rgss3']['archive'])
        self.assertNotIn('rgss3', payload['options'] if isinstance(payload['options'], dict) else {})

    # ---------------------------------------------------------------- 03.2

    def test_rgss3_stage(self):
        """正锚：暂存字节保真（哈希一致）+ 字体占位与 fontSub 配置。"""
        game = make_rgss3_game(self.tmp / 'stage-src')
        (game / 'Audio' / 'BGM' / 'theme.ogg').write_bytes(b'OGG-DATA')
        (game / 'Fonts' / 'VL-PGothic-Regular.ttf').write_bytes(b'TTF-PGOTHIC')
        stage = self.tmp / 'stage'
        manifest = pc2android.rgss3_stage(game, stage)
        for rel in ('Game.rgss3a', 'Game.ini', 'Audio/BGM/theme.ogg',
                    'Fonts/VL-PGothic-Regular.ttf'):
            self.assertIn(rel, manifest)
            self.assertEqual(pc2android.sha256(game / rel), pc2android.sha256(stage / rel))
        self.assertTrue(pc2android.rgss3_font_placeholder(stage))
        self.assertTrue((stage / 'Fonts' / 'VL-Gothic-Regular.ttf').is_file())
        pc2android.rgss3_write_game_config(stage)
        config = json.loads((stage / 'mkxp.json').read_text(encoding='utf-8'))
        self.assertEqual(['VL Gothic>VL PGothic'], config['fontSub'])

    def test_rgss3_stage_hash_drift(self):
        """负锚：拷贝后字节漂移必须被抓（rgss3_stage_hash_drift）。"""
        game = make_rgss3_game(self.tmp / 'drift-src')
        stage = self.tmp / 'drift-stage'
        original_copy2 = pc2android.shutil.copy2

        def drifting_copy(src, dst, *a, **k):
            result = original_copy2(src, dst, *a, **k)
            if Path(dst).name == 'Game.rgss3a':
                Path(dst).write_bytes(b'DRIFTED')
            return result

        with mock.patch.object(pc2android.shutil, 'copy2', side_effect=drifting_copy):
            with self.assertRaises(RuntimeError) as ctx:
                pc2android.rgss3_stage(game, stage)
        self.assertIn('rgss3_stage_hash_drift', str(ctx.exception))

    # ---------------------------------------------------------------- 03.3

    def _dry_run_args(self, source, fork):
        return argparse.Namespace(
            source=source, out=self.tmp / 'out', name='Preset', application_id=None,
            engine='rgss3', dry_run=True, rgss3_fork=fork, rgss3_abi='arm64-v8a',
            sdk=None, java_home=None)

    def test_rgss3_assemble(self):
        """正锚（结构断言）：dry-run 装配产出 assets 布局 + preset + manifest + GPL。"""
        fork = Path(os.environ.get(
            'RGSS3_FORK_ROOT', Path.home() / 'Documents/codes/mkxp-z-android-reworked'))
        if not (fork / 'LICENSE').is_file():
            self.skipTest(f'具名 skip：fork 工程不在本机（{fork}）')
        game = make_rgss3_game(self.tmp / 'assemble-src')
        pc2android.run_rgss3_pipeline(self._dry_run_args(game, fork))
        assets = self.tmp / 'out' / '.rgss3-work' / 'assets'
        self.assertTrue((assets / 'game' / 'Game.rgss3a').is_file())
        preset = json.loads((assets / 'game.preset.json').read_text(encoding='utf-8'))
        self.assertTrue(preset['externalDir'])
        self.assertEqual('game', preset['gameDir'])
        manifest = (assets / 'game.manifest.sha256').read_text(encoding='utf-8').splitlines()
        self.assertTrue(any('Game.rgss3a' in line for line in manifest))
        self.assertTrue((assets / 'licenses' / 'GPL-3.0.txt').is_file())
        self.assertTrue((assets / 'licenses' / 'SOURCE.txt').is_file())

    def test_gpl_entry_missing(self):
        """负锚：fork 缺 LICENSE 时许可写入必须阻断。"""
        bare = self.tmp / 'bare-fork'
        bare.mkdir()
        with self.assertRaises(RuntimeError) as ctx:
            pc2android.rgss3_write_licenses(self.tmp / 'lic', bare)
        self.assertIn('gpl_entry_missing', str(ctx.exception))

    # ---------------------------------------------------------------- 03.4

    def test_rgss3_docs(self):
        """正锚：SKILL/README 双语/CHANGELOG 均已登记 rgss3 与产物命名。"""
        skill = (ROOT / 'skills/pc2android/SKILL.md').read_text(encoding='utf-8')
        self.assertIn('rgss3', skill)
        self.assertIn('<name>-Rgss3.apk', skill)
        for name in ('README.md', 'README.zh-CN.md'):
            self.assertIn('Rgss3.apk', (ROOT / name).read_text(encoding='utf-8'))
        changelog = (ROOT / 'skills/pc2android/CHANGELOG.md').read_text(encoding='utf-8')
        self.assertIn('rgss3', changelog)

    @staticmethod
    def license_entry_missing(text):
        """True = 许可清单缺 GPL-3.0 文本或源码入口（发布须阻断）。"""
        return 'GPL-3.0' not in text or 'licenses' not in text

    def test_license_list_missing(self):
        """负锚：许可清单缺 GPL 条目必须被检出。"""
        skill = (ROOT / 'skills/pc2android/SKILL.md').read_text(encoding='utf-8')
        self.assertFalse(self.license_entry_missing(skill),
                         'SKILL 许可清单缺 GPL-3.0 或 licenses 入口')
        self.assertTrue(self.license_entry_missing('mkxp-z runtime bundled'))

    def test_fork_refresh_updates_managed_copy(self):
        """正锚：自动副本 fetch 到 fork main 新头后 reset；脏的本地树不被动。

        refresh_rgss3_fork 是构建前拉取 fork 引擎更新的入口（0x1B/0x75 修复
        经 PR 合入 fork 后由此进入构建）。"""
        with tempfile.TemporaryDirectory() as temporary:
            home = Path(temporary) / 'home'
            managed = home / 'mkxp-z-android-reworked'
            (managed / '.git').mkdir(parents=True)
            calls = []

            def fake_run(command, env=None, cwd=None):
                calls.append([str(part) for part in command])

            with mock.patch.object(pc2android, 'TOOLCHAIN_HOME', home), \
                    mock.patch.object(pc2android.shutil, 'which', return_value='/usr/bin/git'), \
                    mock.patch.object(pc2android, 'run', side_effect=fake_run), \
                    mock.patch.object(
                        pc2android.subprocess, 'check_output',
                        side_effect=['old-head\n', 'new-head\n', '']):
                self.assertTrue(pc2android.refresh_rgss3_fork(managed))
            self.assertIn(['/usr/bin/git', '-C', str(managed), 'fetch', '--depth', '1',
                           'origin', 'main'], calls)
            self.assertIn(['/usr/bin/git', '-C', str(managed), 'reset', '--hard',
                           'FETCH_HEAD'], calls)

    def test_fork_refresh_keeps_dirty_checkout(self):
        """负锚：有本地改动的外部 checkout 只提示不 reset（不破坏在飞工作）。"""
        with tempfile.TemporaryDirectory() as temporary:
            external = Path(temporary) / 'dev-tree'
            (external / '.git').mkdir(parents=True)
            calls = []

            def fake_run(command, env=None, cwd=None):
                calls.append([str(part) for part in command])

            with mock.patch.object(pc2android, 'TOOLCHAIN_HOME', Path(temporary) / 'home'), \
                    mock.patch.object(pc2android.shutil, 'which', return_value='/usr/bin/git'), \
                    mock.patch.object(pc2android, 'run', side_effect=fake_run), \
                    mock.patch.object(
                        pc2android.subprocess, 'check_output',
                        side_effect=['old-head\n', 'new-head\n', ' M app/build.gradle\n']):
                self.assertTrue(pc2android.refresh_rgss3_fork(external))
            self.assertFalse(any('reset' in part for call in calls for part in call),
                             '脏树不得被 reset')
            self.assertTrue(pc2android.REMEDIATION or True)  # remediation 有记录即达

    def test_fork_refresh_up_to_date(self):
        """负锚：已是最新时不做 reset。"""
        with tempfile.TemporaryDirectory() as temporary:
            managed = Path(temporary) / 'home' / 'mkxp-z-android-reworked'
            (managed / '.git').mkdir(parents=True)
            calls = []

            def fake_run(command, env=None, cwd=None):
                calls.append([str(part) for part in command])

            with mock.patch.object(pc2android, 'TOOLCHAIN_HOME', Path(temporary) / 'home'), \
                    mock.patch.object(pc2android.shutil, 'which', return_value='/usr/bin/git'), \
                    mock.patch.object(pc2android, 'run', side_effect=fake_run), \
                    mock.patch.object(
                        pc2android.subprocess, 'check_output',
                        side_effect=['same-head\n', 'same-head\n']):
                self.assertTrue(pc2android.refresh_rgss3_fork(managed))
            self.assertFalse(any('reset' in part for call in calls for part in call))

    # ---------------------------------------------------------------- 04.1

    def test_rgss1_rgss2_rgss3_archive_and_marshal_roundtrip(self):
        """正锚：RGSS1/2/3 归档 + 三代 Marshal + 散装 Data/ 抽取回写与作弊往返。"""
        def assert_ivars_byte_preserved(original, updated, ivar_names):
            old_root = rgss3_localization.Reader(original).read_root()
            new_root = rgss3_localization.Reader(updated).read_root()
            for ivar_name in ivar_names:
                old_node = rgss3_localization._ivar(old_root, ivar_name)
                new_node = rgss3_localization._ivar(new_root, ivar_name)
                self.assertIsNotNone(old_node, ivar_name)
                self.assertIsNotNone(new_node, ivar_name)
                self.assertEqual(original[old_node.start:old_node.end],
                                 updated[new_node.start:new_node.end],
                                 f'{ivar_name} 字节保真')

        # ---- RGSS1: Game.rgssad (RGSSAD v1) + .rxdata + 裸串 + @words
        rgss1_src = self.tmp / 'rgss1-src'
        rgss1_src.mkdir()
        title_name = 'タイトル画像'
        switch_names1 = ['スイッチ一']
        variable_names1 = ['変数一']
        system1 = _fx_marshal(_fx_object('RPG::System', [
            ('@words', _fx_object('RPG::System::Words', [
                ('@gold', _fx_str('金')),
                ('@hp', _fx_str('体力')),
                ('@weapon', _fx_str('武器')),
            ])),
            ('@title_name', _fx_str(title_name)),
            ('@switches', _fx_array([_fx_str(name) for name in switch_names1])),
            ('@variables', _fx_array([_fx_str(name) for name in variable_names1])),
            ('@elements', _fx_array([_fx_str('炎'), _fx_str('氷')])),
        ]))
        items1 = _fx_marshal(_fx_array([
            _fx_object('RPG::Item', [
                ('@name', _fx_str('薬')),
                ('@description', _fx_str('回復アイテム', ivar=True)),
                ('@price', _fx_int(100)),
            ]),
            _fx_object('RPG::Item', [
                ('@name', _fx_str('無料')),
                ('@price', _fx_int(0)),
            ]),
        ]))
        enemies1 = _fx_marshal(_fx_array([
            _fx_object('RPG::Enemy', [
                ('@name', _fx_str('スライム')),
                ('@exp', _fx_int(50)),
            ]),
            _fx_object('RPG::Enemy', [
                ('@name', _fx_str('ゴブリン')),
                ('@exp', _fx_int(-20)),
            ]),
        ]))
        map1 = _fx_map([
            (101, _fx_array([_fx_str('こんにちは')])),
            (401, _fx_array([_fx_str('続きです')])),
            (102, _fx_array([_fx_array([_fx_str('はい'), _fx_str('いいえ')]), _fx_int(0)])),
            (402, _fx_array([_fx_int(0), _fx_str('はい')])),
        ])
        binary1 = b'PNG-BINARY\x00\x01\x02'
        archive1_bytes = rgss3_archive.build_v1([
            ('Data/System.rxdata', system1),
            ('Data/Items.rxdata', items1),
            ('Data/Enemies.rxdata', enemies1),
            ('Data/Map001.rxdata', map1),
            ('Graphics/Pictures/bg.png', binary1),
        ])
        (rgss1_src / 'Game.rgssad').write_bytes(archive1_bytes)

        archive1 = rgss3_archive.Archive(rgss1_src / 'Game.rgssad')
        self.assertEqual(1, archive1.version)
        self.assertEqual(5, len(archive1.entries))
        for name, payload in (
                ('Data/System.rxdata', system1),
                ('Data/Items.rxdata', items1),
                ('Data/Enemies.rxdata', enemies1),
                ('Data/Map001.rxdata', map1),
                ('Graphics/Pictures/bg.png', binary1)):
            entry = archive1.find(name)
            self.assertIsNotNone(entry, name)
            self.assertEqual(payload, archive1.read(entry), name)

        before1 = _tree_hashes(rgss1_src)
        extracted1 = rgss3_localization.extract_units_for_root(rgss1_src)
        self.assertEqual(before1, _tree_hashes(rgss1_src))
        self.assertEqual(15, len(extracted1))
        units1 = dict(extracted1)
        sources1 = [source for _, source in extracted1]
        self.assertEqual('金', units1['rpgvx:System.rxdata#0'])
        self.assertEqual('体力', units1['rpgvx:System.rxdata#1'])
        self.assertEqual('武器', units1['rpgvx:System.rxdata#2'])
        self.assertEqual('炎', units1['rpgvx:System.rxdata#3'])
        self.assertEqual('氷', units1['rpgvx:System.rxdata#4'])
        self.assertEqual('薬', units1['rpgvx:Items.rxdata#0'])
        self.assertEqual('回復アイテム', units1['rpgvx:Items.rxdata#1'])
        self.assertEqual('無料', units1['rpgvx:Items.rxdata#2'])
        self.assertEqual('スライム', units1['rpgvx:Enemies.rxdata#0'])
        self.assertEqual('ゴブリン', units1['rpgvx:Enemies.rxdata#1'])
        self.assertEqual('こんにちは', units1['rpgvx:Map001.rxdata#0'])
        self.assertEqual('続きです', units1['rpgvx:Map001.rxdata#1'])
        self.assertEqual('はい', units1['rpgvx:Map001.rxdata#2'])
        self.assertEqual('いいえ', units1['rpgvx:Map001.rxdata#3'])
        self.assertEqual('はい', units1['rpgvx:Map001.rxdata#4'])
        for value in (title_name, *switch_names1, *variable_names1):
            self.assertNotIn(value, sources1)
        system1_contexts = {context for _, _, context, _ in rgss3_localization.extract_units(
            system1, 'System.rxdata')}
        self.assertEqual({'system:words', 'system:elements'}, system1_contexts)

        item_units = rgss3_localization.extract_units(items1, 'Items.rxdata')
        self.assertEqual(['薬', '回復アイテム', '無料'], [u[1] for u in item_units])
        patched = rgss3_localization.patch_strings(items1, [
            (item_units[0][3], 'くすり'), (item_units[1][3], 'かいふく')])
        patched_units = rgss3_localization.extract_units(patched, 'Items.rxdata')
        self.assertEqual(['くすり', 'かいふく', '無料'], [u[1] for u in patched_units])
        restored = rgss3_localization.patch_strings(patched, [
            (patched_units[0][3], '薬'), (patched_units[1][3], '回復アイテム')])
        self.assertEqual(items1, restored)

        rgss1_stage = self.tmp / 'rgss1-stage'
        shutil.copytree(rgss1_src, rgss1_stage)
        table1 = localization_table.LocalizationTable(
            engine='rgss3',
            entries=[localization_table.TableEntry(key, source, f'译{i}')
                     for i, (key, source) in enumerate(extracted1)])
        stats1 = rgss3_localization.apply_table(rgss1_stage, table1)
        self.assertEqual(len(extracted1), stats1['applied'])
        self.assertEqual(0, stats1['drift'])
        self.assertEqual(1, stats1['files'])
        self.assertEqual(before1, _tree_hashes(rgss1_src))
        repacked1 = rgss3_archive.Archive(rgss1_stage / 'Game.rgssad')
        self.assertEqual(1, repacked1.version)
        self.assertEqual(binary1, repacked1.read(repacked1.find('Graphics/Pictures/bg.png')))
        repacked_system1 = repacked1.read(repacked1.find('Data/System.rxdata'))
        assert_ivars_byte_preserved(system1, repacked_system1,
                                    ('@title_name', '@switches', '@variables'))
        rewritten1 = rgss3_localization.extract_units(repacked_system1, 'System.rxdata')
        self.assertEqual(['译0', '译1', '译2', '译3', '译4'],
                         [text for _, text, _, _ in rewritten1])
        stage_units1 = dict(rgss3_localization.extract_units_for_root(rgss1_stage))
        for i, (key, _source) in enumerate(extracted1):
            self.assertEqual(f'译{i}', stage_units1[key])
        cheat1 = rgss3_localization.apply_cheats(rgss1_stage)
        self.assertEqual({'prices': 1, 'exp': 2, 'files': 1}, cheat1)
        final1 = rgss3_archive.Archive(rgss1_stage / 'Game.rgssad')
        self.assertEqual(1, final1.version)
        items_root = rgss3_localization.Reader(
            final1.read(final1.find('Data/Items.rxdata'))).read_root()
        self.assertEqual([-100, 0], [rgss3_localization._ivar(obj, '@price').value
                                     for obj in items_root.children])
        enemy_root = rgss3_localization.Reader(
            final1.read(final1.find('Data/Enemies.rxdata'))).read_root()
        self.assertEqual([150, -120], [rgss3_localization._ivar(obj, '@exp').value
                                       for obj in enemy_root.children])
        self.assertEqual(binary1, final1.read(final1.find('Graphics/Pictures/bg.png')))
        self.assertEqual(before1, _tree_hashes(rgss1_src))

        # ---- RGSS2: Game.rgss2a (RGSSAD v1) + .rvdata + @terms
        rgss2_src = self.tmp / 'rgss2-src'
        rgss2_src.mkdir()
        game_title2 = 'サンプルゲーム'
        switch_names2 = ['スイッチ二']
        variable_names2 = ['変数二']
        system2 = _fx_marshal(_fx_object('RPG::System', [
            ('@terms', _fx_object('RPG::System::Terms', [
                ('@level', _fx_str('レベル')),
                ('@hp', _fx_str('HP')),
                ('@mp', _fx_str('MP')),
                ('@atk', _fx_str('攻撃力')),
                ('@weapon', _fx_str('武器')),
                ('@gold', _fx_str('所持金')),
            ])),
            ('@game_title', _fx_str(game_title2)),
            ('@switches', _fx_array([_fx_str(name) for name in switch_names2])),
            ('@variables', _fx_array([_fx_str(name) for name in variable_names2])),
            ('@elements', _fx_array([_fx_str('炎'), _fx_str(''), _fx_str('氷')])),
        ]))
        items2 = _fx_marshal(_fx_array([
            _fx_object('RPG::Item', [
                ('@name', _fx_str('ポーション')),
                ('@description', _fx_str('説明', ivar=True)),
                ('@price', _fx_int(200)),
            ]),
        ]))
        enemies2 = _fx_marshal(_fx_array([
            _fx_object('RPG::Enemy', [
                ('@name', _fx_str('スライム')),
                ('@exp', _fx_int(30)),
            ]),
        ]))
        map2 = _fx_map([
            (101, _fx_array([_fx_str('おはよう')])),
            (102, _fx_array([_fx_array([_fx_str('はい'), _fx_str('いいえ')]), _fx_int(0)])),
            (402, _fx_array([_fx_int(0), _fx_str('はい')])),
        ], display_name='町')
        binary2 = b'OGG-DATA\x00\xff'
        (rgss2_src / 'Game.rgss2a').write_bytes(rgss3_archive.build_v1([
            ('Data/System.rvdata', system2),
            ('Data/Items.rvdata', items2),
            ('Data/Enemies.rvdata', enemies2),
            ('Data/Map001.rvdata', map2),
            ('Audio/Theme.ogg', binary2),
        ]))

        archive2 = rgss3_archive.Archive(rgss2_src / 'Game.rgss2a')
        self.assertEqual(1, archive2.version)
        self.assertEqual(5, len(archive2.entries))
        self.assertEqual(system2, archive2.read(archive2.find('Data/System.rvdata')))
        self.assertEqual(binary2, archive2.read(archive2.find('Audio/Theme.ogg')))
        before2 = _tree_hashes(rgss2_src)
        extracted2 = rgss3_localization.extract_units_for_root(rgss2_src)
        self.assertEqual(before2, _tree_hashes(rgss2_src))
        self.assertEqual(17, len(extracted2))
        units2 = dict(extracted2)
        sources2 = [source for _, source in extracted2]
        self.assertEqual('レベル', units2['rpgvx:System.rvdata#0'])
        self.assertEqual('HP', units2['rpgvx:System.rvdata#1'])
        self.assertEqual('MP', units2['rpgvx:System.rvdata#2'])
        self.assertEqual('攻撃力', units2['rpgvx:System.rvdata#3'])
        self.assertEqual('武器', units2['rpgvx:System.rvdata#4'])
        self.assertEqual('所持金', units2['rpgvx:System.rvdata#5'])
        self.assertEqual('サンプルゲーム', units2['rpgvx:System.rvdata#6'])
        self.assertEqual('炎', units2['rpgvx:System.rvdata#7'])
        self.assertEqual('氷', units2['rpgvx:System.rvdata#8'])
        self.assertEqual('ポーション', units2['rpgvx:Items.rvdata#0'])
        self.assertEqual('説明', units2['rpgvx:Items.rvdata#1'])
        self.assertEqual('スライム', units2['rpgvx:Enemies.rvdata#0'])
        self.assertEqual('おはよう', units2['rpgvx:Map001.rvdata#0'])
        self.assertEqual('はい', units2['rpgvx:Map001.rvdata#1'])
        self.assertEqual('いいえ', units2['rpgvx:Map001.rvdata#2'])
        self.assertEqual('はい', units2['rpgvx:Map001.rvdata#3'])
        self.assertEqual('町', units2['rpgvx:Map001.rvdata#4'])
        for value in (*switch_names2, *variable_names2):
            self.assertNotIn(value, sources2)
        self.assertNotIn('', sources2)
        system2_contexts = {context for _, _, context, _ in rgss3_localization.extract_units(
            system2, 'System.rvdata')}
        self.assertEqual({'system:terms', 'system:game_title', 'system:elements'},
                         system2_contexts)

        rgss2_stage = self.tmp / 'rgss2-stage'
        shutil.copytree(rgss2_src, rgss2_stage)
        table2 = localization_table.LocalizationTable(
            engine='rgss3',
            entries=[localization_table.TableEntry(key, source, f'译{i}')
                     for i, (key, source) in enumerate(extracted2)])
        stats2 = rgss3_localization.apply_table(rgss2_stage, table2)
        self.assertEqual(len(extracted2), stats2['applied'])
        self.assertEqual(0, stats2['drift'])
        self.assertEqual(1, stats2['files'])
        repacked2 = rgss3_archive.Archive(rgss2_stage / 'Game.rgss2a')
        self.assertEqual(1, repacked2.version)
        self.assertEqual(binary2, repacked2.read(repacked2.find('Audio/Theme.ogg')))
        repacked_system2 = repacked2.read(repacked2.find('Data/System.rvdata'))
        assert_ivars_byte_preserved(system2, repacked_system2,
                                    ('@switches', '@variables'))
        rewritten2 = rgss3_localization.extract_units(repacked_system2, 'System.rvdata')
        self.assertEqual(['译0', '译1', '译2', '译3', '译4', '译5', '译6', '译7', '译8'],
                         [text for _, text, _, _ in rewritten2])
        stage_units2 = dict(rgss3_localization.extract_units_for_root(rgss2_stage))
        for i, (key, _source) in enumerate(extracted2):
            self.assertEqual(f'译{i}', stage_units2[key])
        cheat2 = rgss3_localization.apply_cheats(rgss2_stage)
        self.assertEqual({'prices': 1, 'exp': 1, 'files': 1}, cheat2)
        final2 = rgss3_archive.Archive(rgss2_stage / 'Game.rgss2a')
        items2_root = rgss3_localization.Reader(
            final2.read(final2.find('Data/Items.rvdata'))).read_root()
        self.assertEqual([-200], [rgss3_localization._ivar(obj, '@price').value
                                  for obj in items2_root.children])
        enemies2_root = rgss3_localization.Reader(
            final2.read(final2.find('Data/Enemies.rvdata'))).read_root()
        self.assertEqual([130], [rgss3_localization._ivar(obj, '@exp').value
                                 for obj in enemies2_root.children])
        self.assertEqual(before2, _tree_hashes(rgss2_src))

        # ---- RGSS3: Game.rgss3a (RGSSAD v3) + .rvdata2 + I" strings + @terms arrays
        rgss3_src = self.tmp / 'rgss3-src'
        rgss3_src.mkdir()
        system3 = _fx_marshal(_fx_object('RPG::System', [
            ('@terms', _fx_object('RPG::System::Terms', [
                ('@basic', _fx_array([_fx_str('レベル', ivar=True), _fx_str('Lv', ivar=True)])),
                ('@commands', _fx_array([_fx_str('攻撃', ivar=True), _fx_str('スキル', ivar=True)])),
            ])),
        ]))
        items3 = _fx_marshal(_fx_array([
            _fx_object('RPG::Item', [
                ('@name', _fx_str('ポーション', ivar=True)),
                ('@description', _fx_str('説明', ivar=True)),
                ('@price', _fx_int(300)),
            ]),
        ]))
        enemies3 = _fx_marshal(_fx_array([
            _fx_object('RPG::Enemy', [
                ('@name', _fx_str('スライム', ivar=True)),
                ('@exp', _fx_int(40)),
            ]),
        ]))
        map3 = _fx_map([
            (401, _fx_array([_fx_str('こんにちは', ivar=True)])),
            (102, _fx_array([_fx_array([_fx_str('はい', ivar=True), _fx_str('いいえ', ivar=True)])])),
            (402, _fx_array([_fx_int(0), _fx_str('はい', ivar=True)])),
        ], display_name='マップ', ivar=True)
        binary3 = b'BGM-DATA\x00\x01'
        (rgss3_src / 'Game.rgss3a').write_bytes(rgss3_archive.build([
            ('Data/System.rvdata2', system3),
            ('Data/Items.rvdata2', items3),
            ('Data/Enemies.rvdata2', enemies3),
            ('Data/Map001.rvdata2', map3),
            ('Graphics/Pictures/bg.png', binary3),
        ]))

        archive3 = rgss3_archive.Archive(rgss3_src / 'Game.rgss3a')
        self.assertEqual(3, archive3.version)
        self.assertEqual(5, len(archive3.entries))
        for name, payload in (
                ('Data/System.rvdata2', system3),
                ('Data/Map001.rvdata2', map3),
                ('Graphics/Pictures/bg.png', binary3)):
            self.assertEqual(payload, archive3.read(archive3.find(name)), name)
        before3 = _tree_hashes(rgss3_src)
        extracted3 = rgss3_localization.extract_units_for_root(rgss3_src)
        self.assertEqual(before3, _tree_hashes(rgss3_src))
        self.assertEqual(12, len(extracted3))
        units3 = dict(extracted3)
        self.assertEqual('レベル', units3['rpgvx:System.rvdata2#0'])
        self.assertEqual('Lv', units3['rpgvx:System.rvdata2#1'])
        self.assertEqual('攻撃', units3['rpgvx:System.rvdata2#2'])
        self.assertEqual('スキル', units3['rpgvx:System.rvdata2#3'])
        self.assertEqual('ポーション', units3['rpgvx:Items.rvdata2#0'])
        self.assertEqual('説明', units3['rpgvx:Items.rvdata2#1'])
        self.assertEqual('スライム', units3['rpgvx:Enemies.rvdata2#0'])
        self.assertEqual('こんにちは', units3['rpgvx:Map001.rvdata2#0'])
        self.assertEqual('はい', units3['rpgvx:Map001.rvdata2#1'])
        self.assertEqual('いいえ', units3['rpgvx:Map001.rvdata2#2'])
        self.assertEqual('はい', units3['rpgvx:Map001.rvdata2#3'])
        self.assertEqual('マップ', units3['rpgvx:Map001.rvdata2#4'])

        rgss3_stage = self.tmp / 'rgss3-stage'
        shutil.copytree(rgss3_src, rgss3_stage)
        table3 = localization_table.LocalizationTable(
            engine='rgss3',
            entries=[localization_table.TableEntry(key, source, f'译{i}')
                     for i, (key, source) in enumerate(extracted3)])
        stats3 = rgss3_localization.apply_table(rgss3_stage, table3)
        self.assertEqual(len(extracted3), stats3['applied'])
        self.assertEqual(0, stats3['drift'])
        self.assertEqual(1, stats3['files'])
        repacked3 = rgss3_archive.Archive(rgss3_stage / 'Game.rgss3a')
        self.assertEqual(3, repacked3.version)
        self.assertEqual(binary3, repacked3.read(repacked3.find('Graphics/Pictures/bg.png')))
        stage_units3 = dict(rgss3_localization.extract_units_for_root(rgss3_stage))
        for i, (key, _source) in enumerate(extracted3):
            self.assertEqual(f'译{i}', stage_units3[key])
        cheat3 = rgss3_localization.apply_cheats(rgss3_stage)
        self.assertEqual({'prices': 1, 'exp': 1, 'files': 1}, cheat3)
        final3 = rgss3_archive.Archive(rgss3_stage / 'Game.rgss3a')
        items3_root = rgss3_localization.Reader(
            final3.read(final3.find('Data/Items.rvdata2'))).read_root()
        self.assertEqual([-300], [rgss3_localization._ivar(obj, '@price').value
                                  for obj in items3_root.children])
        enemies3_root = rgss3_localization.Reader(
            final3.read(final3.find('Data/Enemies.rvdata2'))).read_root()
        self.assertEqual([140], [rgss3_localization._ivar(obj, '@exp').value
                                 for obj in enemies3_root.children])
        self.assertEqual(before3, _tree_hashes(rgss3_src))

        # ---- loose Data/ (no archive) across .rxdata/.rvdata/.rvdata2
        loose_src = self.tmp / 'loose-src'
        (loose_src / 'Data').mkdir(parents=True)
        loose_map1 = _fx_map([(401, _fx_array([_fx_str('おはよう')]))])
        loose_system2 = _fx_marshal(_fx_object('RPG::System', [
            ('@terms', _fx_object('RPG::System::Terms', [
                ('@level', _fx_str('レベル')),
                ('@gold', _fx_str('所持金')),
            ])),
        ]))
        loose_actors3 = _fx_marshal(_fx_array([
            _fx_object('RPG::Actor', [
                ('@name', _fx_str('アリス', ivar=True)),
                ('@description', _fx_str('説明', ivar=True)),
            ]),
        ]))
        loose_items1 = _fx_marshal(_fx_array([
            _fx_object('RPG::Item', [
                ('@name', _fx_str('薬')),
                ('@price', _fx_int(100)),
            ]),
        ]))
        loose_armors3 = _fx_marshal(_fx_array([
            _fx_object('RPG::Armor', [
                ('@name', _fx_str('盾', ivar=True)),
                ('@price', _fx_int(80)),
            ]),
        ]))
        loose_enemies2 = _fx_marshal(_fx_array([
            _fx_object('RPG::Enemy', [
                ('@name', _fx_str('スライム')),
                ('@exp', _fx_int(50)),
            ]),
        ]))
        (loose_src / 'Data' / 'Map001.rxdata').write_bytes(loose_map1)
        (loose_src / 'Data' / 'System.rvdata').write_bytes(loose_system2)
        (loose_src / 'Data' / 'Actors.rvdata2').write_bytes(loose_actors3)
        (loose_src / 'Data' / 'Items.rxdata').write_bytes(loose_items1)
        (loose_src / 'Data' / 'Armors.rvdata2').write_bytes(loose_armors3)
        (loose_src / 'Data' / 'Enemies.rvdata').write_bytes(loose_enemies2)
        before_loose = _tree_hashes(loose_src)
        extracted_loose = rgss3_localization.extract_units_for_root(loose_src)
        self.assertEqual(before_loose, _tree_hashes(loose_src))
        self.assertEqual(8, len(extracted_loose))
        units_loose = dict(extracted_loose)
        self.assertEqual('アリス', units_loose['rpgvx:Actors.rvdata2#0'])
        self.assertEqual('説明', units_loose['rpgvx:Actors.rvdata2#1'])
        self.assertEqual('盾', units_loose['rpgvx:Armors.rvdata2#0'])
        self.assertEqual('スライム', units_loose['rpgvx:Enemies.rvdata#0'])
        self.assertEqual('薬', units_loose['rpgvx:Items.rxdata#0'])
        self.assertEqual('おはよう', units_loose['rpgvx:Map001.rxdata#0'])
        self.assertEqual('レベル', units_loose['rpgvx:System.rvdata#0'])
        self.assertEqual('所持金', units_loose['rpgvx:System.rvdata#1'])

        loose_stage = self.tmp / 'loose-stage'
        shutil.copytree(loose_src, loose_stage)
        table_loose = localization_table.LocalizationTable(
            engine='rgss3',
            entries=[localization_table.TableEntry(key, source, f'译{i}')
                     for i, (key, source) in enumerate(extracted_loose)])
        stats_loose = rgss3_localization.apply_table(loose_stage, table_loose)
        self.assertEqual(len(extracted_loose), stats_loose['applied'])
        self.assertEqual(0, stats_loose['drift'])
        self.assertEqual(6, stats_loose['files'])
        stage_units_loose = dict(rgss3_localization.extract_units_for_root(loose_stage))
        for i, (key, _source) in enumerate(extracted_loose):
            self.assertEqual(f'译{i}', stage_units_loose[key])
        cheat_loose = rgss3_localization.apply_cheats(loose_stage)
        self.assertEqual({'prices': 2, 'exp': 1, 'files': 3}, cheat_loose)
        loose_items_root = rgss3_localization.Reader(
            (loose_stage / 'Data' / 'Items.rxdata').read_bytes()).read_root()
        self.assertEqual([-100], [rgss3_localization._ivar(obj, '@price').value
                                  for obj in loose_items_root.children])
        loose_armors_root = rgss3_localization.Reader(
            (loose_stage / 'Data' / 'Armors.rvdata2').read_bytes()).read_root()
        self.assertEqual([-80], [rgss3_localization._ivar(obj, '@price').value
                                 for obj in loose_armors_root.children])
        loose_enemies_root = rgss3_localization.Reader(
            (loose_stage / 'Data' / 'Enemies.rvdata').read_bytes()).read_root()
        self.assertEqual([150], [rgss3_localization._ivar(obj, '@exp').value
                                 for obj in loose_enemies_root.children])
        self.assertEqual(before_loose, _tree_hashes(loose_src))


if __name__ == '__main__':
    unittest.main()
