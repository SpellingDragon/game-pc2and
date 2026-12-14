"""Tests for CrySirror automatic input-profile detection, overrides, and host wiring."""
import inspect
import io
import json
import re
import shutil
import sys
import tempfile
import types
import unittest
import zipfile
from contextlib import redirect_stdout
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / 'skills/pc2android/scripts'
if str(SCRIPTS) not in sys.path:
    sys.path.insert(0, str(SCRIPTS))

import crysirror_pad  # noqa: E402
import pc2android  # noqa: E402
import pipeline_state  # noqa: E402


def _make_qlie(root: Path):
    (root / 'GameData').mkdir(parents=True, exist_ok=True)
    (root / 'GameData/data0.pack').write_bytes(b'FilePackVer3.0\x00\x00')
    (root / 'Game.exe').write_bytes(b'MZ' + b'\x00' * 64)


def _make_srpgstudio(root: Path):
    (root / 'data.dts').write_bytes(b'SDTS\x00\x00\x00\x00')
    (root / 'runtime.rts').write_bytes(b'SRTS\x00\x00\x00\x00')


def _make_bishop(root: Path):
    (root / 'data').mkdir(parents=True, exist_ok=True)
    (root / 'bsxx.ini').write_text('[system]\n', encoding='utf-8')
    (root / 'data/bsxx.bsa').write_bytes(b'BSArc\x00')


def _make_kirikiri(root: Path):
    (root / 'data.xp3').write_bytes(b'XP3\r\n \n\x1a\x8b\x67\x01')
    (root / 'Game.exe').write_bytes(b'MZ' + b'\x00' * 64)


def _make_aoi(root: Path):
    (root / 'AGS.dll').write_bytes(b'MZ\x00\x00')
    (root / 'ev.vfs').write_bytes(b'VF\x00\x00')


def _make_pasture(root: Path):
    (root / 'system').mkdir(parents=True, exist_ok=True)
    (root / 'pic').mkdir(parents=True, exist_ok=True)
    (root / 'system/system.dat').write_bytes(b'\x00' * 16)
    (root / 'pic/title.tad').write_bytes(b'\x00' * 16)


def _make_artemis(root: Path):
    (root / 'root.pfs').write_bytes(b'pf8\x00')


def _make_willplus(root: Path):
    (root / 'AdvHD.exe').write_bytes(b'MZ\x00\x00')
    (root / 'Rio.arc').write_bytes(b'\x00' * 16)


class CrySirrorInputProfileTests(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix='p2a-cry-input-'))
        self.addCleanup(shutil.rmtree, self.tmp, True)

    def test_every_crysirror_signature_has_an_input_spec(self):
        source = inspect.getsource(pc2android.crysirror_signature)
        block = source.split('signatures = [', 1)[1].split(']', 1)[0]
        names = re.findall(r"\('([^']+)'\s*,", block)
        self.assertGreaterEqual(len(names), 25)
        valid_ids = set(crysirror_pad.PAD_KEY_IDS)
        for name in names:
            with self.subTest(signature=name):
                self.assertIn(name, crysirror_pad.ENGINE_INPUT_SPECS)
                spec = crysirror_pad.ENGINE_INPUT_SPECS[name]
                self.assertTrue(set(spec['required']) <= valid_ids)
                self.assertTrue(set(spec['optional']) <= valid_ids)

    def test_touch_first_vn_engines_auto_classify_as_touch_and_start_hidden(self):
        builders = {
            'QLIE': _make_qlie,
            'WillPlus/AdvHD': _make_willplus,
            'Aoi/AGS': _make_aoi,
            'Prison': _make_pasture,
            'Artemis': _make_artemis,
            'KiriKiri': _make_kirikiri,
        }
        for engine_name, builder in builders.items():
            with self.subTest(engine=engine_name):
                game = self.tmp / re.sub(r'\W+', '_', engine_name)
                game.mkdir()
                builder(game)
                profile = pc2android.analyze_crysirror_input_profile(game)
                self.assertEqual('crysirror', profile['engine'])
                self.assertEqual(engine_name, profile['crysirror_engine'])
                self.assertEqual('touch', profile['class'])
                self.assertEqual([], profile['recommended_keys'])
                self.assertEqual([], profile['keys'])
                pad = profile['pad']
                self.assertEqual('touch', pad['mode'])
                self.assertFalse(pad['visible'], f'{engine_name} should start without visible pad clutter')
                self.assertTrue(pad['handle'], f'{engine_name} should keep subtle KEY toggle handle')
                self.assertGreater(len(pad['keys']), 0)
                self.assertLess(len(pad['keys']), len(crysirror_pad.PAD_KEY_IDS))

    def test_key_required_engines_auto_classify_as_rich_with_pruned_keys(self):
        srpg = self.tmp / 'srpg'
        srpg.mkdir()
        _make_srpgstudio(srpg)
        profile = pc2android.analyze_crysirror_input_profile(srpg)
        self.assertEqual('SRPG Studio', profile['crysirror_engine'])
        self.assertEqual('rich', profile['class'])
        self.assertTrue(profile['pad']['visible'])
        self.assertEqual(['up', 'down', 'left', 'right', 'ok', 'esc'], profile['pad']['keys'])
        self.assertEqual(profile['pad']['keys'], profile['recommended_keys'])
        self.assertGreaterEqual(profile['entropy']['H_res'], 0.75)

        bishop = self.tmp / 'bishop'
        bishop.mkdir()
        _make_bishop(bishop)
        b_profile = pc2android.analyze_crysirror_input_profile(bishop)
        self.assertEqual('Bishop/BSX', b_profile['crysirror_engine'])
        self.assertEqual('rich', b_profile['class'])
        self.assertTrue(b_profile['pad']['visible'])
        self.assertEqual(['up', 'down', 'ok', 'esc', 'shift', 'pgdn'], b_profile['pad']['keys'])
        self.assertEqual(6, len(b_profile['keys']))

    def test_script_key_scan_escalates_action_kirikiri_but_ignores_comments_and_readmes(self):
        # 1. Commented-out keys and generic .txt readmes must NOT escalate a touch VN.
        vn = self.tmp / 'krkr_vn'
        vn.mkdir()
        _make_kirikiri(vn)
        (vn / 'readme.txt').write_text(
            'Controls: onKeyDown VK_UP VK_DOWN VK_LEFT VK_RIGHT VK_SHIFT VK_SPACE\n',
            encoding='utf-8',
        )
        (vn / 'Config.tjs').write_text(
            '// onKeyDown VK_UP VK_DOWN VK_LEFT VK_RIGHT VK_SHIFT VK_SPACE\n'
            '/* System.getKeyState(VK_UP) VK_DOWN VK_LEFT VK_RIGHT VK_TAB */\n'
            'var clickEnabled = true; // onMouseDown\n',
            encoding='utf-8',
        )
        vn_profile = pc2android.analyze_crysirror_input_profile(vn)
        self.assertEqual('touch', vn_profile['class'])
        self.assertFalse(vn_profile['pad']['visible'])

        # 2. Active keyboard handler with directional + multi-key bindings escalates to rich.
        action = self.tmp / 'krkr_action'
        action.mkdir()
        _make_kirikiri(action)
        (action / 'battle.tjs').write_text(
            'function onKeyDown(key) {\n'
            '  if (key == VK_UP) moveUp();\n'
            '  if (key == VK_DOWN) moveDown();\n'
            '  if (key == VK_LEFT) moveLeft();\n'
            '  if (key == VK_RIGHT) moveRight();\n'
            '  if (key == VK_SHIFT) dash();\n'
            '  if (key == VK_SPACE) attack();\n'
            '}\n',
            encoding='utf-8',
        )
        act_profile = pc2android.analyze_crysirror_input_profile(action)
        self.assertEqual('rich', act_profile['class'])
        self.assertIn('scriptKeyEscalation', act_profile['evidence'])
        self.assertTrue(act_profile['pad']['visible'])
        self.assertEqual(
            ['up', 'down', 'left', 'right', 'ok', 'esc', 'shift', 'space'],
            act_profile['pad']['keys'],
        )
        self.assertGreater(act_profile['entropy']['H_norm'], 0.8)
        self.assertGreaterEqual(act_profile['entropy']['H_res'], 0.5)

    def test_nscripter_0_txt_is_scanned_without_false_positives_from_semicolon_comments(self):
        game = self.tmp / 'nscr'
        game.mkdir()
        (game / '0.txt').write_text(
            '; getkey VK_UP VK_DOWN VK_LEFT VK_RIGHT VK_SPACE VK_SHIFT\n'
            '*define\ngame\n*start\nspbtn 1,1\n',
            encoding='utf-8',
        )
        (game / 'arc.nsa').write_bytes(b'\x00' * 16)
        profile = pc2android.analyze_crysirror_input_profile(game)
        self.assertEqual('NScripter', profile['crysirror_engine'])
        self.assertEqual('touch', profile['class'])

    def test_input_mode_overrides(self):
        qlie = self.tmp / 'qlie_modes'
        qlie.mkdir()
        _make_qlie(qlie)

        none_p = pc2android.analyze_crysirror_input_profile(qlie, mode='none')
        self.assertEqual('touch', none_p['class'])
        self.assertFalse(none_p['pad']['visible'])
        self.assertFalse(none_p['pad']['handle'])
        self.assertEqual([], none_p['pad']['keys'])

        touch_p = pc2android.analyze_crysirror_input_profile(qlie, mode='touch')
        self.assertEqual('touch', touch_p['class'])
        self.assertFalse(touch_p['pad']['visible'])
        self.assertTrue(touch_p['pad']['handle'])

        rich_p = pc2android.analyze_crysirror_input_profile(qlie, mode='rich')
        self.assertEqual('rich', rich_p['class'])
        self.assertTrue(rich_p['pad']['visible'])
        self.assertTrue(rich_p['pad']['handle'])
        self.assertIn('ok', rich_p['pad']['keys'])
        self.assertIn('up', rich_p['pad']['keys'])

        full_p = pc2android.analyze_crysirror_input_profile(qlie, mode='full')
        self.assertEqual('rich', full_p['class'])
        self.assertTrue(full_p['pad']['visible'])
        self.assertEqual(list(crysirror_pad.PAD_KEY_IDS), full_p['pad']['keys'])

        with self.assertRaises(ValueError):
            pc2android.analyze_crysirror_input_profile(qlie, mode='bogus')

    def test_adaptive_pad_geometry_and_rects_keep_deterministic_cells(self):
        full = crysirror_pad.pad_geometry(2400, 1080)
        pruned = crysirror_pad.pad_geometry(2400, 1080, keys=['up', 'down', 'ok', 'esc'])
        self.assertEqual({'up', 'down', 'ok', 'esc', 'handle'}, set(pruned))
        for key in ('up', 'down', 'ok', 'esc', 'handle'):
            self.assertEqual(full[key], pruned[key])
        self.assertEqual(1, len(crysirror_pad.pad_rects(2400, 1080, visible=False, handle=True)))
        self.assertEqual([], crysirror_pad.pad_rects(2400, 1080, visible=False, handle=False))
        self.assertEqual(5, len(crysirror_pad.pad_rects(2400, 1080, keys=['up', 'down', 'ok', 'esc'])))
        self.assertTrue(crysirror_pad.pad_supports_code(66, keys=['ok', 'esc']))
        self.assertFalse(crysirror_pad.pad_supports_code(113, keys=['ok', 'esc']))


class CrySirrorPipelineInputIntegrationTests(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix='p2a-cry-pipe-'))
        self.addCleanup(shutil.rmtree, self.tmp, True)

    def test_prepare_crysirror_project_writes_input_profile_outside_game_tree(self):
        game = self.tmp / 'srpg_game'
        game.mkdir()
        _make_srpgstudio(game)

        fake_src = self.tmp / 'crysirror-src'
        fake_src.mkdir()
        (fake_src / 'LICENSE').write_text('MPL-2.0\n', encoding='utf-8')
        jni = self.tmp / 'jni'
        (jni / 'arm64-v8a').mkdir(parents=True)
        (jni / 'arm64-v8a/libcrysirror_mobile.so').write_bytes(b'\x7fELF')
        (jni / 'arm64-v8a/libc++_shared.so').write_bytes(b'\x7fELF')

        out = self.tmp / 'out'
        out.mkdir()
        workdir = self.tmp / 'work'
        workdir.mkdir()
        args = types.SimpleNamespace(
            source=game,
            name='TestSRPG',
            application_id='com.example.testsrpg',
            out=out,
            sdk=self.tmp / 'sdk',
            crysirror_abi='arm64-v8a',
            input_mode='auto',
            localization_source='none',
            localization_engine=None,
        )
        with mock.patch.object(pc2android, 'write_crysirror_source_notice'), \
             mock.patch.object(pc2android, 'write_crysirror_dependency_licenses'), \
             mock.patch.object(pc2android, 'write_launcher_icons'):
            project = pc2android.prepare_crysirror_project(
                args, {'source': fake_src}, workdir, jni)

        profile_file = project / 'app/src/main/assets/input-profile.json'
        self.assertTrue(profile_file.is_file())
        self.assertFalse((project / 'app/src/main/assets/game/input-profile.json').exists())
        doc = json.loads(profile_file.read_text(encoding='utf-8'))
        self.assertEqual('rich', doc['class'])
        self.assertEqual('SRPG Studio', doc['crysirror_engine'])
        self.assertEqual(['up', 'down', 'left', 'right', 'ok', 'esc'], doc['pad']['keys'])
        self.assertTrue(doc['pad']['visible'])

    def test_verify_crysirror_apk_validates_input_profile_entry(self):
        apk_ok = self.tmp / 'ok.apk'
        profile = crysirror_pad.analyze_input_profile(self.tmp, signature='QLIE')
        with zipfile.ZipFile(apk_ok, 'w') as zf:
            zf.writestr('lib/arm64-v8a/libcrysirror_mobile.so', b'\x7fELF')
            zf.writestr('lib/arm64-v8a/libc++_shared.so', b'\x7fELF')
            zf.writestr('assets/game/data.txt', b'hi')
            zf.writestr('assets/input-profile.json', json.dumps(profile))
            for notice in ('CRYIRROR-SOURCE.txt', 'CRYIRROR-DEPENDENCIES.txt', 'CrySirror-MPL-2.0.txt'):
                zf.writestr(f'assets/licenses/{notice}', b'license')

        with mock.patch.object(pc2android, 'verify'):
            pc2android.verify_crysirror_apk(types.SimpleNamespace(), apk_ok, 'arm64-v8a')

        apk_missing = self.tmp / 'missing.apk'
        with zipfile.ZipFile(apk_missing, 'w') as zf:
            zf.writestr('lib/arm64-v8a/libcrysirror_mobile.so', b'\x7fELF')
            zf.writestr('lib/arm64-v8a/libc++_shared.so', b'\x7fELF')
            zf.writestr('assets/game/data.txt', b'hi')
            for notice in ('CRYIRROR-SOURCE.txt', 'CRYIRROR-DEPENDENCIES.txt', 'CrySirror-MPL-2.0.txt'):
                zf.writestr(f'assets/licenses/{notice}', b'license')

        with mock.patch.object(pc2android, 'verify'):
            with self.assertRaisesRegex(RuntimeError, 'input-profile.json'):
                pc2android.verify_crysirror_apk(types.SimpleNamespace(), apk_missing, 'arm64-v8a')

    def test_dry_run_and_studio_inspect_surface_input_profile_and_fingerprint_tracks_mode(self):
        game = self.tmp / 'qlie_dry'
        game.mkdir()
        _make_qlie(game)
        out = self.tmp / 'dry_out'

        inspect_payload = pc2android.studio_inspect(str(game))
        self.assertEqual('crysirror', inspect_payload['engine'])
        self.assertEqual('touch', inspect_payload['input_profile']['class'])
        self.assertFalse(inspect_payload['input_profile']['pad']['visible'])

        args = pc2android.parse_args([
            '--source', str(game),
            '--name', 'DryQlie',
            '--application-id', 'com.example.dryqlie',
            '--out', str(out),
            '--engine', 'crysirror',
            '--dry-run',
            '--input-mode', 'none',
            '--localization-source', 'none',
        ])
        buf = io.StringIO()
        with redirect_stdout(buf):
            pc2android.run_crysirror_pipeline(args)
        staged_profile = out / '.crysirror-work/input-profile.json'
        self.assertTrue(staged_profile.is_file())
        doc = json.loads(staged_profile.read_text(encoding='utf-8'))
        self.assertEqual('none', doc['pad']['mode'])
        self.assertFalse(doc['pad']['handle'])

        args_auto = types.SimpleNamespace(name='DryQlie', input_mode='auto')
        args_full = types.SimpleNamespace(name='DryQlie', input_mode='full')
        self.assertNotEqual(
            pipeline_state.options_fingerprint(args_auto),
            pipeline_state.options_fingerprint(args_full),
        )


if __name__ == '__main__':
    unittest.main()
