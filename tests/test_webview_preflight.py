"""Zero-mock anchors for webview_preflight and engine_tiers (leaf 06.1).

Positive anchors:
  TestWebViewPreflight.test_nwjs_uses_generic_preflight_and_native_addons_blocked
  TestWebViewPreflight.test_clean_electron_single_asar_passes_addon_scan
Negative anchor:
  TestWebViewPreflight.test_nwjs_uses_generic_preflight_and_native_addons_blocked
Consumer anchor: skills/pc2android/scripts/pc2android.py#preflight_apk
"""
import ast
import hashlib
import json
import os
import struct
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / 'skills' / 'pc2android' / 'scripts'
if str(SCRIPTS) not in sys.path:
    sys.path.insert(0, str(SCRIPTS))

import engine_tiers
import webview_preflight


def write_asar(path, files):
    """Write a real ASAR archive: Chromium Pickle header plus data payload."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    tree = {}
    payload = bytearray()
    for name in sorted(files):
        data = files[name]
        if isinstance(data, str):
            data = data.encode('utf-8')
        elif isinstance(data, dict):
            data = json.dumps(data, ensure_ascii=False).encode('utf-8')
        parts = name.split('/')
        node = tree
        for part in parts[:-1]:
            node = node.setdefault(part, {'files': {}})['files']
        node[parts[-1]] = {'size': len(data), 'offset': str(len(payload))}
        payload.extend(data)
    header_json = json.dumps(
        {'files': tree}, ensure_ascii=False, separators=(',', ':')).encode('utf-8')
    padding = b'\x00' * ((-len(header_json)) % 4)
    header_payload = struct.pack('<I', len(header_json)) + header_json + padding
    header_pickle = struct.pack('<I', len(header_payload)) + header_payload
    blob = struct.pack('<II', 4, len(header_pickle)) + header_pickle + bytes(payload)
    path.write_bytes(blob)
    return path


def hash_tree(root):
    root = Path(root)
    digest = hashlib.sha256()
    for path in sorted(item for item in root.rglob('*') if item.is_file()):
        digest.update(path.relative_to(root).as_posix().encode('utf-8'))
        digest.update(b'\0')
        digest.update(hashlib.sha256(path.read_bytes()).digest())
    return digest.hexdigest()


class TestWebViewPreflight(unittest.TestCase):

    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory(prefix='p2a-webview-')
        self.tmp = Path(self.temporary.name).resolve()

    def tearDown(self):
        self.temporary.cleanup()

    def test_nwjs_uses_generic_preflight_and_native_addons_blocked(self):
        self.assertEqual('generic', webview_preflight.select_webview_preflight_mode('nwjs'))
        self.assertEqual('generic', webview_preflight.select_webview_preflight_mode('electron'))
        self.assertEqual('rpgm', webview_preflight.select_webview_preflight_mode('rmmv'))
        self.assertEqual('rpgm', webview_preflight.select_webview_preflight_mode('rmmz'))
        self.assertEqual('generic', webview_preflight.preflight_mode_for_engine('nwjs'))
        self.assertEqual('generic', webview_preflight.preflight_mode_for_engine('electron'))
        self.assertEqual('rpgm', webview_preflight.preflight_mode_for_engine('rmmv'))
        with self.assertRaises(ValueError):
            webview_preflight.select_webview_preflight_mode('crysirror')
        with self.assertRaises(ValueError):
            webview_preflight.select_webview_preflight_mode('unknown-engine')

        nwjs = self.tmp / 'nwjs-node-addon'
        nwjs.mkdir()
        (nwjs / 'package.json').write_text(
            json.dumps({'name': 'nw-node-game', 'main': 'index.html'}), encoding='utf-8')
        (nwjs / 'index.html').write_text('<html><body>nw</body></html>', encoding='utf-8')
        (nwjs / 'js').mkdir()
        (nwjs / 'js' / 'boot.js').write_text(
            "const ffi = require('ffi-napi');\n", encoding='utf-8')
        (nwjs / 'native').mkdir()
        (nwjs / 'native' / 'steam_bridge.node').write_bytes(b'\x7fELF' + b'\x00' * 32)
        (nwjs / 'steam_api64.dll').write_bytes(b'MZ' + b'\x00' * 32)
        nwjs_before = hash_tree(nwjs)
        nwjs_report = webview_preflight.scan_webview_native_addons(nwjs)
        self.assertTrue(nwjs_report['blocked'])
        nwjs_paths = [item['path'] for item in nwjs_report['findings']]
        self.assertIn('native/steam_bridge.node', nwjs_paths)
        self.assertIn('steam_api64.dll', nwjs_paths)
        self.assertIn('js/boot.js', nwjs_paths)
        with self.assertRaises(webview_preflight.WebViewNativeAddonError) as nwjs_error:
            webview_preflight.ensure_no_webview_native_addons(nwjs)
        self.assertIn('steam_bridge.node', str(nwjs_error.exception))
        self.assertEqual(nwjs_report, webview_preflight.scan_webview_native_addons(nwjs))
        self.assertEqual(nwjs_before, hash_tree(nwjs))

        asar_node = self.tmp / 'electron-asar-node'
        asar_node_path = write_asar(asar_node / 'resources' / 'app.asar', {
            'package.json': {'name': 'asar-node-game', 'main': 'main.js'},
            'index.html': '<html><body>game</body></html>',
            'main.js': "const { app } = require('electron');\n",
            'node_modules/native-bridge/build/Release/bridge_addon.node':
                b'\x7fELF' + b'\x00' * 64,
        })
        asar_node_before = hash_tree(asar_node)
        asar_node_report = webview_preflight.scan_webview_native_addons(asar_node)
        self.assertTrue(asar_node_report['blocked'])
        self.assertIn('resources/app.asar', asar_node_report['scanned_asars'])
        asar_node_paths = [item['path'] for item in asar_node_report['findings']]
        self.assertTrue(
            any('bridge_addon.node' in path for path in asar_node_paths), asar_node_paths)
        with self.assertRaises(webview_preflight.WebViewNativeAddonError) as asar_error:
            webview_preflight.ensure_no_webview_native_addons(asar_node)
        self.assertIn('bridge_addon.node', str(asar_error.exception))
        self.assertEqual(asar_node_before, hash_tree(asar_node))

        header = webview_preflight.read_asar_header(asar_node_path)
        self.assertIn('files', header)
        listed = list(webview_preflight.iter_asar_files(asar_node_path))
        self.assertEqual(sorted(listed), listed)
        self.assertIn('package.json', listed)
        self.assertIn('index.html', listed)
        self.assertIn(
            'node_modules/native-bridge/build/Release/bridge_addon.node', listed)
        main_js = webview_preflight.read_asar_file(asar_node_path, 'main.js')
        self.assertEqual(b"const { app } = require('electron');\n", main_js)
        with self.assertRaises(webview_preflight.WebViewPreflightError):
            webview_preflight.read_asar_file(asar_node_path, 'missing.js')

        asar_deps = self.tmp / 'electron-asar-deps'
        write_asar(asar_deps / 'resources' / 'app.asar', {
            'package.json': {
                'name': 'asar-deps-game',
                'main': 'main.js',
                'dependencies': {
                    'ffi-napi': '^4.0.3',
                    'greenworks': '^0.14.0',
                    'steamworks.js': '^0.1.0',
                    'better-sqlite3': '^11.0.0',
                },
                'devDependencies': {'node-gyp': '^10.0.0'},
            },
            'index.html': '<html><body>game</body></html>',
            'main.js': "const { app } = require('electron');\n",
        })
        asar_deps_before = hash_tree(asar_deps)
        asar_deps_report = webview_preflight.scan_webview_native_addons(asar_deps)
        self.assertTrue(asar_deps_report['blocked'])
        reasons = ' '.join(item['reason'] for item in asar_deps_report['findings'])
        for package_name in ('ffi-napi', 'greenworks', 'steamworks.js',
                             'better-sqlite3', 'node-gyp'):
            self.assertIn(package_name, reasons)
        with self.assertRaises(webview_preflight.WebViewNativeAddonError) as deps_error:
            webview_preflight.ensure_no_webview_native_addons(asar_deps)
        self.assertIn('ffi-napi', str(deps_error.exception))
        self.assertEqual(asar_deps_before, hash_tree(asar_deps))

        unpacked = self.tmp / 'electron-unpacked-libs'
        write_asar(unpacked / 'resources' / 'app.asar', {
            'package.json': {'name': 'unpacked-game', 'main': 'main.js'},
            'index.html': '<html><body>game</body></html>',
            'main.js': "const { app } = require('electron');\n",
        })
        unpacked_native = unpacked / 'resources' / 'app.asar.unpacked' / 'native'
        unpacked_native.mkdir(parents=True)
        (unpacked_native / 'libsteam_bridge.so').write_bytes(b'\x7fELF' + b'\x00' * 16)
        (unpacked_native / 'libffi_bridge.dylib').write_bytes(
            b'\xcf\xfa\xed\xfe' + b'\x00' * 16)
        unpacked_before = hash_tree(unpacked)
        unpacked_report = webview_preflight.scan_webview_native_addons(unpacked)
        self.assertTrue(unpacked_report['blocked'])
        unpacked_paths = [item['path'] for item in unpacked_report['findings']]
        self.assertIn(
            'resources/app.asar.unpacked/native/libsteam_bridge.so', unpacked_paths)
        self.assertIn(
            'resources/app.asar.unpacked/native/libffi_bridge.dylib', unpacked_paths)
        with self.assertRaises(webview_preflight.WebViewNativeAddonError):
            webview_preflight.ensure_no_webview_native_addons(unpacked)
        self.assertEqual(unpacked_report, webview_preflight.scan_webview_native_addons(unpacked))
        self.assertEqual(unpacked_before, hash_tree(unpacked))

        corrupt = self.tmp / 'corrupt-asar'
        (corrupt / 'resources').mkdir(parents=True)
        corrupt_path = corrupt / 'resources' / 'app.asar'
        corrupt_path.write_bytes(b'\x04\x00\x00\x00\xff\x00\x00\x00bad')
        with self.assertRaises(webview_preflight.WebViewPreflightError):
            webview_preflight.read_asar_header(corrupt_path)
        truncated_path = corrupt / 'resources' / 'truncated.asar'
        truncated_path.write_bytes(b'\x04\x00')
        with self.assertRaises(webview_preflight.WebViewPreflightError):
            webview_preflight.read_asar_header(truncated_path)
        with self.assertRaises(webview_preflight.WebViewPreflightError):
            list(webview_preflight.iter_asar_files(truncated_path))

        entries = engine_tiers.list_engine_tiers()
        self.assertTrue(entries)
        self.assertEqual(
            {'Tier 1', 'Tier 2', 'Tier 3', 'L0'},
            {entry['tier'] for entry in entries})
        by_id = {entry['id']: entry for entry in entries}
        for engine_id in ('aoi', 'pasture', 'srpgstudio', 'artemis', 'bishop',
                          'willplus', 'qlie', 'krkr', 'rmmv', 'rmmz',
                          'rgss1', 'rgss2', 'rgss3', 'godot'):
            self.assertIn(engine_id, by_id)
            self.assertEqual('Tier 1', by_id[engine_id]['tier'])
        for engine_id in ('reallive', 'malie', 'siglus', 'electron', 'nwjs'):
            self.assertIn(engine_id, by_id)
            self.assertEqual('Tier 2', by_id[engine_id]['tier'])
        tier1_ids = {entry['id'] for entry in engine_tiers.list_engine_tiers('Tier 1')}
        tier3_ids = {entry['id'] for entry in engine_tiers.list_engine_tiers('Tier 3')}
        for engine_id in ('bgi', 'majiro', 'cmvs', 'circus', 'catsystem2',
                          'nscripter', 'softpal', 'rfvp', 'avg32'):
            self.assertNotIn(engine_id, tier1_ids)
            self.assertIn(engine_id, tier3_ids)
            self.assertEqual('Tier 3', by_id[engine_id]['tier'])
        self.assertNotIn('renpy', tier1_ids)
        self.assertTrue(engine_tiers.list_engine_tiers(1))
        self.assertEqual(
            {'Tier 1'},
            {entry['tier'] for entry in engine_tiers.list_engine_tiers(1)})
        self.assertEqual(
            {'Tier 2'},
            {entry['tier'] for entry in engine_tiers.list_engine_tiers('Tier 2')})
        self.assertEqual(
            {'Tier 3'},
            {entry['tier'] for entry in engine_tiers.list_engine_tiers(3)})
        self.assertEqual(
            {'L0'},
            {entry['tier'] for entry in engine_tiers.list_engine_tiers('L0')})
        self.assertEqual(
            'aoi', engine_tiers.engine_tier_info('crysirror', sub_engine='Aoi/AGS')['id'])
        self.assertEqual(
            'Tier 1', engine_tiers.engine_tier_info('crysirror', sub_engine='Aoi/AGS')['tier'])
        self.assertEqual(
            'Tier 2', engine_tiers.engine_tier_info('crysirror', sub_engine='Siglus')['tier'])
        self.assertEqual(
            'Tier 3', engine_tiers.engine_tier_info('crysirror', sub_engine='BGI/Ethornell')['tier'])
        self.assertEqual('Tier 2', engine_tiers.engine_tier_info('nwjs')['tier'])
        self.assertEqual('Tier 2', engine_tiers.engine_tier_info('electron')['tier'])
        self.assertEqual('L0', engine_tiers.engine_tier_info('unreal')['tier'])
        self.assertEqual(
            'L0', engine_tiers.engine_tier_info('not-a-real-engine')['tier'])
        for record in entries:
            for key in ('id', 'tier', 'maturity', 'backend', 'localization',
                        'delivery_gate', 'notes'):
                self.assertIn(key, record)
        catalog_text = engine_tiers.format_engine_tiers_text()
        for label in ('Tier 1', 'Tier 2', 'Tier 3', 'L0'):
            self.assertIn(label, catalog_text)
        self.assertIn(
            'bgi',
            engine_tiers.format_engine_tiers_text(engine_tiers.list_engine_tiers(3)))

        for module in (webview_preflight, engine_tiers):
            tree = ast.parse(Path(module.__file__).read_text(encoding='utf-8'))
            imported = set()
            for node in ast.walk(tree):
                if isinstance(node, ast.Import):
                    imported.update(alias.name.split('.')[0] for alias in node.names)
                elif isinstance(node, ast.ImportFrom) and node.module:
                    imported.add(node.module.split('.')[0])
            self.assertNotIn('pc2android', imported)
            self.assertNotIn('pc2android_core', imported)
        probe = subprocess.run(
            [sys.executable, '-c',
             'import sys; sys.path.insert(0, sys.argv[1]); '
             'import webview_preflight, engine_tiers; '
             'assert "pc2android" not in sys.modules; print("independent")',
             str(SCRIPTS)],
            capture_output=True, text=True,
            env=dict(os.environ, PYTHONDONTWRITEBYTECODE='1'))
        self.assertEqual(0, probe.returncode, probe.stderr)
        self.assertIn('independent', probe.stdout)

    def test_clean_electron_single_asar_passes_addon_scan(self):
        electron = self.tmp / 'clean-electron'
        write_asar(electron / 'resources' / 'app.asar', {
            'package.json': {
                'name': 'clean-electron-game',
                'version': '1.0.0',
                'main': 'main.js',
                'dependencies': {'electron-store': '^8.0.0'},
            },
            'index.html': '<!doctype html><html><body><h1>Clean game</h1></body></html>',
            'main.js': (
                "const { app, BrowserWindow } = require('electron');\n"
                "const path = require('node:path');\n"
                "function createWindow() {\n"
                "  const win = new BrowserWindow({ width: 800, height: 600 });\n"
                "  win.loadFile('index.html');\n"
                "}\n"
                "app.whenReady().then(createWindow);\n"),
            'js/game.js': "const data = require('./data.json');\nconsole.log(data);\n",
            'data.json': {'title': 'clean'},
        })
        (electron / 'ffmpeg.dll').write_bytes(b'MZ' + b'\x00' * 32)
        (electron / 'libEGL.so').write_bytes(b'\x7fELF' + b'\x00' * 32)
        (electron / 'd3dcompiler_47.dll').write_bytes(b'MZ' + b'\x00' * 16)
        (electron / 'icudtl.dat').write_bytes(b'\x00' * 16)
        (electron / 'v8_context_snapshot.bin').write_bytes(b'\x00' * 16)
        (electron / 'electron.exe').write_bytes(b'MZ' + b'\x00' * 16)
        electron_before = hash_tree(electron)

        report = webview_preflight.scan_webview_native_addons(electron)
        self.assertFalse(report['blocked'])
        self.assertEqual([], report['findings'])
        self.assertEqual(['resources/app.asar'], report['scanned_asars'])
        self.assertIn('resources/app.asar!package.json', report['scanned_package_json'])
        self.assertEqual(0, report['summary']['findings'])
        self.assertEqual(report, webview_preflight.scan_webview_native_addons(electron))
        self.assertEqual(report, webview_preflight.ensure_no_webview_native_addons(electron))
        self.assertEqual(electron_before, hash_tree(electron))

        entry = webview_preflight.resolve_electron_entry(electron)
        self.assertEqual('asar', entry['kind'])
        self.assertEqual('resources/app.asar', entry['asar'])
        self.assertEqual('resources/app.asar', entry['root'])
        self.assertEqual('index.html', entry['entry'])
        self.assertEqual('resources/app.asar/index.html', entry['entry_path'])
        self.assertEqual('main.js', entry['main'])
        self.assertEqual('resources/app.asar!package.json', entry['package_path'])
        self.assertEqual('clean-electron-game', entry['package_json']['name'])
        self.assertEqual(entry, webview_preflight.discover_electron_entry(electron))
        self.assertEqual(entry, webview_preflight.resolve_electron_entry(electron))
        self.assertEqual(electron_before, hash_tree(electron))

        nwjs = self.tmp / 'clean-nwjs'
        nwjs.mkdir()
        (nwjs / 'package.json').write_text(
            json.dumps({'name': 'clean-nwjs-game', 'main': 'index.html'}), encoding='utf-8')
        (nwjs / 'index.html').write_text(
            '<!doctype html><html><body>nw</body></html>', encoding='utf-8')
        (nwjs / 'main.js').write_text("const gui = require('nw.gui');\n", encoding='utf-8')
        (nwjs / 'nw_elf.dll').write_bytes(b'MZ' + b'\x00' * 16)
        (nwjs / 'node.dll').write_bytes(b'MZ' + b'\x00' * 16)
        (nwjs / 'libffmpeg.so').write_bytes(b'\x7fELF' + b'\x00' * 16)
        nwjs_before = hash_tree(nwjs)
        nwjs_report = webview_preflight.scan_webview_native_addons(nwjs)
        self.assertFalse(nwjs_report['blocked'])
        self.assertEqual([], nwjs_report['findings'])
        self.assertEqual(nwjs_report, webview_preflight.scan_webview_native_addons(nwjs))
        self.assertEqual(nwjs_before, hash_tree(nwjs))
        nwjs_entry = webview_preflight.resolve_electron_entry(nwjs)
        self.assertEqual('directory', nwjs_entry['kind'])
        self.assertEqual('.', nwjs_entry['root'])
        self.assertEqual('index.html', nwjs_entry['entry'])
        self.assertEqual('index.html', nwjs_entry['entry_path'])

        app_dir = self.tmp / 'electron-app-dir'
        (app_dir / 'resources' / 'app' / 'web').mkdir(parents=True)
        (app_dir / 'resources' / 'app' / 'package.json').write_text(
            json.dumps({'name': 'app-dir-game', 'main': 'web/start.html'}),
            encoding='utf-8')
        (app_dir / 'resources' / 'app' / 'web' / 'start.html').write_text(
            '<html><body>dir</body></html>', encoding='utf-8')
        dir_entry = webview_preflight.resolve_electron_entry(app_dir)
        self.assertEqual('directory', dir_entry['kind'])
        self.assertEqual('resources/app', dir_entry['root'])
        self.assertEqual('web/start.html', dir_entry['entry'])
        self.assertEqual('resources/app/web/start.html', dir_entry['entry_path'])

        multi = self.tmp / 'electron-multi-asar'
        write_asar(multi / 'resources' / 'app.asar', {
            'package.json': {'name': 'multi-asar-game', 'main': 'main.js'},
            'main.js': "const { app } = require('electron');\n",
        })
        write_asar(multi / 'resources' / 'base.asar', {
            'package.json': {'name': 'base', 'main': 'base.js'},
            'GameMain.html': '<html><body>base</body></html>',
            'base.js': 'const base = 1;\n',
        })
        multi_entry = webview_preflight.resolve_electron_entry(multi)
        self.assertEqual('asar', multi_entry['kind'])
        self.assertEqual('resources/base.asar', multi_entry['asar'])
        self.assertEqual('GameMain.html', multi_entry['entry'])
        self.assertEqual(
            'resources/base.asar/GameMain.html', multi_entry['entry_path'])

        root_asar = self.tmp / 'electron-root-asar'
        write_asar(root_asar / 'app.asar', {
            'package.json': {'name': 'root-asar-game', 'main': 'main.js'},
            'main.js': "win.loadFile('pages/entry.html');\n",
            'pages/entry.html': '<html><body>root</body></html>',
        })
        root_entry = webview_preflight.resolve_electron_entry(root_asar)
        self.assertEqual('asar', root_entry['kind'])
        self.assertEqual('app.asar', root_entry['asar'])
        self.assertEqual('pages/entry.html', root_entry['entry'])
        self.assertEqual('app.asar/pages/entry.html', root_entry['entry_path'])

    def test_pc2android_preflight_and_inspect_block_native_addons(self):
        import pc2android
        import render_evidence
        import types

        # Architecture boundary: render_evidence depends on webview_preflight
        # without importing pc2android, godot_backend or test harnesses.
        re_tree = ast.parse(
            (SCRIPTS / 'render_evidence.py').read_text(encoding='utf-8'))
        re_imports = set()
        for node in ast.walk(re_tree):
            if isinstance(node, ast.Import):
                re_imports.update(alias.name for alias in node.names)
            elif isinstance(node, ast.ImportFrom) and node.module:
                re_imports.add(node.module)
        self.assertIn('webview_preflight', re_imports)
        for forbidden in ('pc2android', 'godot_backend',
                          'test_delivery_path', 'test_zero_open_gate'):
            self.assertNotIn(forbidden, re_imports)

        # Preflight routing: pc2android.preflight_apk delegates mode choice to
        # webview_preflight.select_webview_preflight_mode so nwjs and electron
        # route to run_generic_preflight rather than run_rpgm_preflight.
        p2a_src = (SCRIPTS / 'pc2android.py').read_text(encoding='utf-8')
        p2a_tree = ast.parse(p2a_src)
        preflight_fn = next(
            node for node in p2a_tree.body
            if isinstance(node, ast.FunctionDef) and node.name == 'preflight_apk'
        )
        preflight_segment = ast.get_source_segment(p2a_src, preflight_fn)
        self.assertIn('select_webview_preflight_mode', preflight_segment)
        self.assertIn('ensure_no_webview_native_addons', preflight_segment)
        self.assertIn("preflight_mode == 'generic'", preflight_segment)
        self.assertIn('run_generic_preflight', preflight_segment)
        self.assertNotIn("if engine == 'electron':", preflight_segment)
        self.assertEqual('generic', webview_preflight.select_webview_preflight_mode('nwjs'))
        self.assertEqual('generic', webview_preflight.select_webview_preflight_mode('electron'))
        self.assertEqual('rpgm', webview_preflight.select_webview_preflight_mode('rmmv'))
        self.assertEqual('rpgm', webview_preflight.select_webview_preflight_mode('rmmz'))

        # Decoupled stage_electron & entry_path: single app.asar with custom HTML.
        single_elec = self.tmp / 'single-electron'
        write_asar(single_elec / 'resources' / 'app.asar', {
            'package.json': {'name': 'single-elec', 'main': 'main.js'},
            'main.js': "win.loadFile('dist/index.html');\n",
            'dist/index.html': '<html><head></head><body>single</body></html>',
            'dist/app.js': 'console.log("ok");\n',
        })
        self.assertEqual('electron', pc2android.detect_engine(single_elec))
        single_stage = self.tmp / 'stage-single'
        pc2android.stage_electron(single_elec, single_stage)
        self.assertEqual(
            'app.asar/dist/index.html',
            pc2android.entry_path(single_stage, 'electron'))
        self.assertNotIn(
            pc2android.ELECTRON_HEAD_MARKUP,
            (single_stage / 'app.asar/dist/index.html').read_text(encoding='utf-8'))

        # Multi-ASAR layout with __BSE_APP_DIR__ still injects ELECTRON_HEAD_MARKUP.
        multi_bse = self.tmp / 'multi-bse'
        write_asar(multi_bse / 'Data' / 'resources' / 'base.asar', {
            'package.json': {'name': 'base', 'main': 'base.js'},
            'base.js': 'const ok = 1;\n',
        })
        write_asar(multi_bse / 'Data' / 'resources' / 'app.asar', {
            'package.json': {'name': 'overlay', 'main': 'main.js'},
            'GameMain.html': '<html><head></head><body>__BSE_APP_DIR__</body></html>',
        })
        self.assertEqual('electron', pc2android.detect_engine(multi_bse))
        multi_stage = self.tmp / 'stage-multi'
        pc2android.stage_electron(multi_bse, multi_stage)
        self.assertEqual(
            'app.asar/GameMain.html',
            pc2android.entry_path(multi_stage, 'electron'))
        self.assertIn(
            pc2android.ELECTRON_HEAD_MARKUP,
            (multi_stage / 'app.asar/GameMain.html').read_text(encoding='utf-8'))

        # Multi-ASAR where HTML lives inside base.asar only.
        multi_base_html = self.tmp / 'multi-base-html'
        write_asar(multi_base_html / 'resources' / 'base.asar', {
            'package.json': {'name': 'base', 'main': 'base.js'},
            'GameMain.html': '<html><head></head><body>base-entry</body></html>',
        })
        write_asar(multi_base_html / 'resources' / 'app.asar', {
            'package.json': {'name': 'overlay', 'main': 'main.js'},
            'main.js': 'const x = 1;\n',
        })
        multi_base_stage = self.tmp / 'stage-multi-base'
        pc2android.stage_electron(multi_base_html, multi_base_stage)
        self.assertEqual(
            'base.asar/GameMain.html',
            pc2android.entry_path(multi_base_stage, 'electron'))

        # Decoupled generic NW.js staging preserves custom directories and strips desktop binaries.
        nwjs_clean = self.tmp / 'nwjs-clean'
        (nwjs_clean / 'scenes').mkdir(parents=True)
        (nwjs_clean / 'sprites').mkdir()
        (nwjs_clean / 'locales').mkdir()
        (nwjs_clean / 'assets').mkdir()
        (nwjs_clean / 'tools').mkdir()
        (nwjs_clean / 'package.json').write_text(
            json.dumps({'name': 'custom-nwjs', 'main': 'index.html'}), encoding='utf-8')
        (nwjs_clean / 'index.html').write_text('<html><body>nwjs</body></html>', encoding='utf-8')
        (nwjs_clean / 'scenes/level1.json').write_text('{"stage":1}', encoding='utf-8')
        (nwjs_clean / 'sprites/hero.png').write_bytes(b'\x89PNG\r\n\x1a\n' + b'\x00' * 16)
        (nwjs_clean / 'locales/zh.json').write_text('{"ok":"确定"}', encoding='utf-8')
        (nwjs_clean / 'locales/en-US.pak').write_bytes(b'PAK' + b'\x00' * 8)
        (nwjs_clean / 'assets/custom.pak').write_bytes(b'CUSTOMPAK' + b'\x00' * 8)
        (nwjs_clean / 'tools/config.json').write_text('{"mode":"custom"}', encoding='utf-8')
        (nwjs_clean / 'nw.dll').write_bytes(b'MZ' + b'\x00' * 16)
        (nwjs_clean / 'Game.exe').write_bytes(b'MZ' + b'\x00' * 16)
        (nwjs_clean / 'd3dcompiler_47.dll').write_bytes(b'MZ' + b'\x00' * 16)
        (nwjs_clean / 'nw_100_percent.pak').write_bytes(b'PAK' + b'\x00' * 8)
        (nwjs_clean / 'index.html.bak').write_text('backup', encoding='utf-8')
        nwjs_before = hash_tree(nwjs_clean)
        nwjs_stage = self.tmp / 'stage-nwjs'
        pc2android.stage_nwjs(nwjs_clean, nwjs_stage)
        self.assertTrue((nwjs_stage / 'scenes/level1.json').is_file())
        self.assertTrue((nwjs_stage / 'sprites/hero.png').is_file())
        self.assertTrue((nwjs_stage / 'locales/zh.json').is_file())
        self.assertFalse((nwjs_stage / 'locales/en-US.pak').exists())
        self.assertTrue((nwjs_stage / 'assets/custom.pak').is_file())
        self.assertTrue((nwjs_stage / 'tools/config.json').is_file())
        self.assertFalse((nwjs_stage / 'nw.dll').exists())
        self.assertFalse((nwjs_stage / 'Game.exe').exists())
        self.assertFalse((nwjs_stage / 'd3dcompiler_47.dll').exists())
        self.assertFalse((nwjs_stage / 'nw_100_percent.pak').exists())
        self.assertFalse((nwjs_stage / 'index.html.bak').exists())
        self.assertEqual(nwjs_before, hash_tree(nwjs_clean))

        def _make_dry_run_ns(src_dir, out_dir, label):
            return pc2android.parse_args([
                '--source', str(src_dir),
                '--out', str(out_dir),
                '--name', f'Test{label}',
                '--application-id', f'com.example.test{label}',
                '--dry-run',
                '--localization-source', 'none',
            ])

        # Electron Data/ runtime root: framework DLLs under Data/ are allowed,
        # stage_electron avoids copying Data/ as assets/data/, and non-allowlisted
        # binaries or ASAR addons are blocked.
        icon_png = render_evidence._encode_png_rgb(16, 16, bytes([80, 140, 200] * (16 * 16)))
        elec_data_clean = self.tmp / 'electron-data-clean'
        write_asar(elec_data_clean / 'Data' / 'resources' / 'base.asar', {
            'package.json': {'name': 'base', 'main': 'base.js'},
            'base.js': 'const ok = 1;\n',
            'Assets/AppIcon_64x64.png': icon_png,
        })
        write_asar(elec_data_clean / 'Data' / 'resources' / 'app.asar', {
            'package.json': {'name': 'overlay', 'main': 'main.js'},
            'main.js': "win.loadFile('GameMain.html');\n",
            'GameMain.html': '<html><head></head><body>clean</body></html>',
        })
        write_asar(elec_data_clean / 'app.asar', {
            'package.json': {'name': 'dup-root', 'main': 'main.js'},
            'GameMain.html': '<html><head></head><body>dup</body></html>',
        })
        (elec_data_clean / 'Data' / 'locales').mkdir(parents=True, exist_ok=True)
        (elec_data_clean / 'Data' / 'locales' / 'en.pak').write_bytes(b'PAK' + b'\x00' * 8)
        for fw_dll in (
            'ffmpeg.dll', 'd3dcompiler_47.dll', 'dxcompiler.dll', 'dxil.dll',
            'libEGL.dll', 'libGLESv2.dll', 'vk_swiftshader.dll', 'vulkan-1.dll',
        ):
            (elec_data_clean / 'Data' / fw_dll).write_bytes(b'MZ' + b'\x00' * 16)
        (elec_data_clean / 'Data' / 'swiftshader').mkdir(parents=True, exist_ok=True)
        (elec_data_clean / 'Data' / 'swiftshader' / 'libvk_swiftshader.so').write_bytes(
            b'\x7fELF' + b'\x00' * 16)
        (elec_data_clean / 'THIRD_PARTY_NOTICES.txt').write_text('notices\n', encoding='utf-8')

        elec_data_insp = pc2android.studio_inspect(str(elec_data_clean))
        self.assertEqual('electron', elec_data_insp['engine'])
        self.assertFalse(elec_data_insp['native_addons']['blocked'], elec_data_insp['native_addons'])
        self.assertEqual([], elec_data_insp['problems'])

        elec_data_stage = self.tmp / 'stage-electron-data-clean'
        pc2android.stage_electron(elec_data_clean, elec_data_stage)
        stage_top_names = sorted(entry.name for entry in elec_data_stage.iterdir())
        self.assertEqual(['THIRD_PARTY_NOTICES.txt', 'app.asar', 'base.asar'], stage_top_names)
        self.assertFalse(any(name.lower() == 'data' for name in stage_top_names))
        self.assertEqual(
            [], [p for p in elec_data_stage.rglob('*.asar') if p.is_file()])
        self.assertTrue((elec_data_stage / 'app.asar').is_dir())
        self.assertTrue((elec_data_stage / 'base.asar').is_dir())

        elec_dry_out = self.tmp / 'out-electron-data-clean'
        pc2android.run_pipeline(_make_dry_run_ns(elec_data_clean, elec_dry_out, 'elecdata'))
        self.assertTrue((elec_dry_out / '.android-port-work/app/src/main/assets/app.asar').is_dir())

        def _init_elec_data_dir(target):
            write_asar(target / 'Data' / 'resources' / 'base.asar', {
                'package.json': {'name': 'base', 'main': 'base.js'},
                'base.js': 'const ok = 1;\n',
                'Assets/AppIcon_64x64.png': icon_png,
            })
            write_asar(target / 'Data' / 'resources' / 'app.asar', {
                'package.json': {'name': 'overlay', 'main': 'main.js'},
                'main.js': "win.loadFile('GameMain.html');\n",
                'GameMain.html': '<html><head></head><body>clean</body></html>',
            })
            (target / 'Data' / 'ffmpeg.dll').write_bytes(b'MZ' + b'\x00' * 16)
            (target / 'Data' / 'swiftshader').mkdir(parents=True, exist_ok=True)
            (target / 'Data' / 'swiftshader' / 'libvk_swiftshader.so').write_bytes(
                b'\x7fELF' + b'\x00' * 16)
            return target

        # Top-level root/evil.node under Data/resources layout is blocked across all gates.
        elec_top_node = _init_elec_data_dir(self.tmp / 'electron-data-top-evil-node')
        (elec_top_node / 'evil.node').write_bytes(b'\x7fELF' + b'\x00' * 16)
        top_node_insp = pc2android.studio_inspect(str(elec_top_node))
        self.assertEqual('electron', top_node_insp['engine'])
        self.assertTrue(top_node_insp['native_addons']['blocked'], top_node_insp['native_addons'])
        self.assertTrue(top_node_insp['problems'])
        self.assertIn(
            'evil.node',
            ' '.join(item['path'] for item in top_node_insp['native_addons']['findings']))
        with self.assertRaises(webview_preflight.WebViewNativeAddonError):
            pc2android.run_pipeline(
                _make_dry_run_ns(elec_top_node, self.tmp / 'out-elec-top-node', 'electopnode'))
        with self.assertRaises(webview_preflight.WebViewNativeAddonError):
            pc2android.preflight_apk(
                types.SimpleNamespace(source=elec_top_node, browser=None),
                self.tmp / 'dummy-elec-top-node.apk',
                elec_top_node,
                self.tmp / 'report-elec-top-node',
                'electron',
            )

        # Top-level root/extra.asar with .node + ffi-napi is blocked and never staged.
        elec_top_extra = _init_elec_data_dir(self.tmp / 'electron-data-top-extra-asar')
        write_asar(elec_top_extra / 'extra.asar', {
            'package.json': {
                'name': 'extra',
                'main': 'index.js',
                'dependencies': {'ffi-napi': '^4.0.3'},
            },
            'index.js': "const ffi = require('ffi-napi');\n",
            'native/exploit.node': b'\x7fELF' + b'\x00' * 16,
        })
        top_extra_insp = pc2android.studio_inspect(str(elec_top_extra))
        self.assertEqual('electron', top_extra_insp['engine'])
        self.assertTrue(top_extra_insp['native_addons']['blocked'], top_extra_insp['native_addons'])
        self.assertTrue(top_extra_insp['problems'])
        extra_findings = ' '.join(
            f"{item['path']} {item['reason']}"
            for item in top_extra_insp['native_addons']['findings'])
        self.assertIn('extra.asar!native/exploit.node', extra_findings)
        self.assertIn('ffi-napi', extra_findings)
        out_top_extra = self.tmp / 'out-elec-top-extra-asar'
        with self.assertRaises(webview_preflight.WebViewNativeAddonError):
            pc2android.run_pipeline(
                _make_dry_run_ns(elec_top_extra, out_top_extra, 'electopextra'))
        self.assertFalse(
            (out_top_extra / '.android-port-work/app/src/main/assets/extra.asar/native/exploit.node').exists())
        self.assertFalse((out_top_extra / '.android-port-work').exists())
        with self.assertRaises(webview_preflight.WebViewNativeAddonError):
            pc2android.preflight_apk(
                types.SimpleNamespace(source=elec_top_extra, browser=None),
                self.tmp / 'dummy-elec-top-extra.apk',
                elec_top_extra,
                self.tmp / 'report-elec-top-extra',
                'electron',
            )

        # Top-level root/steam_api64.dll under Data/resources layout is blocked.
        elec_top_dll = _init_elec_data_dir(self.tmp / 'electron-data-top-steam-dll')
        (elec_top_dll / 'steam_api64.dll').write_bytes(b'MZ' + b'\x00' * 16)
        top_dll_insp = pc2android.studio_inspect(str(elec_top_dll))
        self.assertEqual('electron', top_dll_insp['engine'])
        self.assertTrue(top_dll_insp['native_addons']['blocked'], top_dll_insp['native_addons'])
        self.assertTrue(top_dll_insp['problems'])
        self.assertIn(
            'steam_api64.dll',
            ' '.join(item['path'] for item in top_dll_insp['native_addons']['findings']))
        with self.assertRaises(webview_preflight.WebViewNativeAddonError):
            pc2android.run_pipeline(
                _make_dry_run_ns(elec_top_dll, self.tmp / 'out-elec-top-dll', 'electopdll'))
        with self.assertRaises(webview_preflight.WebViewNativeAddonError):
            pc2android.preflight_apk(
                types.SimpleNamespace(source=elec_top_dll, browser=None),
                self.tmp / 'dummy-elec-top-dll.apk',
                elec_top_dll,
                self.tmp / 'report-elec-top-dll',
                'electron',
            )

        def _write_raw_asar_entries(asar_path, tree, payload=b''):
            asar_path = Path(asar_path)
            asar_path.parent.mkdir(parents=True, exist_ok=True)
            header_json = json.dumps(
                {'files': tree}, ensure_ascii=False, separators=(',', ':')).encode('utf-8')
            padding = b'\x00' * ((-len(header_json)) % 4)
            header_payload = struct.pack('<I', len(header_json)) + header_json + padding
            header_pickle = struct.pack('<I', len(header_payload)) + header_payload
            asar_path.write_bytes(
                struct.pack('<II', 4, len(header_pickle)) + header_pickle + bytes(payload))
            return asar_path

        # Float size/offset in ASAR header rejected by extract_asar.
        float_size_asar = _write_raw_asar_entries(
            self.tmp / 'float-size.asar',
            {'item.txt': {'size': 1.5, 'offset': 0}},
            b'abcd',
        )
        with self.assertRaises(webview_preflight.WebViewPreflightError):
            pc2android.extract_asar(float_size_asar, self.tmp / 'extract-float-size')

        float_offset_asar = _write_raw_asar_entries(
            self.tmp / 'float-offset.asar',
            {'item.txt': {'size': 1, 'offset': 0.5}},
            b'abcd',
        )
        with self.assertRaises(webview_preflight.WebViewPreflightError):
            pc2android.extract_asar(float_offset_asar, self.tmp / 'extract-float-offset')

        # Empty or '.' entry names in ASAR header raise RuntimeError, not IsADirectoryError.
        for bad_label, bad_key in (('empty', ''), ('dot', '.')):
            unsafe_asar = _write_raw_asar_entries(
                self.tmp / f'unsafe-{bad_label}.asar',
                {bad_key: {'size': 4, 'offset': '0'}},
                b'test',
            )
            with self.assertRaises(RuntimeError) as caught:
                pc2android.extract_asar(unsafe_asar, self.tmp / f'extract-unsafe-{bad_label}')
            self.assertIn('Unsafe ASAR entry path', str(caught.exception))

        elec_data_bad_dll = self.tmp / 'electron-data-bad-dll'
        write_asar(elec_data_bad_dll / 'Data' / 'resources' / 'base.asar', {
            'package.json': {'name': 'base', 'main': 'base.js'},
            'base.js': 'const ok = 1;\n',
        })
        write_asar(elec_data_bad_dll / 'Data' / 'resources' / 'app.asar', {
            'package.json': {'name': 'overlay', 'main': 'main.js'},
            'GameMain.html': '<html><head></head><body>bad-dll</body></html>',
        })
        (elec_data_bad_dll / 'Data' / 'ffmpeg.dll').write_bytes(b'MZ' + b'\x00' * 16)
        (elec_data_bad_dll / 'Data' / 'steam_api64.dll').write_bytes(b'MZ' + b'\x00' * 16)
        bad_dll_insp = pc2android.studio_inspect(str(elec_data_bad_dll))
        self.assertTrue(bad_dll_insp['native_addons']['blocked'])
        self.assertTrue(bad_dll_insp['problems'])
        with self.assertRaises(webview_preflight.WebViewNativeAddonError):
            pc2android.run_pipeline(
                _make_dry_run_ns(elec_data_bad_dll, self.tmp / 'out-elec-bad-dll', 'elecbaddll'))

        elec_data_bad_asar = self.tmp / 'electron-data-bad-asar'
        write_asar(elec_data_bad_asar / 'Data' / 'resources' / 'base.asar', {
            'package.json': {'name': 'base', 'main': 'base.js'},
            'base.js': 'const ok = 1;\n',
        })
        write_asar(elec_data_bad_asar / 'Data' / 'resources' / 'app.asar', {
            'package.json': {'name': 'overlay', 'main': 'main.js'},
            'main.js': "const ffi = require('ffi-napi');\nwin.loadFile('GameMain.html');\n",
            'GameMain.html': '<html><head></head><body>bad-asar</body></html>',
            'native/bridge.node': b'\x7fELF' + b'\x00' * 16,
        })
        (elec_data_bad_asar / 'Data' / 'ffmpeg.dll').write_bytes(b'MZ' + b'\x00' * 16)
        bad_asar_insp = pc2android.studio_inspect(str(elec_data_bad_asar))
        self.assertTrue(bad_asar_insp['native_addons']['blocked'])
        self.assertTrue(bad_asar_insp['problems'])
        with self.assertRaises(webview_preflight.WebViewNativeAddonError):
            pc2android.run_pipeline(
                _make_dry_run_ns(elec_data_bad_asar, self.tmp / 'out-elec-bad-asar', 'elecbadnode'))

        # RMMZ with bundled Windows tool DLLs passes inspect & dry-run, while
        # .node / ffi-napi / non-system .so remain blocked.
        def _init_rmmz_dir(target):
            for sub in ('data', 'js', 'icon', 'img/faces/tool/jre/bin'):
                (target / sub).mkdir(parents=True, exist_ok=True)
            (target / 'index.html').write_text('<html><head></head><body></body></html>', encoding='utf-8')
            (target / 'js/rmmz_core.js').write_text('// rmmz\n', encoding='utf-8')
            (target / 'data/System.json').write_text(json.dumps({'gameTitle': 'MZTool'}), encoding='utf-8')
            (target / 'icon/icon.png').write_bytes(icon_png)
            return target

        rmmz_tool_dll = _init_rmmz_dir(self.tmp / 'rmmz-tool-dll')
        (rmmz_tool_dll / 'img/faces/tool/jre/bin/helper.dll').write_bytes(b'MZ' + b'\x00' * 16)
        rmmz_clean_insp = pc2android.studio_inspect(str(rmmz_tool_dll))
        self.assertEqual('rmmz', rmmz_clean_insp['engine'])
        self.assertFalse(rmmz_clean_insp['native_addons']['blocked'], rmmz_clean_insp['native_addons'])
        self.assertEqual([], rmmz_clean_insp['problems'])
        rmmz_dry_out = self.tmp / 'out-rmmz-tool-dll'
        pc2android.run_pipeline(_make_dry_run_ns(rmmz_tool_dll, rmmz_dry_out, 'rmmztool'))
        self.assertFalse(
            (rmmz_dry_out / '.android-port-work/app/src/main/assets/img/faces/tool/jre/bin/helper.dll').exists())

        for neg_label, rel_path, content in (
            ('rmmz-node', 'js/plugins/native.node', b'\x7fELF' + b'\x00' * 16),
            ('rmmz-ffi', 'js/plugins/ffi_bridge.js', b"const ffi = require('ffi-napi');\n"),
            ('rmmz-so', 'js/plugins/libfoo.so', b'\x7fELF' + b'\x00' * 16),
        ):
            with self.subTest(rmmz_negative=neg_label):
                bad_rmmz = _init_rmmz_dir(self.tmp / neg_label)
                target_file = bad_rmmz / rel_path
                target_file.parent.mkdir(parents=True, exist_ok=True)
                target_file.write_bytes(content)
                neg_insp = pc2android.studio_inspect(str(bad_rmmz))
                self.assertEqual('rmmz', neg_insp['engine'])
                self.assertTrue(neg_insp['native_addons']['blocked'], neg_insp['native_addons'])
                self.assertTrue(neg_insp['problems'])
                with self.assertRaises(webview_preflight.WebViewNativeAddonError):
                    pc2android.run_pipeline(
                        _make_dry_run_ns(bad_rmmz, self.tmp / f'out-{neg_label}', neg_label.replace('-', '')))

        # Native addon fixtures: NW.js (.node + ffi-napi + custom dll) & Electron (ASAR .node + greenworks).
        bad_nwjs = self.tmp / 'bad-nwjs-native'
        (bad_nwjs / 'native').mkdir(parents=True)
        (bad_nwjs / 'package.json').write_text(
            json.dumps({
                'name': 'bad-nwjs',
                'main': 'index.html',
                'dependencies': {'ffi-napi': '^4.0.3', 'greenworks': '^0.15.0'},
            }), encoding='utf-8')
        (bad_nwjs / 'index.html').write_text('<html></html>', encoding='utf-8')
        (bad_nwjs / 'native/addon.node').write_bytes(b'\x7fELF' + b'\x00' * 16)
        (bad_nwjs / 'native/custom_game.dll').write_bytes(b'MZ' + b'\x00' * 16)
        (bad_nwjs / 'native/libcustom_bridge.so').write_bytes(b'\x7fELF' + b'\x00' * 16)

        bad_elec = self.tmp / 'bad-electron-native'
        write_asar(bad_elec / 'resources' / 'app.asar', {
            'package.json': {
                'name': 'bad-elec',
                'main': 'main.js',
                'dependencies': {'greenworks': '^0.15.0'},
            },
            'main.js': "const gw = require('greenworks');\nwin.loadFile('index.html');\n",
            'index.html': '<html><body>bad</body></html>',
            'build/Release/binding.node': b'\x7fELF' + b'\x00' * 16,
        })

        for label, fixture, expected_engine, expected_tokens in (
            ('nwjs', bad_nwjs, 'nwjs', ('addon.node', 'ffi-napi', 'custom_game.dll', 'libcustom_bridge.so')),
            ('electron', bad_elec, 'electron', ('binding.node', 'greenworks')),
        ):
            with self.subTest(fixture=label):
                before = hash_tree(fixture)
                inspect_payload = pc2android.studio_inspect(str(fixture))
                self.assertEqual(expected_engine, inspect_payload['engine'])
                self.assertTrue(inspect_payload['native_addons']['blocked'])
                self.assertTrue(inspect_payload['problems'])
                joined_problems = ' '.join(inspect_payload['problems'])
                joined_findings = ' '.join(
                    f"{item['path']} {item['reason']}"
                    for item in inspect_payload['native_addons']['findings'])
                for token in expected_tokens:
                    self.assertIn(token, joined_findings)
                self.assertIn('L0 阻断', joined_problems)

                for dry_run in (True, False):
                    out_dir = self.tmp / f'out-{label}-dry-{dry_run}'
                    ns = types.SimpleNamespace(
                        source=fixture,
                        out=out_dir,
                        name=f'Test{label}',
                        application_id=f'com.example.test{label}',
                        engine='auto',
                        dry_run=dry_run,
                        preflight=False,
                        cheat=False,
                        keep_work=False,
                        fresh=False,
                        export_workbook=None,
                        export_table=None,
                        localization_source='auto',
                        localization_engine=None,
                        target_language='zh-Hans',
                        input_mode='auto',
                        browser=None,
                    )
                    with self.assertRaises(webview_preflight.WebViewNativeAddonError) as caught:
                        pc2android.run_pipeline(ns)
                    self.assertTrue(
                        any(token in str(caught.exception) for token in expected_tokens),
                        str(caught.exception))
                    self.assertFalse((out_dir / '.android-port-work').exists())
                    self.assertEqual([], list(out_dir.glob('*.apk')) if out_dir.exists() else [])

                preflight_args = types.SimpleNamespace(source=fixture, browser=None)
                with self.assertRaises(webview_preflight.WebViewNativeAddonError):
                    pc2android.preflight_apk(
                        preflight_args,
                        self.tmp / f'dummy-{label}.apk',
                        fixture,
                        self.tmp / f'report-{label}',
                        expected_engine,
                    )
                self.assertEqual(before, hash_tree(fixture))

        # wave-7a-audit carryover: ensure_hymt3_engine_supported error lists
        # RealLive / Malie / Siglus, RGSS1/2/3 and Godot.
        with self.assertRaises(pc2android.LocalizationEngineError) as caught:
            pc2android.ensure_hymt3_engine_supported('nwjs')
        message = str(caught.exception)
        for token in ('RealLive', 'Malie', 'Siglus', 'RGSS1/2/3', 'Godot'):
            self.assertIn(token, message)


if __name__ == '__main__':
    unittest.main()
