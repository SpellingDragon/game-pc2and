"""01-engine-fork 锚测试（双载体：Android fork + 桌面 fork）。

路径经环境变量覆盖，未配置且默认位置缺失时具名 skip（缺 baseline 不假绿）。
正锚：rgss3_fork_baseline_build / rgss3_compat_loaded / rgss3_smoke_main_loop；
负锚：ndk_version_mismatch / volume_stub_returns_zero / clt_missing_ibtool。

04.2 追加：RGSS1/2/3 探测暂存（归档与散装 Data/+Graphics/）、mkxp.json
rgssVersion、适配器注册、Studio 选项与 pipeline_state 断点续跑。
"""
import argparse
import contextlib
import hashlib
import importlib.util
import io
import json
import os
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / 'skills' / 'pc2android' / 'scripts'
if str(SCRIPTS) not in sys.path:
    sys.path.insert(0, str(SCRIPTS))
_SPEC = importlib.util.spec_from_file_location(
    'pc2android_rgss3_engine', SCRIPTS / 'pc2android.py')
pc2android = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(pc2android)
import localization_adapters  # noqa: E402
import pipeline_state  # noqa: E402
import rgss3_archive  # noqa: E402
import rgss3_localization  # noqa: E402

ANDROID_FORK = Path(os.environ.get(
    "RGSS3_FORK_ROOT", Path.home() / "Documents/codes/mkxp-z-android-reworked"))
DESKTOP_FORK = Path(os.environ.get(
    "RGSS3_DESKTOP_FORK_ROOT", Path.home() / "Documents/codes/mkxp-z"))

NDK_PIN = "25.2.9519653"


def read_text(path):
    return path.read_text(encoding="utf-8", errors="replace")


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


RGSS_FIXTURE_SPECS = {
    'rgss1': {
        'version': 1,
        'archive': 'Game.rgssad',
        'scripts': 'Data/Scripts.rxdata',
        'suffix': '.rxdata',
        'library': 'RGSS104E.dll',
        'ini_scripts': r'Data\Scripts.rxdata',
        'public': None,
    },
    'rgss2': {
        'version': 2,
        'archive': 'Game.rgss2a',
        'scripts': 'Data/Scripts.rvdata',
        'suffix': '.rvdata',
        'library': 'RGSS202E.dll',
        'ini_scripts': r'Data\Scripts.rvdata',
        'public': 'PublicData.rvdata',
    },
    'rgss3': {
        'version': 3,
        'archive': 'Game.rgss3a',
        'scripts': 'Data/Scripts.rvdata2',
        'suffix': '.rvdata2',
        'library': 'RGSS301.dll',
        'ini_scripts': r'Data\Scripts.rvdata2',
        'public': 'PublicData.rvdata2',
    },
}


def _system_bytes(engine, suffix):
    if engine == 'rgss1':
        return _fx_marshal(_fx_object('RPG::System', [
            ('@words', _fx_object('RPG::System::Words', [
                ('@gold', _fx_str('金')),
                ('@hp', _fx_str('体力')),
            ])),
            ('@elements', _fx_array([_fx_str('炎'), _fx_str('氷')])),
        ]))
    if engine == 'rgss2':
        return _fx_marshal(_fx_object('RPG::System', [
            ('@terms', _fx_object('RPG::System::Terms', [
                ('@level', _fx_str('レベル')),
                ('@gold', _fx_str('所持金')),
            ])),
            ('@elements', _fx_array([_fx_str('炎'), _fx_str('')])),
        ]))
    return _fx_marshal(_fx_object('RPG::System', [
        ('@terms', _fx_object('RPG::System::Terms', [
            ('@basic', _fx_array([_fx_str('レベル', ivar=True), _fx_str('Lv', ivar=True)])),
        ])),
    ]))


def _data_entries(engine):
    spec = RGSS_FIXTURE_SPECS[engine]
    suffix = spec['suffix']
    ivar = engine == 'rgss3'
    items = _fx_marshal(_fx_array([
        _fx_object('RPG::Item', [
            ('@name', _fx_str('薬', ivar=ivar)),
            ('@description', _fx_str('説明', ivar=ivar)),
            ('@price', _fx_int(100)),
        ]),
    ]))
    enemies = _fx_marshal(_fx_array([
        _fx_object('RPG::Enemy', [
            ('@name', _fx_str('スライム', ivar=ivar)),
            ('@exp', _fx_int(50)),
        ]),
    ]))
    map_data = _fx_map([
        (401, _fx_array([_fx_str('こんにちは', ivar=ivar)])),
    ], display_name='町' if engine != 'rgss1' else None, ivar=ivar)
    return {
        f'Data/Scripts{suffix}': _fx_marshal(_fx_array([])),
        f'Data/System{suffix}': _system_bytes(engine, suffix),
        f'Data/Items{suffix}': items,
        f'Data/Enemies{suffix}': enemies,
        f'Data/Map001{suffix}': map_data,
        'Graphics/Pictures/bg.png': b'PNG-BG\x00\x01',
    }


def make_rgss_project(root, engine, layout='archive'):
    spec = RGSS_FIXTURE_SPECS[engine]
    root.mkdir(parents=True, exist_ok=True)
    ini = (f'[Game]\r\nLibrary=System\\{spec["library"]}\r\n'
           f'Scripts={spec["ini_scripts"]}\r\nTitle=サンプル {engine}\r\n')
    (root / 'Game.ini').write_bytes(ini.encode('cp932'))
    entries = _data_entries(engine)
    if layout == 'archive':
        if engine == 'rgss3':
            payload = rgss3_archive.build(list(entries.items()))
        else:
            payload = rgss3_archive.build_v1(list(entries.items()))
        (root / spec['archive']).write_bytes(payload)
        if spec['public']:
            (root / spec['public']).write_bytes(b'PUBLIC-DATA')
    else:
        for name, data in entries.items():
            target = root / name
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(data)
    (root / 'Audio' / 'BGM').mkdir(parents=True, exist_ok=True)
    (root / 'Audio' / 'BGM' / 'theme.ogg').write_bytes(b'OGG-DATA')
    (root / 'Fonts').mkdir(parents=True, exist_ok=True)
    (root / 'Fonts' / 'VL-PGothic-Regular.ttf').write_bytes(b'TTF-DATA')
    return root


def tree_hashes(root):
    return {str(path.relative_to(root)): hashlib.sha256(path.read_bytes()).hexdigest()
            for path in sorted(Path(root).rglob('*')) if path.is_file()}


def _archive_item_price(archive_path, suffix):
    archive = rgss3_archive.Archive(archive_path)
    entry = archive.find(f'Data/Items{suffix}')
    root = rgss3_localization.Reader(archive.read(entry)).read_root()
    return rgss3_localization._ivar(root.children[0], '@price').value


class TestRgss3Engine(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix='p2a-rgss3-engine-')).resolve()
        self.addCleanup(shutil.rmtree, self.tmp, True)

    def _require(self, path, label):
        if not path.exists():
            self.skipTest(f"具名 skip：{label} 不在本机（{path}；可用 RGSS3_FORK_ROOT / "
                          f"RGSS3_DESKTOP_FORK_ROOT 指向）")
        return path

    # ---------------------------------------------------------------- C1

    @staticmethod
    def ndk_ok(version, pin=NDK_PIN):
        return version == pin

    def test_rgss3_fork_baseline_build(self):
        """正锚：fork 基线 pin（NDK 25.2.9519653/minSdk 19）与 arm64 构建产物在场。"""
        root = self._require(ANDROID_FORK, "Android fork 仓")
        deps = json.loads(read_text(root / "deps.json"))
        self.assertTrue(self.ndk_ok(deps["android"]["ndk"]["version"]),
                        "fork pin 漂移：deps.json ndk 须为 " + NDK_PIN)
        self.assertEqual(19, deps["android"]["minSdk"])
        apk = self._require(root / "dist" / "mkxp-z-0.3.0-arm64-v8a-release.apk",
                            "fork 构建产物（宿主直构或 tools/build-android.sh）")
        self.assertGreater(apk.stat().st_size, 10 * 1024 * 1024, "arm64 APK 异常小")

    def test_ndk_version_mismatch(self):
        """负锚：NDK 30 必须被判定不符（spec C1 Scenario）。"""
        self.assertFalse(self.ndk_ok("30.0.15729638"),
                         "负例失守：NDK 30 竟与基线 pin 相容")
        self.assertTrue(self.ndk_ok(NDK_PIN))

    # ---------------------------------------------------------------- C2

    @staticmethod
    def volume_is_silent_trap(text):
        """旧 stub 形态：缺 GetPrivateProfileInt，或 Write 恒返回 1（spec C2）。"""
        stub_write = 'when "WritePrivateProfileString", "WritePrivateProfileStringA" then 1'
        return ("GetPrivateProfileInt" not in text) or (stub_write in text)

    def test_rgss3_compat_loaded(self):
        """正锚：win32api.rb 载入路径完整（GetPrivateProfileInt + 落盘写 + 预加载集成）。"""
        root = self._require(ANDROID_FORK, "Android fork 仓")
        patch = self._require(root / "app/src/main/assets/patches/win32api.rb",
                              "assets/patches/win32api.rb")
        text = read_text(patch)
        self.assertIn("GetPrivateProfileInt", text)
        self.assertIn("WritePrivateProfileString", text)
        self.assertIn("ini_write", text)
        self.assertFalse(self.volume_is_silent_trap(text), "正锚失守：静音陷阱形态仍在")
        main_activity = read_text(root / "app/src/main/java/com/hatkid/mkxpz/MainActivity.java")
        self.assertIn('"patches/win32api.rb"', main_activity,
                      "预加载集成点缺失：MainActivity 未提取 win32api.rb")
        config_cpp = read_text(root / "app/jni/mkxp-z/src/config.cpp")
        self.assertIn('CONF_FILE "mkxp.json"', config_cpp)
        self.assertIn("--conf=", config_cpp,
                      "launcher conf 合并缺失：游戏目录 mkxp.json（字体等）将不生效")

    def test_volume_stub_returns_zero(self):
        """负锚：旧 stub（Write 恒 1 / 无 GetPrivateProfileInt）必须被判静音陷阱。"""
        legacy = 'when "WritePrivateProfileString", "WritePrivateProfileStringA" then 1'
        self.assertTrue(self.volume_is_silent_trap(legacy),
                        "负例失守：旧 stub 未被检出")
        no_int = "\n".join(line for line in legacy.splitlines())
        self.assertTrue(self.volume_is_silent_trap("class Win32API\nend\n"),
                        "负例失守：缺 GetPrivateProfileInt 未被检出")

    # ---------------------------------------------------------------- C3

    def test_rgss3_smoke_main_loop(self):
        """正锚：桌面 fork 预加载（load_data/save_data 物理回退）与 RGSS3 冒烟日志标志。"""
        root = self._require(DESKTOP_FORK, "桌面 fork 仓")
        compat = self._require(root / "scripts/preload/rgss3_compat.rb",
                               "scripts/preload/rgss3_compat.rb")
        text = read_text(compat)
        self.assertIn("load_data", text)
        self.assertIn("save_data", text)
        main_cpp = read_text(root / "src/main.cpp")
        self.assertIn("RGSS version %d", main_cpp,
                      "冒烟日志标志缺失：无法判定「脚本加载到主循环」")

    def test_clt_missing_ibtool(self):
        """负锚：CLT-only 主机路径（cp 代替 ibtool）在位，旧强制 ibtool 路径不回头。"""
        root = self._require(DESKTOP_FORK, "桌面 fork 仓")
        meson = self._require(root / "macos/views/meson.build", "macos/views/meson.build")
        text = read_text(meson)
        self.assertIn("CommandLineTools", text)
        self.assertIn("find_program('cp')", text,
                      "CLT 兼容补丁缺失：nib 生成可能回头依赖完整 Xcode")
        self.assertNotIn("find_program('ibtool', required: true)", text)

    # ---------------------------------------------------------------- 04.2

    def _make_fake_fork(self):
        fork = self.tmp / 'fake-fork'
        (fork / 'app' / 'src' / 'main' / 'assets').mkdir(parents=True)
        (fork / 'deps.json').write_text('{}', encoding='utf-8')
        (fork / 'LICENSE').write_text('GPL-3.0 text\n', encoding='utf-8')
        gradlew = fork / 'gradlew'
        gradlew.write_text(
            '#!/bin/sh\n'
            'mkdir -p app/build/outputs/apk/release\n'
            'printf "APK" > app/build/outputs/apk/release/preset-arm64-v8a-release.apk\n',
            encoding='utf-8')
        gradlew.chmod(0o755)
        return fork

    def _pipeline_args(self, game, out, engine, fork, *, cheat=False, fresh=False):
        sdk = self.tmp / 'sdk'
        java_home = self.tmp / 'java-home'
        sdk.mkdir(exist_ok=True)
        java_home.mkdir(exist_ok=True)
        return argparse.Namespace(
            source=game, out=out, name='Sample', application_id=None,
            engine=engine, dry_run=False, keep_work=True, fresh=fresh, cheat=cheat,
            localization_source='none', target_language='zh-Hans',
            rgss3_fork=fork, rgss3_abi='arm64-v8a', sdk=sdk, java_home=java_home,
        )

    @staticmethod
    def _run_pipeline(args):
        stream = io.StringIO()
        with contextlib.redirect_stdout(stream), contextlib.redirect_stderr(io.StringIO()):
            pc2android.run_rgss3_pipeline(args)
        return stream.getvalue()

    def test_detect_and_stage_rgss1_rgss2_rgss3_and_resume(self):
        """正锚：RGSS1/2/3 探测暂存、mkxp rgssVersion、适配器与断点续跑。"""
        fork = self._make_fake_fork()
        for engine, spec in RGSS_FIXTURE_SPECS.items():
            version = spec['version']
            archive_name = spec['archive']
            suffix = spec['suffix']
            for layout in ('archive', 'loose'):
                game = make_rgss_project(self.tmp / f'{engine}-{layout}', engine, layout)
                before = tree_hashes(game)
                self.assertEqual(engine, pc2android.detect_engine(game),
                                 f'{engine} {layout} detection')
                self.assertEqual(game.resolve(), pc2android.rgss_root(game, engine).resolve())
                stage = self.tmp / f'{engine}-{layout}-stage'
                manifest = pc2android.rgss3_stage(game, stage, engine)
                self.assertIn('Game.ini', manifest)
                if layout == 'archive':
                    self.assertIn(archive_name, manifest)
                    self.assertIn('Audio/BGM/theme.ogg', manifest)
                else:
                    self.assertIn(f'Data/Scripts{suffix}', manifest)
                    self.assertIn(f'Data/Map001{suffix}', manifest)
                    self.assertIn('Graphics/Pictures/bg.png', manifest)
                    self.assertFalse((stage / archive_name).exists())
                pc2android.rgss3_write_game_config(stage, version)
                config = json.loads((stage / 'mkxp.json').read_text(encoding='utf-8'))
                self.assertEqual(version, config['rgssVersion'], f'{engine} {layout} mkxp')
                adapter = localization_adapters.adapter_for(engine)
                self.assertIsNotNone(adapter, engine)
                self.assertEqual(engine, adapter.name)
                self.assertTrue(adapter.can_extract, engine)
                self.assertTrue(callable(adapter.apply))
                self.assertTrue(callable(adapter.post_apply))
                table = adapter.extract(game)
                self.assertEqual(engine, table.engine)
                self.assertTrue(table.entries, f'{engine} {layout} extracted text')
                applied = self.tmp / f'{engine}-{layout}-applied'
                shutil.copytree(game, applied)
                for entry in table.entries:
                    entry.target = '译'
                stats = adapter.apply(applied, table)
                self.assertEqual(len(table.entries), stats['applied'], f'{engine} {layout}')
                self.assertEqual(0, stats['drift'], f'{engine} {layout}')
                replaced = dict(rgss3_localization.extract_units_for_root(applied))
                self.assertEqual(len(table.entries), len(replaced), f'{engine} {layout}')
                self.assertEqual({'译'}, set(replaced.values()), f'{engine} {layout}')
                payload = pc2android.studio_inspect(game)
                self.assertEqual(1, payload['contract'])
                self.assertEqual(engine, payload['engine'])
                option_ids = [option['id'] for option in payload['options']]
                for option_id in ('cheat', 'localization', 'target_lang'):
                    self.assertIn(option_id, option_ids, f'{engine} {layout}')
                self.assertEqual(layout == 'archive', payload['rgss3']['archive'])
                self.assertEqual('cp932', payload['rgss3']['iniEncoding'])
                self.assertEqual(before, tree_hashes(game),
                                 f'{engine} {layout} source mutated by read/stage/inspect')

            pipeline_game = make_rgss_project(
                self.tmp / f'{engine}-pipeline-game', engine, 'archive')
            source_before = tree_hashes(pipeline_game)
            out = self.tmp / f'{engine}-pipeline-out'
            log1 = self._run_pipeline(self._pipeline_args(pipeline_game, out, engine, fork))
            state_path = out / pipeline_state.STATE_NAME
            self.assertTrue(state_path.is_file(), engine)
            doc = json.loads(state_path.read_text(encoding='utf-8'))
            self.assertEqual(1, doc['schema'])
            self.assertEqual(str(pipeline_game.resolve()), doc['source'])
            self.assertEqual(['stage', 'localize', 'build'],
                             [stage_rec['name'] for stage_rec in doc['stages']])
            for stage_rec in doc['stages']:
                self.assertEqual(doc['options'], stage_rec['fingerprint'])
            apk = out / f'Sample-Rgss{version}.apk'
            self.assertTrue(apk.is_file(), engine)
            mkxp = json.loads(
                (out / '.rgss3-work' / 'assets' / 'game' / 'mkxp.json')
                .read_text(encoding='utf-8'))
            self.assertEqual(version, mkxp['rgssVersion'])
            self.assertEqual(source_before, tree_hashes(pipeline_game), engine)
            sentinel = out / '.rgss3-work' / 'stage' / '.resume-sentinel'
            sentinel.write_text('keep', encoding='utf-8')

            log2 = self._run_pipeline(self._pipeline_args(pipeline_game, out, engine, fork))
            for stage_name in ('stage', 'localize', 'build'):
                self.assertIn(f'[checkpoint] {stage_name}:', log2, engine)
            self.assertTrue(sentinel.is_file(), f'{engine} stage reran on resume')

            log3 = self._run_pipeline(self._pipeline_args(
                pipeline_game, out, engine, fork, cheat=True))
            self.assertNotIn('[checkpoint]', log3, engine)
            self.assertFalse(sentinel.exists(), engine)
            doc3 = json.loads(state_path.read_text(encoding='utf-8'))
            self.assertNotEqual(doc['options'], doc3['options'])
            staged_archive = out / '.rgss3-work' / 'assets' / 'game' / archive_name
            self.assertEqual(-100, _archive_item_price(staged_archive, suffix), engine)
            self.assertEqual(source_before, tree_hashes(pipeline_game), engine)

            sentinel.write_text('keep', encoding='utf-8')
            with open(pipeline_game / 'Game.ini', 'ab') as handle:
                handle.write(b'\r\n')
            mutated = tree_hashes(pipeline_game)
            log4 = self._run_pipeline(self._pipeline_args(
                pipeline_game, out, engine, fork, cheat=True))
            self.assertNotIn('[checkpoint]', log4, engine)
            self.assertFalse(sentinel.exists(), engine)
            self.assertEqual(mutated, tree_hashes(pipeline_game), engine)

            sentinel.write_text('keep', encoding='utf-8')
            log5 = self._run_pipeline(self._pipeline_args(
                pipeline_game, out, engine, fork, cheat=True, fresh=True))
            self.assertNotIn('[checkpoint]', log5, engine)
            self.assertFalse(sentinel.exists(), engine)
            self.assertTrue(state_path.is_file(), engine)
            self.assertEqual(mutated, tree_hashes(pipeline_game), engine)

    def test_rgss_rejects_missing_scripts_and_archive(self):
        """负锚：残缺 RGSS 目录探测为非 RGSS；显式引擎走暂存/管线具名报错。"""
        incomplete = {
            'rgss1': 'RGSS104E.dll',
            'rgss2': 'RGSS202E.dll',
            'rgss3': 'RGSS301.dll',
        }
        for engine, library in incomplete.items():
            root = self.tmp / f'incomplete-{engine}'
            (root / 'Data').mkdir(parents=True)
            (root / 'Game.ini').write_bytes(
                (f'[Game]\r\nLibrary=System\\{library}\r\n').encode('cp932'))
            self.assertNotIn(pc2android.detect_engine(root),
                             ('rgss1', 'rgss2', 'rgss3'), engine)
            self.assertIsNone(pc2android.rgss_root(root, engine), engine)
            stage = self.tmp / f'incomplete-{engine}-stage'
            with self.assertRaises(RuntimeError) as caught:
                pc2android.rgss3_stage(root, stage, engine)
            self.assertIn('rgss_incomplete_project', str(caught.exception), engine)
            self.assertFalse((stage / 'mkxp.json').exists(), engine)
            out = self.tmp / f'incomplete-{engine}-out'
            args = self._pipeline_args(root, out, engine, self.tmp / 'unused-fork')
            with self.assertRaises(RuntimeError) as caught:
                self._run_pipeline(args)
            self.assertIn('rgss_incomplete_project', str(caught.exception), engine)
            if out.exists():
                self.assertEqual([], list(out.rglob('mkxp.json')), engine)
                self.assertEqual([], list(out.rglob('*.apk')), engine)
            self.assertFalse((out / pipeline_state.STATE_NAME).exists(), engine)

        empty = self.tmp / 'incomplete-empty'
        empty.mkdir()
        self.assertEqual('unknown', pc2android.detect_engine(empty))
        args = self._pipeline_args(empty, self.tmp / 'empty-out', 'auto', self.tmp / 'unused-fork')
        with self.assertRaises(RuntimeError) as caught:
            self._run_pipeline(args)
        self.assertIn('rgss_incomplete_project', str(caught.exception))

        archive_game = make_rgss_project(self.tmp / 'mismatch', 'rgss3', 'archive')
        with self.assertRaises(RuntimeError) as caught:
            pc2android.rgss3_stage(archive_game, self.tmp / 'mismatch-stage', 'rgss1')
        self.assertIn('rgss_incomplete_project', str(caught.exception))


if __name__ == "__main__":
    unittest.main()
