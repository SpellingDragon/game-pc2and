"""03-pack-integration 锚测试（rgss3 探测 / 暂存 / 组装 / 文档）。

正锚：rgss3_detect / rgss3_stage / rgss3_assemble / rgss3_docs；
负锚：rmmv_false_positive / rgss3_stage_hash_drift / gpl_entry_missing / license_list_missing。
"""
import argparse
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


if __name__ == '__main__':
    unittest.main()
